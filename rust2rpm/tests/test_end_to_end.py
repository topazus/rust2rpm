import os
from importlib import resources
from pathlib import Path

import pytest

from rust2rpm.__main__ import main


@pytest.mark.parametrize(
    ("filename", "compat", "spec_name"),
    [
        ("a-lib-0.1.0.crate", False, "rust-a-lib.spec"),
        ("a-lib-0.1.0.crate", True, "rust-a-lib0.1.spec"),
        ("a-bin-0.1.0.crate", False, "rust-a-bin.spec"),
    ],
    ids=repr,
)
def test_cli_crate(tmp_path: Path, filename: str, compat: bool, spec_name: str):  # noqa: FBT001
    crate_path = Path(str(resources.files("rust2rpm.tests.data.fixtures").joinpath(filename)))
    spec_path = Path(str(resources.files("rust2rpm.tests.data.specs").joinpath(spec_name)))

    cli_args: list[str] = [
        "--target",
        "fedora",
        "--offline",
        "--path",
        str(crate_path),
        "--output-directory",
        str(tmp_path),
    ]
    if compat:
        cli_args.append("--compat")

    main(cli_args)

    rendered = (tmp_path / spec_name).read_text()

    if os.getenv("UPDATE_FIXTURES") == "1":  # pragma nocover
        # helper mode to create test data
        expected = spec_path.write_text(rendered)

    else:
        expected = spec_path.read_text()
        assert rendered == expected


@pytest.mark.parametrize(
    ("directory", "spec_name"),
    [
        ("a-bin", "a-bin.spec"),
    ],
    ids=repr,
)
def test_cli_local(tmp_path: Path, directory: str, spec_name: str):
    project_path = Path(str(resources.files("rust2rpm.tests.data.fixtures").joinpath(directory)))
    spec_path = Path(str(resources.files("rust2rpm.tests.data.specs").joinpath(spec_name)))

    cli_args: list[str] = [
        "--target",
        "fedora",
        "--offline",
        "--path",
        str(project_path / "Cargo.toml"),
        "--output-directory",
        str(tmp_path),
    ]

    main(cli_args)

    rendered = (tmp_path / spec_name).read_text()

    if os.getenv("UPDATE_FIXTURES") == "1":  # pragma nocover
        # helper mode to create test data
        expected = spec_path.write_text(rendered)

    else:
        expected = spec_path.read_text()
        assert rendered == expected


@pytest.mark.parametrize(
    ("directory", "version", "spec_name"),
    [
        ("a-workspace", "0.1.0", "a-workspace.spec"),
    ],
    ids=repr,
)
def test_cli_workspace(tmp_path: Path, directory: str, version: str, spec_name: str):
    project_path = Path(str(resources.files("rust2rpm.tests.data.fixtures").joinpath(directory)))
    spec_path = Path(str(resources.files("rust2rpm.tests.data.specs").joinpath(spec_name)))

    cli_args: list[str] = [
        f"@{version}",
        "--target",
        "fedora",
        "--offline",
        "--path",
        str(project_path / "Cargo.toml"),
        "--output-directory",
        str(tmp_path),
    ]

    main(cli_args)

    rendered = (tmp_path / spec_name).read_text()

    if os.getenv("UPDATE_FIXTURES") == "1":  # pragma nocover
        # helper mode to create test data
        expected = spec_path.write_text(rendered)

    else:
        expected = spec_path.read_text()
        assert rendered == expected
