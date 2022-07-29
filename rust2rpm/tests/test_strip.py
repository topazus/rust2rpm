import glob
import os

import pytest

from rust2rpm.__main__ import drop_foreign_dependencies

toml_files = glob.glob(os.path.join(os.path.dirname(__file__), "samples", "*.toml"))


@pytest.mark.parametrize("toml_path", toml_files)
def test_strip(toml_path):
    with open(toml_path) as file:
        orig = file.read()

    if stripped := drop_foreign_dependencies(orig):
        with open(toml_path + ".stripped") as file:
            expected = file.read()

        assert stripped == expected
