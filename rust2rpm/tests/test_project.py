from importlib import resources
from pathlib import Path

import pytest
from cargo2rpm.semver import Version

from rust2rpm.cli import Options
from rust2rpm.conf import TomlConf
from rust2rpm.project.crate import CrateProject, package_name_compat, package_name_suffixed, resolve_version


@pytest.mark.parametrize(
    ("version", "available", "expected"),
    [
        (
            "1.2.3",
            [Version(1, 2, 3)],
            Version.parse("1.2.3"),
        ),
        (
            "1",
            [Version(1, 2, 3), Version(1, 3, 5)],
            Version.parse("1.3.5"),
        ),
        (
            "^0.1",
            [Version(1, 2, 3), Version(1, 3, 5)],
            None,
        ),
        (
            "^0.9.32",
            [
                Version(0, 10, 0, None, "cargo-0.80.0"),
                Version(0, 9, 32, None, "cargo-0.79.0"),
                Version(0, 9, 31, None, "cargo-0.78.0"),
            ],
            Version.parse("0.9.32+cargo-0.79.0"),
        ),
    ],
    ids=repr,
)
def test_resolve_version(version: str, available: list[Version], expected: str | None):
    assert resolve_version(version, lambda: available) == expected


@pytest.mark.parametrize(
    ("crate", "suffix", "expected"),
    [
        ("syn", "0.4", "rust-syn0.4"),
        ("syn", "1", "rust-syn1"),
        ("socket2", "0.3", "rust-socket2_0.3"),
        ("version-compare", "0.0.11", "rust-version-compare0.0.11"),
    ],
    ids=repr,
)
def test_package_name_suffixed(crate: str, suffix: str, expected: str):
    assert package_name_suffixed(crate, suffix) == expected


@pytest.mark.parametrize(
    ("crate", "version", "expected"),
    [
        ("syn", "0.4.0", "rust-syn0.4"),
        ("syn", "1.0.109", "rust-syn1"),
        ("socket2", "0.3.4", "rust-socket2_0.3"),
        ("version-compare", "0.0.11", "rust-version-compare0.0.11"),
    ],
    ids=repr,
)
def test_package_name_compat(crate: str, version: str, expected: str):
    assert package_name_compat(crate, version) == expected


@pytest.mark.parametrize(
    ("filename", "compat", "rpm_name"),
    [
        ("a-lib-0.1.0.crate", False, "rust-a-lib"),
        ("a-lib-0.1.0.crate", True, "rust-a-lib0.1"),
        ("a-bin-0.1.0.crate", False, "rust-a-bin"),
    ],
    ids=repr,
)
def test_project_from_local_crate(filename: str, compat: bool, rpm_name: str):  # noqa: FBT001
    path = Path(str(resources.files("rust2rpm.tests.data.fixtures").joinpath(filename)))
    project = CrateProject.from_local_crate(path, None, TomlConf(), Options(compat=compat))
    assert project.rpm_name == rpm_name
