import pytest

from rust2rpm.cli import CliArgs, Options, VendorMode
from rust2rpm.sysinfo import Target, get_default_target


@pytest.mark.parametrize(
    ("args", "expected", "name", "version"),
    [
        (
            [],
            CliArgs(
                pkgid=None,
                path=None,
                output_directory=None,
                config_file=None,
                target=get_default_target(),
                options=Options(),
            ),
            None,
            None,
        ),
        (
            ["cargo-c@0.9.32"],
            CliArgs(
                pkgid="cargo-c@0.9.32",
                output_directory=None,
                path=None,
                config_file=None,
                target=get_default_target(),
                options=Options(),
            ),
            "cargo-c",
            "0.9.32",
        ),
        (
            ["rand_core@=0.9.0-alpha.2", "--offline"],
            CliArgs(
                pkgid="rand_core@=0.9.0-alpha.2",
                output_directory=None,
                path=None,
                config_file=None,
                target=get_default_target(),
                options=Options(offline=True),
            ),
            "rand_core",
            "=0.9.0-alpha.2",
        ),
        (
            ["-s", "syn", "--validate-only"],
            CliArgs(
                pkgid="syn",
                output_directory=None,
                path=None,
                config_file=None,
                target=get_default_target(),
                options=Options(
                    store_crate=True,
                    validate_only=True,
                ),
            ),
            "syn",
            None,
        ),
        (
            ["-sp", "syn@1", "--compat", "-r"],
            CliArgs(
                pkgid="syn@1",
                output_directory=None,
                path=None,
                config_file=None,
                target=get_default_target(),
                options=Options(
                    compat=True,
                    patch=True,
                    reuse_patch=True,
                    store_crate=True,
                ),
            ),
            "syn",
            "1",
        ),
        (
            ["--target", "epel8", "--rpmautospec", "--no-patch-foreign", "--vendor", "auto"],
            CliArgs(
                pkgid=None,
                output_directory=None,
                path=None,
                config_file=None,
                target=Target.EPEL8,
                options=Options(
                    patch_foreign=False,
                    rpmautospec=True,
                    vendor=VendorMode.AUTO,
                ),
            ),
            None,
            None,
        ),
        (
            ["--no-rpmautospec", "--relative-license-paths", "--no-existence-check", "--vendor", "manual"],
            CliArgs(
                pkgid=None,
                output_directory=None,
                path=None,
                config_file=None,
                target=get_default_target(),
                options=Options(
                    existence_check=False,
                    relative_license_paths=True,
                    rpmautospec=False,
                    vendor=VendorMode.MANUAL,
                ),
            ),
            None,
            None,
        ),
    ],
    ids=repr,
)
def test_cli_args_parse(args: list[str], expected: CliArgs, name: str | None, version: str | None):
    parsed = CliArgs.parse(args)

    assert parsed == expected
    assert parsed.name == name
    assert parsed.version == version
