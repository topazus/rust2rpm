from importlib import resources
from pathlib import Path

import pytest

from rust2rpm.utils import detect_editor, guess_crate_name


def test_detect_editor():
    detect_editor()


@pytest.mark.parametrize(
    ("directory", "name"),
    [
        ("rust-foo", "foo"),
        ("rust-bar", "bar"),
        ("rust-baz0.1", "baz"),
    ],
    ids=repr,
)
def test_guess_crate_name(directory: str, name: str):
    path = Path(str(resources.files("rust2rpm.tests.data.fixtures").joinpath(directory)))
    assert guess_crate_name(path) == name
