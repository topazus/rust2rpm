from importlib import resources

import pytest

from rust2rpm.conf import TomlConf
from rust2rpm.project import InvalidVersionError, Project, guess_local_project_version_from_dir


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
    path = str(resources.files("rust2rpm.tests.fixtures").joinpath(filename))
    project = Project.from_local_crate(
        path,
        TomlConf(),
        compat=compat,
        patch=False,
        patch_foreign=False,
        vendor=False,
    )
    assert project.rpm_name == rpm_name


@pytest.mark.parametrize(
    ("folder", "version_hint", "rpm_name"),
    [
        ("a-bin", None, "a-bin"),
        ("a-workspace", "0.1.0", "a-workspace"),
    ],
    ids=repr,
)
def test_project_from_cargo_toml_path(folder: str, version_hint: str | None, rpm_name: str):
    path = str(resources.files("rust2rpm.tests.fixtures").joinpath(folder).joinpath("Cargo.toml"))
    project = Project.from_cargo_toml_path(
        path,
        version_hint,
        TomlConf(),
        patch=False,
        patch_foreign=False,
        vendor=False,
    )
    assert project.rpm_name == rpm_name


@pytest.mark.parametrize(
    ("folder", "version_hint", "rpm_name"),
    [
        ("a-bin", None, "a-bin"),
        ("a-workspace", "0.1.0", "a-workspace"),
    ],
    ids=repr,
)
def test_project_from_project_folder(folder: str, version_hint: str | None, rpm_name: str):
    path = str(resources.files("rust2rpm.tests.fixtures").joinpath(folder))
    project = Project.from_project_folder(
        path,
        version_hint,
        TomlConf(),
        patch=False,
        patch_foreign=False,
        vendor=False,
    )
    assert project.rpm_name == rpm_name
