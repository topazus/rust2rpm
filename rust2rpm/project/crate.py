import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from cargo2rpm.metadata import Metadata, Package
from cargo2rpm.semver import Version, VersionReq

from rust2rpm import log
from rust2rpm.cli import Options
from rust2rpm.conf import TomlConf
from rust2rpm.cratesio import download_crate, query_available_versions, query_newest_version
from rust2rpm.inspect import files_from_crate
from rust2rpm.patching import make_patches
from rust2rpm.vendor import generate_vendor_tarball

from .meta import InvalidVersionError, PatchFile, Project
from .shared import file_name_auto_patch, file_name_manual_patch, toml_temp_copy


class OfflineError(Exception):
    """Raised when attempting actions that would require internet access in offline mode."""


def parse_crate_file_name(path: str) -> tuple[str, str]:
    """Parse crate file name into crate name and crate version.

    Arguments:
        path: File name (including ".crate" suffix)

    Returns:
        Tuple consisting of (name, version) of the crate.

    """
    filename = path.removesuffix(".crate")

    try:
        name, version = filename.rsplit("-", 1)
        Version.parse(version)
    except ValueError:
        pass
    else:
        return name, version

    try:
        name, version, pre = filename.rsplit("-", 2)
        Version.parse(f"{version}-{pre}")
    except ValueError as exc:
        msg = f"Crate version cannot be determined from crate file name: {path}"
        raise InvalidVersionError(msg) from exc
    else:
        return name, version


def package_name_suffixed(name: str, suffix: str | None) -> str:
    joiner = "_" if suffix and name[-1].isdigit() else ""
    return "rust-" + name + joiner + (suffix or "")


def package_name_compat(name: str, version: str) -> str:
    sv = Version.parse(version)
    if sv.major > 0:
        suffix = str(sv.major)
    elif sv.minor > 0:
        suffix = f"0.{sv.minor}"
    else:
        suffix = f"0.0.{sv.patch}"
    return package_name_suffixed(name, suffix)


def resolve_version(version: str, query: Callable[[], list[Version]]) -> Version | None:
    try:
        return Version.parse(version)
    except ValueError:
        pass

    try:
        parsed_version = VersionReq.parse(version)
    except ValueError as exc:
        msg = f"Version argument does not parse as a version or version requirement: {version!r}"
        raise InvalidVersionError(msg) from exc

    log.info("Resolving version requirement ...")

    available_versions = query()
    filtered_versions = [*filter(lambda x: x in parsed_version, available_versions)]
    return max(filtered_versions) if filtered_versions else None


@dataclass(frozen=True)
class CrateProject(Project):
    compat: bool

    @property
    def package(self) -> Package:
        return self.metadata.packages[0]

    @property
    def rpm_name(self) -> str:
        if self.compat:
            return package_name_compat(self.name, self.version)

        return package_name_suffixed(self.name, None)

    @staticmethod
    def from_crate_file(
        path: Path,
        name: str,
        version: str,
        out_dir: Path | None,
        conf: TomlConf,
        options: Options,
    ) -> "Project":
        # process files from  a .crate archive
        with files_from_crate(path, name, version, conf) as (toml_path, license_files, doc_files):
            metadata = Metadata.from_cargo(str(toml_path))

            if len(metadata.packages) > 1:
                log.error("Attempting to process a .crate file which contains a cargo workspace.")
                log.error("This mode of operation is unusual and not supported by rust2rpm.")
                msg = "Failed to process invalid .crate file (cargo workspace)"
                raise ValueError(msg)

            package = metadata.packages[0]
            version = package.version

            reapply_path = (out_dir or Path()) / file_name_manual_patch(name) if options.reuse_patch else None

            with toml_temp_copy(toml_path):
                auto_diff, manual_diff = make_patches(
                    name,
                    version,
                    toml_path,
                    reapply_path,
                    options,
                )

                # ensure metadata is up-to-date with changes from patches
                metadata = Metadata.from_cargo(str(toml_path))

                vendor_tarball = generate_vendor_tarball(toml_path, name, version, Path.cwd(), options.vendor)

        auto_patch = PatchFile(file_name_auto_patch(name), diff) if (diff := auto_diff) else None
        manual_patch = PatchFile(file_name_manual_patch(name), diff) if (diff := manual_diff) else None

        return CrateProject(
            name,
            version,
            metadata,
            doc_files,
            license_files,
            auto_patch,
            manual_patch,
            vendor_tarball,
            options.compat,
        )

    @staticmethod
    def from_local_crate(
        path: Path,
        out_dir: Path | None,
        conf: TomlConf,
        options: Options,
    ) -> "Project":
        # determine name and version from the filename
        name, version = parse_crate_file_name(path.name)

        return CrateProject.from_crate_file(path, name, version, out_dir, conf, options)

    @staticmethod
    def from_crates_io(
        name: str,
        version: str | None,
        out_dir: Path | None,
        conf: TomlConf,
        options: Options,
    ) -> "Project":  # pragma nocover: requires internet access
        if version:
            if options.offline:
                try:
                    valid_version = Version.parse(version)
                except ValueError as exc:
                    msg = "Crate version needs to be explicitly and fully specified in offline mode."
                    raise OfflineError(msg) from exc

                crate_file_path = download_crate(name, valid_version, offline=True)
                version = str(valid_version)

            else:
                # version or partial version was specified
                resolved_version = resolve_version(version, lambda: query_available_versions(name))

                if resolved_version:
                    log.info(f"Partial version matched with available version: {resolved_version}")
                else:
                    msg = f"Partial version did not match any available version: {version}"
                    raise InvalidVersionError(msg)

                crate_file_path = download_crate(name, resolved_version, offline=False)
                version = str(resolved_version)

        else:
            if options.offline:
                msg = "Crate version needs to be explicitly and fully specified in offline mode."
                raise OfflineError(msg)

            # no version was specified: download latest
            newest_version = query_newest_version(name)

            crate_file_path = download_crate(name, newest_version, offline=False)
            version = str(newest_version)

        copy_target = (out_dir or Path.cwd()) / crate_file_path.name
        copy_target.parent.mkdir(parents=True, exist_ok=True)

        if options.offline and not crate_file_path.exists() and not copy_target.exists():
            msg = "The specified crate version has not been downloaded yet."
            raise OfflineError(msg)

        if options.store_crate:
            # crate file was manually downloaded but is not in the cache yet
            if options.offline and copy_target.exists() and not crate_file_path.exists():
                shutil.copy2(copy_target, crate_file_path)

            # crate file was downloaded to the cache but not yet copied to CWD
            if not (copy_target.exists() and crate_file_path.samefile(copy_target)):
                shutil.copy2(crate_file_path, copy_target)

        return CrateProject.from_crate_file(crate_file_path, name, version, out_dir, conf, options)
