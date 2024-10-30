import contextlib
import os
import shutil
from abc import ABCMeta, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from cargo2rpm.metadata import Metadata
from cargo2rpm.semver import Version, VersionReq

from rust2rpm import log
from rust2rpm.conf import TomlConf
from rust2rpm.cratesio import download_crate, query_available_versions
from rust2rpm.inspect import files_from_crate, get_doc_files, get_license_files
from rust2rpm.patching import make_patches
from rust2rpm.utils import package_name_compat, package_name_suffixed
from rust2rpm.vendor import generate_vendor_tarball


class InvalidVersionError(ValueError):
    pass


def parse_crate_file_name(path: str) -> tuple[str, str]:
    name, version = os.path.basename(path).removesuffix(".crate").rsplit("-", 1)
    return name, version


def guess_local_project_version_from_dir(dir_name: str) -> tuple[str, str]:
    """
    Use a simple heuristic to determine the project name and version from the
    name of the directory that contains the Cargo.toml file.

    Raises an InvalidVersionError if the automatically determined version is
    not valid according to SemVer.
    """

    project = dir_name.rstrip("0123456789.").removesuffix("-")
    version = dir_name.removeprefix(f"{project}-")

    try:
        Version.parse(version)
    except ValueError as exc:
        raise InvalidVersionError(exc.args) from exc

    return project, version


def guess_local_project_version_from_path(project: str, version: str | None) -> tuple[str, str]:
    """
    Use a simple heuristic to determine the project name and version from the
    "project" argument supplied on the command line.

    If the argument points at a file (i.e. a Cargo.toml file), the heuristics
    use the name of the file's parent directory. If the argument points at a
    directory, the name of the directory itself is used.

    Raises an InvalidVersionError if the heuristics for automatically
    determining the project name and version fail, or if the automatically
    determined version is not valid according to SemVer. In this case,
    supplying the optional "version" argument on the command line can override
    the version string.
    """

    if os.path.isdir(project):
        dir_name = os.path.split(os.path.abspath(project))[1]
    else:
        dir_name = os.path.split(os.path.dirname(os.path.abspath(project)))[1]

    if version:
        project = dir_name.removesuffix(f"-{version}")
        return project, version

    return guess_local_project_version_from_dir(dir_name)


@contextlib.contextmanager
def toml_temp_copy(toml_path: str):
    with open(toml_path, "rb") as toml_file:
        orig = toml_file.read()
    yield
    with open(toml_path, "wb") as toml_file:
        toml_file.write(orig)


def resolve_version(crate: str, version: str) -> str | None:
    # try parsing version as actual version
    try:
        resolved_version = Version.parse(version)
        return str(resolved_version)
    except ValueError:
        pass

    # try parsing version as partial version
    try:
        parsed_version = VersionReq.parse(version)
        log.info("Resolving partial version ...")

        available_versions = query_available_versions(crate)
        resolved_version = max(filter(lambda x: x in parsed_version, available_versions), default=None)  # type: ignore

        if resolved_version is None:
            log.warn("Partial version does not match any available version.")
            log.info("Falling back to latest version.")
            return None

        log.info(f"Partial version matched with available version: {resolved_version}")
        return str(resolved_version)

    except ValueError:
        log.error(f"Invalid version: {version}")
        log.info("Falling back to latest version.")
        return None


