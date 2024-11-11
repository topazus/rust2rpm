from importlib import resources
from pathlib import Path

import pytest
from cargo2rpm.semver import Version

from rust2rpm.conf import TomlConf
from rust2rpm.project.crate import CrateProject, package_name_compat, package_name_suffixed, resolve_version
from rust2rpm.project.local import InvalidVersionError, LocalProject, guess_local_project_version_from_dir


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
    ("path", "project", "version"),
    [
        ("project-1.2.3", "project", "1.2.3"),
        ("test-project-1.2.3", "test-project", "1.2.3"),
    ],
    ids=repr,
)
def test_guess_local_project_version_from_dir(path: str, project: str, version: str):
    p, v = guess_local_project_version_from_dir(path)
    assert (p, v) == (project, version)


@pytest.mark.parametrize(
    ("path", "error"),
    [
        ("helix-23.10-source", "Invalid version"),
    ],
    ids=repr,
)
def test_guess_local_project_version_from_dir_fail(path: str, error: str):
    with pytest.raises(InvalidVersionError) as exc:
        guess_local_project_version_from_dir(path)
    assert error in str(exc.value)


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
    project = CrateProject.from_local_crate(
        path,
        TomlConf(),
        compat=compat,
        patch=False,
        patch_foreign=False,
        vendor=False,
    )
    assert project.rpm_name == rpm_name


@pytest.mark.parametrize(
    ("folder", "name_hint", "version_hint", "rpm_name"),
    [
        ("a-bin", None, None, "a-bin"),
        ("a-workspace", None, "0.1.0", "a-workspace"),
    ],
    ids=repr,
)
def test_project_from_cargo_toml_path(folder: str, name_hint: str | None, version_hint: str | None, rpm_name: str):
    path = Path(str(resources.files("rust2rpm.tests.data.fixtures").joinpath(folder).joinpath("Cargo.toml")))
    project = LocalProject.from_cargo_toml_path(
        path,
        name_hint,
        version_hint,
        TomlConf(),
        patch=False,
        patch_foreign=False,
        vendor=False,
    )
    assert project.rpm_name == rpm_name


@pytest.mark.parametrize(
    ("folder", "name_hint", "version_hint", "rpm_name"),
    [
        ("a-bin", None, None, "a-bin"),
        ("a-workspace", None, "0.1.0", "a-workspace"),
    ],
    ids=repr,
)
def test_project_from_project_folder(folder: str, name_hint: str | None, version_hint: str | None, rpm_name: str):
    path = Path(str(resources.files("rust2rpm.tests.data.fixtures").joinpath(folder)))
    project = LocalProject.from_project_folder(
        path,
        name_hint,
        version_hint,
        TomlConf(),
        patch=False,
        patch_foreign=False,
        vendor=False,
    )
    assert project.rpm_name == rpm_name
