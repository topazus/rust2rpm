from importlib import resources
from pathlib import Path

import pytest

from rust2rpm.conf.toml import FileInEx, Package, TomlConf
from rust2rpm.inspect import files_from_crate


@pytest.mark.parametrize(
    ("crate_name", "crate_version", "conf", "license_files", "doc_files"),
    [
        # empty configuration
        ("a-lib", "0.1.0", TomlConf(), ["LICENSE"], ["README.md"]),
        # override lists
        (
            "a-lib",
            "0.1.0",
            TomlConf(package=Package(license_files=["Cargo.toml"], doc_files=["Cargo.*"])),
            ["Cargo.toml"],
            ["Cargo.toml", "Cargo.toml.orig"],
        ),
        # includes / excludes
        (
            "a-lib",
            "0.1.0",
            TomlConf(
                package=Package(
                    license_files=FileInEx(include=["Cargo.toml"]),
                    doc_files=FileInEx(include=["Cargo.*"]),
                ),
            ),
            ["Cargo.toml", "LICENSE"],
            ["Cargo.toml", "Cargo.toml.orig", "README.md"],
        ),
        (
            "a-lib",
            "0.1.0",
            TomlConf(
                package=Package(
                    license_files=FileInEx(include=["Cargo.toml"], exclude=["LICENSE*"]),
                    doc_files=FileInEx(include=["Cargo.*"], exclude=["README.md"]),
                ),
            ),
            ["Cargo.toml"],
            ["Cargo.toml", "Cargo.toml.orig"],
        ),
    ],
    ids=repr,
)
def test_files_from_crate(
    crate_name: str,
    crate_version: str,
    conf: TomlConf,
    license_files: list[str],
    doc_files: list[str],
):
    filename = f"{crate_name}-{crate_version}.crate"
    crate_path = Path(str(resources.files("rust2rpm.tests.data.fixtures").joinpath(filename)))

    with files_from_crate(crate_path, crate_name, crate_version, conf) as (_, lf, df):
        assert lf == license_files
        assert df == doc_files


@pytest.mark.parametrize(
    ("crate_name", "crate_version", "conf", "message"),
    [
        # override lists
        (
            "a-lib",
            "0.1.0",
            TomlConf(package=Package(license_files=["LICENSE-*"])),
            "No matches for specified %license file glob: 'LICENSE-*'",
        ),
        # includes / excludes
        (
            "a-lib",
            "0.1.0",
            TomlConf(package=Package(license_files=FileInEx(exclude=["LICENSE-*"]))),
            "No matches for specified %license file glob: 'LICENSE-*'",
        ),
        (
            "a-lib",
            "0.1.0",
            TomlConf(package=Package(doc_files=FileInEx(include=["README.md"]))),
            "Manually included %doc file already detected: 'README.md'",
        ),
        (
            "a-lib",
            "0.1.0",
            TomlConf(package=Package(doc_files=FileInEx(include=["does-not-exist-*"]))),
            "No matches for specified %doc file glob: 'does-not-exist-*'",
        ),
        (
            "a-lib",
            "0.1.0",
            TomlConf(package=Package(doc_files=FileInEx(exclude=["does-not-exist"]))),
            "Manually excluded %doc file not detected: 'does-not-exist'",
        ),
    ],
    ids=repr,
)
def test_files_from_crate_messages(
    capsys: pytest.CaptureFixture[str],
    crate_name: str,
    crate_version: str,
    conf: TomlConf,
    message: str,
):
    filename = f"{crate_name}-{crate_version}.crate"
    crate_path = Path(str(resources.files("rust2rpm.tests.data.fixtures").joinpath(filename)))

    with files_from_crate(crate_path, crate_name, crate_version, conf) as (_path, _lf, _df):
        pass

    assert message in capsys.readouterr().err