@dataclass(frozen=True)
class Project(metaclass=ABCMeta):
    name: str
    version: str
    diffs: tuple[list[str] | None, list[str] | None]
    metadata: Metadata
    doc_files: list[str]
    license_files: list[str]
    vendor_tarball: str | None

    @property
    @abstractmethod
    def rpm_name(self) -> str: ...

    @staticmethod
    def from_crate_file(
        path: str,
        name: str,
        version: str,
        conf: TomlConf,
        *,
        compat: bool,
        patch: bool,
        patch_foreign: bool,
        vendor: bool,
    ) -> "Project":
        # process files from  a .crate archive
        with files_from_crate(path, name, version, conf) as (toml_path, doc_files, license_files):
            metadata = Metadata.from_cargo(toml_path)

            if len(metadata.packages) > 1:
                log.error("Attempting to process a .crate file which contains a cargo workspace.")
                log.error("This mode of operation is unusual and not supported by rust2rpm.")
                msg = "Failed to process invalid .crate file (cargo workspace)"
                raise ValueError(msg)

            package = metadata.packages[0]
            version = package.version
            features = package.get_feature_names()
            diffs = make_patches(name, version, toml_path, features, patch=patch, patch_foreign=patch_foreign)

            # ensure metadata is up-to-date with changes from patches
            metadata = Metadata.from_cargo(toml_path)

            if vendor:
                vendor_tarball = generate_vendor_tarball(toml_path, name, version, Path.cwd())
            else:
                vendor_tarball = None

        return CrateProject(
            name,
            version,
            diffs,
            metadata,
            doc_files,
            license_files,
            vendor_tarball,
            compat,
        )

    @staticmethod
    def from_cargo_toml_path(
        path: str,
        version: str | None,
        conf: TomlConf,
        *,
        patch: bool,
        patch_foreign: bool,
        vendor: bool,
    ) -> "Project":
        project_root = os.path.dirname(path)
        doc_files = get_doc_files(project_root, conf)
        license_files = get_license_files(project_root, conf)

        metadata = Metadata.from_cargo(path)
        parent_dir = Path(project_root).parent

        is_workspace = len(metadata.packages) > 1

        if is_workspace:
            log.info("Skipping automatic creation of patches for cargo workspace.")

            # fall back to the directory name for determining the name / version
            # of the project heuristically
            name, version = guess_local_project_version_from_path(path, version)

            log.warn(
                f"Falling back to {name!r} as the name of the project (based on the name of the containing folder).",
            )
            diffs: tuple[list[str] | None, list[str] | None] = (None, None)

            if vendor:
                vendor_tarball = generate_vendor_tarball(path, name, version, parent_dir)
            else:
                vendor_tarball = None

            return WorkspaceProject(
                name,
                version,
                diffs,
                metadata,
                doc_files,
                license_files,
                vendor_tarball,
            )

        # RET505: removing this else branch makes this less readable
        else:  # noqa: RET505
            package = metadata.packages[0]
            features = package.get_feature_names()

            name = package.name
            version = package.version

            with toml_temp_copy(path):
                diffs = make_patches(name, package.version, path, features, patch=patch, patch_foreign=patch_foreign)

                # ensure metadata is up-to-date with changes from patches
                metadata = Metadata.from_cargo(path)

                if vendor:
                    vendor_tarball = generate_vendor_tarball(path, name, version, parent_dir)
                else:
                    vendor_tarball = None

            return LocalProject(
                name,
                version,
                diffs,
                metadata,
                doc_files,
                license_files,
                vendor_tarball,
            )

    @staticmethod
    def from_project_folder(
        path: str,
        version: str | None,
        conf: TomlConf,
        *,
        patch: bool,
        patch_foreign: bool,
        vendor: bool,
    ) -> "Project":
        toml_path = os.path.join(path, "Cargo.toml")
        return Project.from_cargo_toml_path(
            toml_path,
            version,
            conf,
            patch=patch,
            patch_foreign=patch_foreign,
            vendor=vendor,
        )

    @staticmethod
    def from_local_crate(
        path: str,
        conf: TomlConf,
        *,
        compat: bool,
        patch: bool,
        patch_foreign: bool,
        vendor: bool,
    ) -> "Project":
        # determine name and version from the filename
        name, version = parse_crate_file_name(os.path.basename(path))

        return CrateProject.from_crate_file(
            path,
            name,
            version,
            conf,
            compat=compat,
            patch=patch,
            patch_foreign=patch_foreign,
            vendor=vendor,
        )

    @staticmethod
    def from_crates_io(
        name: str,
        version: str | None,
        conf: TomlConf,
        *,
        compat: bool,
        store: bool,
        patch: bool,
        patch_foreign: bool,
        vendor: bool,
    ) -> "Project":
        if version:
            # version or partial version was specified
            resolved_version = resolve_version(name, version)
            crate_file_path, version = download_crate(name, resolved_version)
        else:
            # no version was specified: download latest
            crate_file_path, version = download_crate(name, version)

        if store:
            copy_target = os.path.join(os.getcwd(), os.path.basename(crate_file_path))

            if not (os.path.exists(copy_target) and os.path.samefile(crate_file_path, copy_target)):
                shutil.copy2(crate_file_path, copy_target)

        return CrateProject.from_crate_file(
            crate_file_path,
            name,
            version,
            conf,
            compat=compat,
            patch=patch,
            patch_foreign=patch_foreign,
            vendor=vendor,
        )


@dataclass(frozen=True)
class CrateProject(Project):
    compat: bool

    @property
    def rpm_name(self) -> str:
        if self.compat:
            return package_name_compat(self.name, self.version)

        return package_name_suffixed(self.name, None)


@dataclass(frozen=True)
class LocalProject(Project):
    @property
    def rpm_name(self) -> str:
        return self.name


@dataclass(frozen=True)
class WorkspaceProject(Project):
    @property
    def rpm_name(self) -> str:
        return self.name
