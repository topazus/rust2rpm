import argparse
from argparse import ArgumentParser, RawTextHelpFormatter
from dataclasses import KW_ONLY, dataclass
from enum import StrEnum, auto
from pathlib import Path

from rust2rpm.sysinfo import TARGET_NAMES, Target, get_default_target


class VendorMode(StrEnum):
    OFF = auto()
    AUTO = auto()
    MANUAL = auto()


VENDOR_MODES = [mode.value for mode in VendorMode]


def get_parser() -> ArgumentParser:
    parser = ArgumentParser("rust2rpm", formatter_class=RawTextHelpFormatter)

    # ==================== #
    # positional arguments #
    # ==================== #

    # pkgid: str | None = None
    parser.add_argument(
        "pkgid",
        nargs="?",
        help="""\
crate           (crate on crates.io)
crate@version   (pkgid on crates.io)
@version        (auto-detect crate name)""",
    )

    # ==================== #
    # options with a value #
    # ==================== #

    # config_file: str | None
    parser.add_argument(
        "-C",
        "--config-file",
        action="store",
        default=None,
        dest="config_file",
        help="Path to rust2rpm.toml config file (defaults to ./rust2rpm.toml)",
    )

    # output_directory: str | None
    parser.add_argument(
        "-o",
        "--output-directory",
        action="store",
        default=None,
        dest="output_directory",
        help="Target directory for any created files",
    )

    # path: str | None = None
    parser.add_argument(
        "--path",
        action="store",
        default=None,
        dest="path",
        help="Path to local project directory or Cargo.toml file to check instead of crates.io",
    )

    # target: str | None = None
    parser.add_argument(
        "-t",
        "--target",
        action="store",
        choices=TARGET_NAMES,
        default=None,
        dest="target",
        help="Distribution target",
    )

    # vendor: VendorMode = VendorMode.OFF
    parser.add_argument(
        "-V",
        "--vendor",
        action="store",
        choices=VENDOR_MODES,
        default=None,
        dest="vendor",
        help="Write a spec for building with vendored dependencies (default=off)",
    )

    # ==================== #
    # flag-only options    #
    # ==================== #

    # rpmautospec: bool | None = None
    parser.add_argument(
        "-a",
        "--rpmautospec",
        action="store_true",
        default=None,
        dest="rpmautospec",
        help="Use autorelease and autochangelog features",
    )
    parser.add_argument(
        "--no-rpmautospec",
        action="store_false",
        default=None,
        dest="rpmautospec",
        help="Do not use rpmautospec",
    )

    # auto_changelog_entry: bool = True
    parser.add_argument(
        "--no-auto-changelog-entry",
        action="store_false",
        dest="auto_changelog_entry",
        help="Do not generate a changelog entry",
    )

    # compat: bool = False
    parser.add_argument(
        "--compat",
        action="store_true",
        dest="compat",
        help="Create a compat package with appropriate version suffix",
    )

    # ignore_missing_license_files: bool = False
    parser.add_argument(
        "-I",
        "--ignore-missing-license-files",
        action="store_true",
        dest="ignore_missing_license_files",
        help=argparse.SUPPRESS,
    )

    # existence_check: bool = True
    parser.add_argument(
        "--no-existence-check",
        action="store_false",
        dest="existence_check",
        help="Do not check whether the package already exists in dist-git",
    )

    # offline: bool = False
    parser.add_argument(
        "-O",
        "--offline",
        action="store_true",
        dest="offline",
        help="Skip network queries to crates.io and / or src.fedoraproject.org",
    )

    # patch: bool = False
    parser.add_argument(
        "-p",
        "--patch",
        action="store_true",
        dest="patch",
        help="Do manual patching of Cargo.toml",
    )

    # patch_foreign: bool = True
    parser.add_argument(
        "--no-patch-foreign",
        action="store_false",
        dest="patch_foreign",
        help="Do not automatically drop foreign dependencies in Cargo.toml",
    )

    # relative_license_paths: bool = False
    parser.add_argument(
        "--relative-license-paths",
        action="store_true",
        dest="relative_license_paths",
        help="Put all license files in main license directory",
    )

    # reuse_patch: bool = False
    parser.add_argument(
        "-r",
        "--reuse-patch",
        action="store_true",
        dest="reuse_patch",
        help="Attempt to re-apply existing Cargo.toml patch",
    )

    # store_crate: bool = False
    parser.add_argument(
        "-s",
        "--store-crate",
        action="store_true",
        dest="store_crate",
        help="Store crate in current directory",
    )

    # validate_only: bool = False
    parser.add_argument(
        "-v",
        "--validate-only",
        action="store_true",
        dest="validate_only",
        help="Validate rust2rpm.toml config file and exit",
    )

    return parser


@dataclass
class Options:
    _: KW_ONLY

    # keep sorted alphabetically
    auto_changelog_entry: bool = True
    compat: bool = False
    existence_check: bool = True
    ignore_missing_license_files: bool = False
    offline: bool = False
    patch_foreign: bool = True
    patch: bool = False
    relative_license_paths: bool = False
    reuse_patch: bool = False
    rpmautospec: bool | None = None
    store_crate: bool = False
    validate_only: bool = False
    vendor: VendorMode = VendorMode.OFF


@dataclass(frozen=True)
class CliArgs:
    pkgid: str | None
    output_directory: Path | None
    path: Path | None
    config_file: Path | None
    target: Target
    options: Options

    @staticmethod
    def parse(args: list[str] | None = None) -> "CliArgs":
        parser = get_parser()
        parsed = parser.parse_args(args)

        output_directory = Path(parsed.output_directory) if parsed.output_directory else None
        path = Path(parsed.path) if parsed.path else None
        config_file = Path(parsed.config_file) if parsed.config_file else None
        target = Target(parsed.target) if parsed.target else Target(get_default_target())
        vendor = VendorMode(parsed.vendor) if parsed.vendor else VendorMode.OFF

        options = Options(
            auto_changelog_entry=parsed.auto_changelog_entry,
            compat=parsed.compat,
            existence_check=parsed.existence_check,
            ignore_missing_license_files=parsed.ignore_missing_license_files,
            offline=parsed.offline,
            patch_foreign=parsed.patch_foreign,
            patch=parsed.patch,
            relative_license_paths=parsed.relative_license_paths,
            reuse_patch=parsed.reuse_patch,
            rpmautospec=parsed.rpmautospec,
            store_crate=parsed.store_crate,
            validate_only=parsed.validate_only,
            vendor=vendor,
        )

        return CliArgs(
            pkgid=parsed.pkgid,
            output_directory=output_directory,
            path=path,
            config_file=config_file,
            target=target,
            options=options,
        )

    @property
    def name(self) -> str | None:
        if self.pkgid is None:
            return None

        if "@" in self.pkgid:
            name, _version = self.pkgid.split("@")
            return name if name != "" else None

        return self.pkgid

    @property
    def version(self) -> str | None:
        if self.pkgid is None:
            return None

        if "@" in self.pkgid:
            _name, version = self.pkgid.split("@")
            return version if version != "" else None

        return None
