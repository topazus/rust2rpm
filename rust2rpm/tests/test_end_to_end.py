import os
from importlib import resources
from pathlib import Path

import pytest

from rust2rpm import log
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
        spec_path.write_text(rendered)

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
        spec_path.write_text(rendered)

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
        spec_path.write_text(rendered)

    else:
        expected = spec_path.read_text()
        assert rendered == expected


@pytest.mark.parametrize(
    ("filename", "conf_name", "messages"),
    [
        (
            "a-lib-0.1.0.crate",
            "a-lib-1.rust2rpm.toml",
            [
                "Extra source 'foo' might conflict with other files in the future. "
                "Using source numbers >= 2 is recommended.",
                "Extra patch 'bar' might conflict with other patches in the future. "
                "Using patch numbers >= 2 is recommended.",
            ],
        ),
    ],
    ids=repr,
)
def test_cli_messages(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    filename: str,
    conf_name: str,
    messages: list[str],
):
    crate_path = Path(str(resources.files("rust2rpm.tests.data.fixtures").joinpath(filename)))
    conf_path = Path(str(resources.files("rust2rpm.tests.data.config").joinpath(conf_name)))

    cli_args: list[str] = [
        "--config-file",
        str(conf_path),
        "--target",
        "fedora",
        "--offline",
        "--path",
        str(crate_path),
        "--output-directory",
        str(tmp_path),
    ]

    log.NOWRAP = True

    main(cli_args)

    stderr = capsys.readouterr().err
    for message in messages:
        assert message in stderr


@pytest.mark.parametrize(
    ("filename", "conf_name", "messages"),
    [
        (
            "a-lib-0.1.0.crate",
            "a-lib-2.rust2rpm.toml",
            [
                "Extra source 'foo' conflicts with the primary tarball. Use a number larger than 1 instead.",
            ],
        ),
        (
            "does-not-exist",
            None,
            [
                "Invalid path argument:",
                "is not a local file or directory",
            ],
        ),
    ],
    ids=repr,
)
def test_cli_errors(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    filename: str,
    conf_name: str | None,
    messages: list[str],
):
    crate_path = Path(str(resources.files("rust2rpm.tests.data.fixtures").joinpath(filename)))
    conf_path = Path(str(resources.files("rust2rpm.tests.data.config").joinpath(conf_name))) if conf_name else None

    cli_args: list[str] = [
        "--target",
        "fedora",
        "--offline",
        "--path",
        str(crate_path),
        "--output-directory",
        str(tmp_path),
    ]
    if conf_name:
        cli_args.extend(["--config-file", str(conf_path)])

    log.NOWRAP = True

    with pytest.raises(SystemExit):
        main(cli_args)

    stderr = capsys.readouterr().err
    for message in messages:
        assert message in stderr
