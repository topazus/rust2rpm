"""Module containing shared functionality for loading project metadata."""

import contextlib
from pathlib import Path


# NOTE: this is not thread-safe (i.e. running tests in parallel with "tox p" breaks)
@contextlib.contextmanager
def toml_temp_copy(toml_path: Path):
    """Save contents of the given file and restore its original contents after yielding."""
    with toml_path.open("rb") as toml_file:
        orig = toml_file.read()
    yield
    with toml_path.open("wb") as toml_file:
        toml_file.write(orig)


def file_name_auto_patch(name: str) -> str:
    """File name of the default name for the automatically generated Cargo.toml patch."""
    return f"{name}-fix-metadata-auto.diff"


def file_name_manual_patch(name: str) -> str:
    """File name of the default name for the manually created Cargo.toml patch."""
    return f"{name}-fix-metadata.diff"
