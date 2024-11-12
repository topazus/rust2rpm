import argparse
from argparse import ArgumentParser, RawTextHelpFormatter
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class Target(StrEnum):
    FEDORA = "fedora"
    OPENSUSE = "opensuse"
    EPEL8 = "epel8"
    MAGEIA = "mageia"
    PLAIN = "plain"


TARGET_NAMES = [target.value for target in Target]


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

    # legacy: bool = False
    parser.add_argument(
        "-l",
        "--legacy",
        action="store_true",
        dest="legacy",
        help="Generate a spec file that is compatible with older versions of RPM",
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

    # vendor: bool = False
    parser.add_argument(
        "-V",
        "--vendor",
        action="store_true",
        dest="vendor",
        help="Create a vendor tarball and write a spec for building with vendored dependencies",
    )

    return parser


@dataclass(frozen=True)
class CliArgs:
    # arguments
    pkgid: str | None
    output_directory: Path | None
    path: str | None
    target: Target | None

    # flags (keep sorted alphabetically)
    do_auto_changelog_entry: bool
    do_compat: bool
    do_existence_check: bool
    do_ignore_missing_license_files: bool
    do_legacy: bool
    do_offline: bool
    do_patch_foreign: bool
    do_patch: bool
    do_relative_license_paths: bool
    do_rpmautospec: bool | None
    do_store_crate: bool
    do_validate_only: bool
    do_vendor: bool

    @staticmethod
    def parse(args: list[str] | None = None) -> "CliArgs":
        parser = get_parser()
        parsed = parser.parse_args(args)

        return CliArgs(
            # arguments
            pkgid=parsed.pkgid,
            output_directory=Path(parsed.output_directory) if parsed.output_directory else None,
            path=parsed.path,
            target=Target(parsed.target) if parsed.target else None,
            # flags (keep sorted alphabetically)
            do_auto_changelog_entry=parsed.auto_changelog_entry,
            do_compat=parsed.compat,
            do_existence_check=parsed.existence_check,
            do_ignore_missing_license_files=parsed.ignore_missing_license_files,
            do_legacy=parsed.legacy,
            do_offline=parsed.offline,
            do_patch_foreign=parsed.patch_foreign,
            do_patch=parsed.patch,
            do_relative_license_paths=parsed.relative_license_paths,
            do_rpmautospec=parsed.rpmautospec,
            do_store_crate=parsed.store_crate,
            do_validate_only=parsed.validate_only,
            do_vendor=parsed.vendor,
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
