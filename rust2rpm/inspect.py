import contextlib
import os
import re
import tarfile
import tempfile
from glob import glob

from rust2rpm import log
from rust2rpm.conf import TomlConf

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
def files_from_crate(crate_path: str, crate_name: str, crate_version: str, tomlconf: TomlConf):
    """Unpacks crate_path and returns path to toml file, list of doc files, list of license files"""
    # -> tuple[str, list[str], list[str]]

    with tempfile.TemporaryDirectory() as tmpdir:
        target_dir = f"{tmpdir}/"

        with tarfile.open(crate_path, "r") as archive:
            for n in archive.getnames():
                if not os.path.abspath(os.path.join(target_dir, n)).startswith(target_dir):
                    msg = "Crate tar archive contains unsafe filenames"
                    raise UnsafeTarballError(msg)

            # S202: the loop above checks that all filenames are safe
            archive.extractall(target_dir)  # noqa: S202

        toml_path = f"{tmpdir}/{crate_name}-{crate_version}/Cargo.toml"
        if not os.path.isfile(toml_path):
            msg = "Crate does not contain a Cargo.toml file."
            raise OSError(msg)

        root_path = f"{tmpdir}/{crate_name}-{crate_version}"
        doc_files = get_doc_files(root_path, tomlconf)
        license_files = get_license_files(root_path, tomlconf)

        yield toml_path, doc_files, license_files


def filter_files(typ: str, path: str, files: set[str], overrides: list[str] | dict[str, list[str]]) -> list[str]:
    if isinstance(overrides, list):
        results: set[str] = set()

        for entry in overrides:
            if "*" in entry or "?" in entry:
                matches = sorted(glob(f"{path}/{entry}"))
                if not matches:
                    log.warn(f"No matches for specified %{typ} file glob: {entry!r}")
                results.update(os.path.relpath(match, path) for match in matches)
            else:
                results.add(entry)

        return sorted(results)

    if isinstance(overrides, dict):
        results = files.copy()

        includes = overrides.get("include", [])
        excludes = overrides.get("exclude", [])

        include_list: list[str] = []
        exclude_list: list[str] = []

        for include in includes:
            if "*" in include or "?" in include:
                matches = glob(f"{path}/{include}")
                if not matches:
                    log.warn(f"No matches for specified %{typ} file glob: {include!r}")
                include_list.extend(os.path.relpath(match, path) for match in matches)
            else:
                if include in results:
                    log.warn(f"Manually included %{typ} file already detected: {include!r}")
                    continue
                include_list.append(include)

        for exclude in excludes:
            if "*" in exclude or "?" in exclude:
                matches = glob(f"{path}/{exclude}")
                if not matches:
                    log.warn(f"No matches for specified %{typ} file glob: {exclude!r}")
                exclude_list.extend(os.path.relpath(match, path) for match in matches)
            else:
                if exclude not in results:
                    log.warn(f"Manually excluded %{typ} file not detected: {exclude!r}")
                    continue
                exclude_list.append(exclude)

        if set.intersection(set(include_list), set(exclude_list)):
            log.error("Files specified in %{typ} includes and excludes lists overlap")

        for include in include_list:
            results.add(include)

        for exclude in exclude_list:
            results.remove(exclude)

        return sorted(results)

    raise ValueError


def get_license_files(path: str, tomlconf: TomlConf) -> list[str]:
    """Heuristic match on file names to detect license files"""

    results: set[str] = set()

    for root, dirs, files in os.walk(path, topdown=True):
        dirs[:] = [d for d in dirs if d not in LICENSE_EXCLUDE_DIRS]
        for f in files:
            if LICENSE_FILE_PATTERN.match(f):
                results.add(os.path.relpath(os.path.join(root, f), path))

    if overrides := tomlconf.package_license_files:
        return filter_files("license", path, results, overrides)

    return sorted(results)


def get_doc_files(path: str, tomlconf: TomlConf) -> list[str]:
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
                relpath = os.path.relpath(os.path.join(root, f), path)
                if not relpath.startswith("target/"):
                    results.add(relpath)

    if overrides := tomlconf.package_doc_files:
        return filter_files("doc", path, results, overrides)

    return sorted(results)
