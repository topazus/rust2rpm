import contextlib
import os
import re
import tarfile
import tempfile
from pathlib import Path

from rust2rpm import log
from rust2rpm.conf import FileInEx, TomlConf

LICENSE_FILE_PATTERN = re.compile(
    r"""
    COPYING(?:[.-].*)?|COPYRIGHT(?:[.-].*)?|
    EULA(?:[.-].*)?|[Ll]icen[cs]e|[Ll]icen[cs]e.*|
    (?:.*[.-])?(?:UN)?LICEN[CS]E(?:[.-].*)?|NOTICE(?:[.-].*)?|
    PATENTS(?:[.-].*)?|
    (?:agpl|l?gpl)[.-].*|CC-BY-.*|
    (?:AGPL|APACHE|BSD|GFDL|GNU|L?GPL|MIT|MPL|OFL)-.*[0-9].*
    """,
    re.VERBOSE,
)

LICENSE_EXCLUDE_DIRS = {
    "target",
    "vendor",
    "example",
    "examples",
    "_example",
    "_examples",
    "testdata",
    "_testdata",
    ".github",
    "tests",
    "test",
}

DOC_FILE_PATTERN = re.compile(
    r"""
    .*\.(?:md|markdown|mdown|mkdn|rst|txt)|AUTHORS|
    AUTHORS[.-].*|CONTRIBUTORS|CONTRIBUTORS[.-].*|README|
    README[.-].*|CHANGELOG|CHANGELOG[.-].*|TODO|TODO[.-].*
    """,
    re.IGNORECASE | re.VERBOSE,
)

DOC_FILE_EXCLUDES = re.compile(r"CMakeLists\.txt|versions\.txt|.*\.tpl|.*\.in")


class UnsafeTarballError(Exception):
    pass


@contextlib.contextmanager
def files_from_crate(crate_path: Path, crate_name: str, crate_version: str, tomlconf: TomlConf):
    """Unpacks crate_path and returns path to toml file, list of doc files, list of license files"""
    # -> tuple[Path, list[str], list[str]]

    with tempfile.TemporaryDirectory() as tmpdir:
        target_dir = f"{tmpdir}/"

        with tarfile.open(crate_path, "r") as archive:
            for n in archive.getnames():

                if not str((Path(target_dir) / n).resolve()).startswith(target_dir):
                    msg = "Crate tar archive contains unsafe filenames"
                    raise UnsafeTarballError(msg)

            # S202: the loop above checks that all filenames are safe
            archive.extractall(target_dir)  # noqa: S202

        toml_path = Path(f"{tmpdir}/{crate_name}-{crate_version}/Cargo.toml")
        if not toml_path.is_file():
            msg = "Crate does not contain a Cargo.toml file."
            raise FileNotFoundError(msg)

        root_path = Path(f"{tmpdir}/{crate_name}-{crate_version}")
        license_files = get_license_files(root_path, tomlconf)
        doc_files = get_doc_files(root_path, tomlconf)

        yield toml_path, license_files, doc_files


def filter_files_list(typ: str, path: Path, overrides: list[str]) -> list[str]:
    results: set[str] = set()

    for entry in overrides:
        if "*" in entry or "?" in entry:
            matches = sorted(path.glob(entry))
            if not matches:
                log.warn(f"No matches for specified %{typ} file glob: {entry!r}")
            results.update(str(match.relative_to(path)) for match in matches)
        else:
            results.add(entry)

    return sorted(results)


def filter_files_in_ex(typ: str, path: Path, files: set[str], overrides: FileInEx) -> list[str]:
    results = files.copy()

    include_list: list[str] = []
    exclude_list: list[str] = []

    for include in overrides.include or []:
        if "*" in include or "?" in include:
            matches = sorted(path.glob(include))
            if not matches:
                log.warn(f"No matches for specified %{typ} file glob: {include!r}")
            include_list.extend(str(match.relative_to(path)) for match in matches)
        else:
            if include in results:
                log.warn(f"Manually included %{typ} file already detected: {include!r}")
                continue
            include_list.append(include)

    for exclude in overrides.exclude or []:
        if "*" in exclude or "?" in exclude:
            matches = sorted(path.glob(exclude))
            if not matches:
                log.warn(f"No matches for specified %{typ} file glob: {exclude!r}")
            exclude_list.extend(str(match.relative_to(path)) for match in matches)
        else:
            if exclude not in results:
                log.warn(f"Manually excluded %{typ} file not detected: {exclude!r}")
                continue
            exclude_list.append(exclude)

    for include in include_list:
        results.add(include)

    for exclude in exclude_list:
        results.remove(exclude)

    return sorted(results)


def filter_files(typ: str, path: Path, files: set[str], overrides: list[str] | FileInEx) -> list[str]:
    if isinstance(overrides, list):
        return filter_files_list(typ, path, overrides)

    if isinstance(overrides, FileInEx):
        return filter_files_in_ex(typ, path, files, overrides)

    raise ValueError  # pragma nocover


def get_license_files(path: Path, tomlconf: TomlConf) -> list[str]:
    """Heuristic match on file names to detect license files"""

    results: set[str] = set()

    for root, dirs, files in os.walk(path, topdown=True):
        dirs[:] = [d for d in dirs if d not in LICENSE_EXCLUDE_DIRS]
        for f in files:
            if LICENSE_FILE_PATTERN.match(f):
                results.add(str((Path(root) / f).relative_to(path)))

    return filter_files("license", path, results, tomlconf.package.license_files)


def get_doc_files(path: Path, tomlconf: TomlConf) -> list[str]:
    """Heuristic match on file names to detect documentation files"""

    results: set[str] = set()

    for root, dirs, files in os.walk(path, topdown=True):
        dirs[:] = []
        for f in files:
            if (
                DOC_FILE_PATTERN.fullmatch(f)
                and not LICENSE_FILE_PATTERN.fullmatch(f)
                and not DOC_FILE_EXCLUDES.fullmatch(f)
            ):
                relpath = str((Path(root) / f).relative_to(path))
                if not relpath.startswith("target/"):
                    results.add(relpath)

    return filter_files("doc", path, results, tomlconf.package.doc_files)
