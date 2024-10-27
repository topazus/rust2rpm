import argparse
from argparse import ArgumentParser, RawTextHelpFormatter
from dataclasses import dataclass
from enum import StrEnum


class Target(StrEnum):
    FEDORA = "fedora"
    OPENSUSE = "opensuse"
    EPEL8 = "epel8"
    MAGEIA = "mageia"
    PLAIN = "plain"


TARGET_NAMES = [target.value for target in Target]


def get_parser() -> ArgumentParser:
    parser = ArgumentParser("rust2rpm", formatter_class=RawTextHelpFormatter)
    parser.add_argument(
        "--show-license-map",
        action="store_true",
        help="Print license mappings and exit",
    )
    parser.add_argument(
        "--translate-license",
        action="store_true",
        help="Print mapping for specified license and exit",
    )
    parser.add_argument(
        "--no-auto-changelog-entry",
        action="store_false",
        dest="auto_changelog_entry",
        help="Do not generate a changelog entry",
    )
    parser.add_argument(
        "--no-existence-check",
        action="store_false",
        dest="existence_check",
        help="Do not check whether the package already exists in dist-git",
    )
    parser.add_argument(
        "-t",
        "--target",
        action="store",
        choices=TARGET_NAMES,
        default=None,
        help="Distribution target",
    )
    parser.add_argument(
        "--no-patch-foreign",
        action="store_false",
        dest="patch_foreign",
        help="Do not automatically drop foreign dependencies in Cargo.toml",
    )
    parser.add_argument(
        "-I",
        "--ignore-missing-license-files",
        action="store_true",
        dest="ignore_missing_license_files",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "-p",
        "--patch",
        action="store_true",
        help="Do manual patching of Cargo.toml",
    )
    parser.add_argument(
        "-s",
        "--store-crate",
        action="store_true",
        help="Store crate in current directory",
    )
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
    parser.add_argument(
        "--relative-license-paths",
        action="store_true",
        help="Put all license files in main license directory",
    )
    parser.add_argument(
        "--compat",
        action="store_true",
        help="Create a compat package with appropriate version suffix",
    )
    parser.add_argument(
        "-i",
        "--interactive",
        action="store_true",
        help="Enable interactive mode",
    )
    parser.add_argument(
        "-V",
        "--vendor",
        action="store_true",
        help="Create a vendor tarball and write a spec for building with vendored dependencies",
    )
    parser.add_argument(
        "-l",
        "--legacy",
        action="store_true",
        help="Generate a spec file that is compatible with older versions of RPM",
    )
    parser.add_argument(
        "-v",
        "--validate-only",
        action="store_true",
        help="Validate rust2rpm.toml config file and exit",
    )
    parser.add_argument(
        "crate",
        help="crates.io name\n" "path/to/local.crate\n" "path/to/project/",
        nargs="?",
    )
    parser.add_argument(
        "version",
        nargs="?",
        help="crates.io version",
    )

    return parser


@dataclass(frozen=True)
class CliArgs:
    # arguments
    crate: str | None
    version: str | None
    target: Target | None

    # flags (keep sorted alphabetically)
    do_auto_changelog_entry: bool
    do_compat: bool
    do_existence_check: bool
    do_ignore_missing_license_files: bool
    do_interactive: bool
    do_legacy: bool
    do_patch_foreign: bool
    do_patch: bool
    do_relative_license_paths: bool
    do_rpmautospec: bool | None
    do_show_license_map: bool
    do_store_crate: bool
    do_translate_license: bool
    do_validate_only: bool
    do_vendor: bool

    @staticmethod
    def parse(args: list[str] | None = None) -> "CliArgs":
        parser = get_parser()
        parsed = parser.parse_args(args)

        return CliArgs(
            # arguments
            crate=parsed.crate,
            version=parsed.version,
            target=Target(parsed.target) if parsed.target else None,
            # flags (keep sorted alphabetically)
            do_auto_changelog_entry=parsed.auto_changelog_entry,
            do_compat=parsed.compat,
            do_existence_check=parsed.existence_check,
            do_ignore_missing_license_files=parsed.ignore_missing_license_files,
            do_interactive=parsed.interactive,
            do_legacy=parsed.legacy,
            do_patch_foreign=parsed.patch_foreign,
            do_patch=parsed.patch,
            do_relative_license_paths=parsed.relative_license_paths,
            do_rpmautospec=parsed.rpmautospec,
            do_show_license_map=parsed.show_license_map,
            do_store_crate=parsed.store_crate,
            do_translate_license=parsed.translate_license,
            do_validate_only=parsed.validate_only,
            do_vendor=parsed.vendor,
        )
