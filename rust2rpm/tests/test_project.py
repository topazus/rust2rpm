import pytest

from rust2rpm.project import InvalidVersionError, guess_local_project_version_from_dir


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
