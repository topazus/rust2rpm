import os
import shutil
from importlib import resources
from typing import TYPE_CHECKING, cast

import pytest

from rust2rpm.patching import preprocess_cargo_toml

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        (
            "cxx-build-1.0.71.toml",
            "cxx-build-1.0.71.toml.patched",
        ),
        (
            "nix-0.24.1.toml",
            "nix-0.24.1.toml.patched",
        ),
        (
            "tokio-1.19.2.toml",
            "tokio-1.19.2.toml.patched",
        ),
    ],
)
@pytest.mark.skipif(
    shutil.which("rust2rpm-helper") is None,
    reason="rust2rpm-helper executable not available in $PATH",
)
def test_drop_foreign_dependencies(filename: str, expected: str):
    before_path = resources.files("rust2rpm.tests.data.cargo").joinpath(filename)
    before_path = cast("Path", before_path)
    after_path = resources.files("rust2rpm.tests.data.cargo").joinpath(expected)
    after_path = cast("Path", after_path)

    toml_before = before_path.read_text()
    patched = preprocess_cargo_toml(toml_before) or toml_before

    if os.getenv("UPDATE_FIXTURES") == "1":  # pragma nocover
        # helper mode to create / update test fixtures
        after_path.write_text(patched)

    toml_after = after_path.read_text()

    assert patched == toml_after
