import argparse
import configparser
import glob
import os
import pathlib
import re
import sys

from rust2rpm import licensing, generator, log, util
from rust2rpm.crate import process_project
from rust2rpm.cratesio import NoVersionsError
from rust2rpm.distgit import get_package_info
from rust2rpm.sysinfo import get_default_target


def package_name_suffixed(name, suffix):
    joiner = "_" if suffix and name[-1].isdigit() else ""
    return "rust-" + name + joiner + (suffix or "")


def detect_rpmautospec(default_target, spec_file):
    """Guess whether %autorelease+%autochangelog should be used

    Returns False if we're not on Fedora or if the spec file exists and
    wasn't using rpmautospec already.
    """

    # We default to on only for selected distros for now…
    if default_target not in {"fedora"}:
        return False

    try:
        text = spec_file.read_text()
    except FileNotFoundError:
        # A new file, let's try the new thing.
        return True

    # We are redoing an existing spec file. Figure out if it had
    # %autochangelog enabled before.
    autochangelog_re = r"^\s*%(?:autochangelog|\{\??autochangelog\})\b"
    return any(re.match(autochangelog_re, line) for line in text.splitlines())


def guess_crate_name():
    """Guess crate name from directory name and/or spec file name

    If a spec file is present, we use the %crate variable. This is the best
    option. But if we're in a new directory, and don't have a spec file yet,
    let's assume that this is a dist-git directory and extract the crate name.
    For compat packages, the directory name will contain a version suffix,
    but a compat package would almost always be created from an existing
    dist-git directory, hence there'd be a spec file, so we can ignore this.
    """
    specs = glob.glob("*.spec")

    if len(specs) > 1:
        log.error(
            f"Found multiple spec files in the current working directory; "
            + "unable to determine crate name automatically."
        )
        return None

    if len(specs) == 1:
        crate = None
        spec = specs[0]

        for line in open(spec):
            if m := re.match(r"^%(?:global|define)\s+crate\s+(\S+)\s+", line):
                if crate:
                    log.error(
                        f"Found multiple definitions of the '%crate' macro in {spec!r}; "
                        + f"unable to determine crate name automatically."
                    )
                    return None
                crate = m.group(1)
                if "%" in crate:
                    log.error(f"The value of the %crate macro appears to contain other macros and cannot be parsed.")
                    return None
        if crate:
            log.success(f"Found valid spec file {spec!r} for the {crate!r} crate.")
        else:
            log.error(f"Invalid spec file {spec!r}; unable to determine crate name automatically.")
        return crate

    dirname = os.path.basename(os.getcwd())
    if m := re.match("^rust-([a-z+0-9_-]+)$", dirname):
        crate = m.group(1)
        log.info(f"Continuing with crate name {crate!r} based on the current working directory.")
        return crate

    return None


