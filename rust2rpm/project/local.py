from dataclasses import dataclass
from pathlib import Path

from cargo2rpm.metadata import Metadata, Package
from cargo2rpm.semver import Version

from rust2rpm import log
from rust2rpm.cli import Options
from rust2rpm.conf import TomlConf
from rust2rpm.inspect import get_doc_files, get_license_files
from rust2rpm.metadata import guess_main_package
from rust2rpm.patching import make_patches
from rust2rpm.vendor import generate_vendor_tarball

from .meta import PatchFile, Project
from .shared import file_name_auto_patch, file_name_manual_patch, toml_temp_copy


def guess_local_project_version_from_dir(dir_name: str) -> tuple[str | None, str | None]:
    project = dir_name.rstrip("0123456789.").removesuffix("-")
    version = dir_name.removeprefix(f"{project}-")

    try:
        Version.parse(version)
    except ValueError:
        return None, None
    else:
        return project, version


def guess_local_project_version_from_path(path: Path, version: str | None) -> tuple[str | None, str | None]:
    dir_name = path.resolve().name if path.is_dir() else path.resolve().parent.name

    if version:
        project = dir_name.removesuffix(f"-{version}")
        return project, version

    return guess_local_project_version_from_dir(dir_name)


@dataclass(frozen=True)
class LocalProject(Project):
    main_package: Package

    @property
    def is_workspace(self) -> bool:
        return len(self.metadata.packages) > 1

    @property
    def rpm_name(self) -> str:
        return self.name

    @staticmethod
    def from_cargo_toml_path(
        path: Path,
        name: str | None,
        version: str | None,
        out_dir: Path | None,
        conf: TomlConf,
        options: Options,
    ) -> "LocalProject":
        project_root = path.parent
        doc_files = get_doc_files(project_root, conf)
        license_files = get_license_files(project_root, conf)

        metadata = Metadata.from_cargo(str(path))
        parent_dir = Path(project_root).parent

        is_workspace = len(metadata.packages) > 1

        if is_workspace:
            log.info("Skipping automatic creation of patches for cargo workspace.")

            # fall back to the directory name for determining the name / version
            # of the project heuristically
            guessed_name, guessed_version = guess_local_project_version_from_path(path, version)

            main_package = guess_main_package(metadata, name, guessed_name)

            # prefer explicit arguments over guesses over conjectures
            name = name or guessed_name or main_package.name
            version = version or guessed_version or main_package.version

            log.warn(
                f"Falling back to {name!r} as the main package. If this is not correct, "
                "specify the correct name in the 'pkgid' argument on the command line.",
            )

            vendor_tarball = generate_vendor_tarball(path, name, version, parent_dir, options.vendor)

            return LocalProject(
                name,
                version,
                metadata,
                doc_files,
                license_files,
                None,
                None,
                vendor_tarball,
                main_package,
            )

        # RET505: removing this else branch makes this less readable
        else:  # noqa: RET505
            package = metadata.packages[0]
            features = package.get_feature_names()

            name = package.name
            version = package.version

            reapply_path = (out_dir or Path()) / file_name_manual_patch(name) if options.reuse_patch else None

            with toml_temp_copy(path):
                auto_diff, manual_diff = make_patches(
                    name,
                    package.version,
                    path,
                    features,
                    reapply_path,
                    options,
                )

                # ensure metadata is up-to-date with changes from patches
                metadata = Metadata.from_cargo(str(path))

                vendor_tarball = generate_vendor_tarball(path, name, version, parent_dir, options.vendor)

            auto_patch = PatchFile(file_name_auto_patch(name), diff) if (diff := auto_diff) else None
            manual_patch = PatchFile(file_name_manual_patch(name), diff) if (diff := manual_diff) else None

            return LocalProject(
                name,
                version,
                metadata,
                doc_files,
                license_files,
                auto_patch,
                manual_patch,
                vendor_tarball,
                package,
            )

    @staticmethod
    def from_project_folder(
        path: Path,
        name: str | None,
        version: str | None,
        out_dir: Path | None,
        conf: TomlConf,
        options: Options,
    ) -> "LocalProject":
        toml_path = path / "Cargo.toml"

        return LocalProject.from_cargo_toml_path(
            toml_path,
            name,
            version,
            out_dir,
            conf,
            options,
        )
