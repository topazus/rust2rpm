import contextlib
import os
from dataclasses import dataclass
from pathlib import Path

from cargo2rpm.metadata import Metadata
from cargo2rpm.semver import Version

from rust2rpm import log
from rust2rpm.conf import TomlConf
from rust2rpm.inspect import get_doc_files, get_license_files
from rust2rpm.patching import make_patches
from rust2rpm.vendor import generate_vendor_tarball

from .meta import InvalidVersionError, Project


@contextlib.contextmanager
def toml_temp_copy(toml_path: str):
    with open(toml_path, "rb") as toml_file:
        orig = toml_file.read()
    yield
    with open(toml_path, "wb") as toml_file:
        toml_file.write(orig)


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


@dataclass(frozen=True)
class LocalProject(Project):
    @property
    def is_workspace(self) -> bool:
        return len(self.metadata.packages) > 1

    @property
    def rpm_name(self) -> str:
        return self.name

    @staticmethod
    def from_cargo_toml_path(
        path: str,
        name: str | None,
        version: str | None,
        conf: TomlConf,
        *,
        patch: bool,
        patch_foreign: bool,
        vendor: bool,
    ) -> "LocalProject":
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
            guessed_name, guessed_version = guess_local_project_version_from_path(path, version)

            # prefer explicit arguments (if present) over guesses
            name = name or guessed_name
            version = version or guessed_version

            log.warn(
                f"Falling back to {name!r} as the name of the project (based on the name of the containing folder).",
            )
            diffs: tuple[list[str] | None, list[str] | None] = (None, None)

            vendor_tarball = generate_vendor_tarball(path, name, version, parent_dir) if vendor else None

            return LocalProject(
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

                vendor_tarball = generate_vendor_tarball(path, name, version, parent_dir) if vendor else None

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
        name: str | None,
        version: str | None,
        conf: TomlConf,
        *,
        patch: bool,
        patch_foreign: bool,
        vendor: bool,
    ) -> "LocalProject":
        toml_path = os.path.join(path, "Cargo.toml")

        return LocalProject.from_cargo_toml_path(
            toml_path,
            name,
            version,
            conf,
            patch=patch,
            patch_foreign=patch_foreign,
            vendor=vendor,
        )