def get_parser():
    default_target = get_default_target()

    parser = argparse.ArgumentParser("rust2rpm", formatter_class=argparse.RawTextHelpFormatter)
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
        default=True,
        dest="auto_changelog_entry",
        help="Do not generate a changelog entry",
    )
    parser.add_argument(
        "--no-existence-check",
        action="store_false",
        default=True,
        dest="existence_check",
        help="Do not check whether the package already exists in dist-git",
    )
    parser.add_argument("-", "--stdout", action="store_true", help="Print spec and patches into stdout")
    parser.add_argument(
        "-t",
        "--target",
        action="store",
        choices=("plain", "fedora", "mageia", "opensuse"),
        default=default_target,
        help="Distribution target",
    )
    parser.add_argument(
        "--no-patch-foreign",
        action="store_false",
        default=True,
        dest="patch_foreign",
        help="Do not automatically drop foreign dependencies in Cargo.toml",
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
        help="Use autorelease and autochangelog features",
    )
    parser.add_argument(
        "--no-rpmautospec",
        action="store_false",
        dest="rpmautospec",
        help="Do not use rpmautospec",
    )
    parser.add_argument(
        "--relative-license-paths",
        action="store_true",
        help="Put all license files in main license directory",
    )
    parser.add_argument(
        "--all-features",
        action="store_true",
        help="Activate all available features",
    )
    parser.add_argument(
        "--dynamic-buildrequires",
        action="store_true",
        default=None,
        help="Use dynamic BuildRequires feature",
    )
    parser.add_argument(
        "--no-dynamic-buildrequires",
        action="store_false",
        dest="dynamic_buildrequires",
        help="Do not use dynamic BuildRequires feature",
    )
    parser.add_argument(
        "--suffix",
        action="store",
        help="Package suffix",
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


@util.exit_on_common_errors()
def main():
    parser = get_parser()
    args = parser.parse_args()

    if args.show_license_map:
        licensing.dump_sdpx_to_fedora_map(sys.stdout)
        return

    if args.translate_license:
        license, comments = licensing.translate_license(args.target, args.crate)
        if comments:
            for comment in comments.split("\n"):
                log.info(comment)
        print(license)
        return

    if args.crate is None:
        args.crate = guess_crate_name()
        if args.crate is None:
            parser.error("crate/path argument missing and autodetection failed")

    try:
        name, diffs, metadata, doc_files, license_files = process_project(
            args.crate, args.version, args.patch, args.patch_foreign, args.store_crate
        )
    except NoVersionsError:
        log.error(f"No versions are available for crate {args.crate!r}.")
        sys.exit(1)

    pkg_name = package_name_suffixed(metadata.name, args.suffix)

    patch_files = (
        f"{metadata.name}-fix-metadata-auto.diff" if diffs[0] else None,
        f"{metadata.name}-fix-metadata.diff" if diffs[1] else None,
    )

    spec_file = pathlib.Path(f"{pkg_name}.spec")

    if args.target in {"fedora"} and args.existence_check and not os.path.exists(spec_file):
        # No specfile, so this is probably a new package
        if package_info := get_package_info(pkg_name):
            if args.suffix:
                log.warn(
                    f"Version {args.suffix}.* of the crate {metadata.name!r} is already "
                    + f"packaged for Fedora: {package_info['full_url']}"
                )
            else:
                log.warn(f"Crate {metadata.name!r} is already packaged for Fedora: {package_info['full_url']}")

            log.info("Re-run with --no-existence-check to create a new spec file from scratch.")
            sys.exit(1)

    if args.rpmautospec is None:
        args.rpmautospec = detect_rpmautospec(args.target, spec_file)

    if args.dynamic_buildrequires is None:
        args.dynamic_buildrequires = args.target == "fedora"

    packager = util.detect_packager()

    conf = configparser.ConfigParser(interpolation=configparser.ExtendedInterpolation())
    confs = conf.read([".rust2rpm.conf", "_rust2rpm.conf", "rust2rpm.conf"])

    # clean up configuration files with deprecated names
    if len(confs) > 1:
        log.error(
            "More than one *rust2rpm.conf file is present in this directory. "
            + "Ensure that there is only one, and that it has the correct contents."
        )
        sys.exit(1)

    if ".rust2rpm.conf" in confs and "rust2rpm.conf" not in confs:
        os.rename(".rust2rpm.conf", "rust2rpm.conf")
        log.info("Renamed deprecated, hidden .rust2rpm.conf file to rust2rpm.conf.")

    if "_rust2rpm.conf" in confs and "rust2rpm.conf" not in confs:
        os.rename("_rust2rpm.conf", "rust2rpm.conf")
        log.info("Renamed deprecated _rust2rpm.conf file to rust2rpm.conf.")

    if args.target not in conf:
        conf.add_section(args.target)

    conf_all_features = conf[args.target].getboolean("all-features")
    if conf_all_features is False and args.all_features:
        log.warn(
            'Conflicting settings for enabling all features: The setting is "false"'
            + 'in rust2rpm.conf but it was enabled with the "--all-features" CLI flag.'
        )

    spec_contents = generator.spec_file_render(
        args=args,
        pkg_name=pkg_name,
        crate=name,
        metadata=metadata,
        patch_file_automatic=patch_files[0],
        patch_file_manual=patch_files[1],
        packager=packager,
        doc_files=doc_files,
        license_files=license_files,
        distconf=conf[args.target],
        all_features=conf_all_features or args.all_features,
    )

    if args.stdout:
        print(f"# {spec_file}")
        print(spec_contents)
        for fname, diff in zip(patch_files, diffs):
            if fname:
                print(f"# {fname}")
                print("".join(diff), end="")
    else:
        with open(spec_file, "w") as fobj:
            fobj.write(spec_contents)
        log.success(f"Generated: {fobj.name}")
        for fname, diff in zip(patch_files, diffs):
            if fname:
                with open(fname, "w") as fobj:
                    fobj.writelines(diff)
                log.success(f"Generated: {fobj.name}")


if __name__ == "__main__":
    main()
