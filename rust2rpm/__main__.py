import os
import pathlib
import sys
from typing import Optional
import tarfile
import re
import tomllib
import traceback
import termcolor
import contextlib

from cargo2rpm.semver import Version

from rust2rpm import log
from rust2rpm.cli import get_parser
from rust2rpm.conf import load_config, TomlConf
from rust2rpm.crate import InvalidProjectError, InvalidVersionError, process_project
from rust2rpm.cratesio import NoVersionsError
from rust2rpm.distgit import get_package_info
from rust2rpm.generator import spec_render_crate, spec_render_epel8, spec_render_project, spec_render_workspace
from rust2rpm.licensing import dump_sdpx_to_fedora_map, translate_license
from rust2rpm.metadata import guess_main_package, warn_if_package_uses_restrictive_dependencies
from rust2rpm.utils import (
    detect_packager,
    detect_rpmautospec,
    exit_on_common_errors,
    guess_crate_name,
    package_name_compat,
    package_name_suffixed,
)


def validate_extra_sources_patches(
    tomlconf: TomlConf, vendor_tarball: Optional[str], patch_files: tuple[Optional[str], Optional[str]]
):
    if extra_sources := tomlconf.package_extra_sources:
        min_source_number = 2 if vendor_tarball else 1

        for extra_source in extra_sources:
            if extra_source.number == 0:
                log.error(
                    f"Extra source {extra_source.file!r} conflicts with the primary tarball. "
                    f"Use a number larger than {min_source_number} instead."
                )
                sys.exit(1)
            if extra_source.number == 1 and vendor_tarball:
                log.error(
                    f"Extra source {extra_source.file!r} conflicts with the vendor tarball. "
                    f"Use a number larger than {min_source_number} instead."
                )
                sys.exit(1)

            # no conflict now, but maybe later
            if extra_source.number < 2:
                log.warn(
                    f"Extra source {extra_source.file!r} might conflict with other files in the future. "
                    "Using source numbers >= 2 is recommended."
                )

    if extra_patches := tomlconf.package_extra_patches:
        min_patch_number = 0
        if patch_files[0]:
            min_patch_number += 1
        if patch_files[1]:
            min_patch_number += 1

        for extra_patch in extra_patches:
            if extra_patch.number == 0 and patch_files[0]:
                log.error(
                    f"Extra patch {extra_patch.file!r} conflicts with the automatically generated patch. "
                    f"Use a number larger than {min_patch_number} instead."
                )
                sys.exit(1)
            if extra_patch.number == 0 and patch_files[1]:
                log.error(
                    f"Extra patch {extra_patch.file!r} conflicts with the manually created patch. "
                    f"Use a number larger than {min_patch_number} instead."
                )
                sys.exit(1)
            if extra_patch.number == 1 and patch_files[0] and patch_files[1]:
                log.error(
                    f"Extra patch {extra_patch.file!r} conflicts with the manually created patch. "
                    f"Use a number larger than {min_patch_number} instead."
                )
                sys.exit(1)

            # no conflict now, but maybe later
            if extra_patch.number < 2:
                log.warn(
                    f"Extra patch {extra_patch.file!r} might conflict with other patches in the future. "
                    "Using patch numbers >= 2 is recommended."
                )


@exit_on_common_errors()
def main(overrides = None):
    if not overrides:
        overrides = {}
    parser = get_parser()
    args = parser.parse_args()

    for ovrdarg, value in overrides.items():
        setattr(args, ovrdarg, value)

    if args.show_license_map:
        dump_sdpx_to_fedora_map(sys.stdout)
        return

    if args.translate_license:
        license_str, comments = translate_license(args.target, args.crate)
        if comments:
            for comment in comments.split("\n"):
                log.info(comment)
        print(license_str)
        return

    if args.recursive:
        print(f"now processing: {args.crate}")
        main({"recursive":False, "store_crate": True})
        pwd :str = os.getcwd()
        if not any(value in args.crate for value in (".", "/")):
            crate = list((filter(lambda x : re.match(rf"{re.escape(args.crate)}.*\.crate", x),os.listdir())))[0]
            with tarfile.open(crate, mode='r') as tar_ref:
                tar_ref.extractall("./tempcrate")
            os.chdir('./tempcrate')
            os.chdir(os.listdir()[0])

        else:
            os.chdir(args.crate)
        with open("./Cargo.lock", mode="rb") as f:
            lockfile = tomllib.load(f)
        lockfile = [x["name"] for x in lockfile["package"]]
        print(f"checking {len(lockfile)} packages for existence in dist-git")
        need_packaging = [(get_package_info(f"rust-{x}")is None) for x in lockfile]
        os.chdir(pwd)
        try:
            os.remove("./tempcrate/*")
        except FileNotFoundError:
            contextlib.suppress
        print(f"generating spec files for the folowing packages: {', '.join(need_packaging)}")
        errors: list[str]= []
        for i in need_packaging:
            print(f"processing {i}")
            try:
                main({  "recursive": False,
                    "store_crate": False,
                    "ignore_missing_license_files": True,
                    "crate": i,
                    "no_existence_check": True,
                    "patch": False,


                })
            except:
                print(traceback.format_exc())
                errors.append(i)
            if errors:
                termcolor.cprint(f"the following packages did not package scsessfully. please investigate them", "red")
                termcolor.cprint( (", ".join(errors)), "red")
        exit()




    if args.crate is None:
        args.crate = guess_crate_name()
        if args.crate is None:
            parser.error("crate/path argument missing and autodetection failed")

    # validate config and exit early if config is invalid
    tomlconf = load_config(None, args.target)
    do_patch = args.patch or tomlconf.package_cargo_toml_patch_comments is not None
    do_patch_foreign = args.patch_foreign
    do_vendor = args.vendor or args.target == "epel8"

    try:
        project, version, diffs, metadata, doc_files, license_files, is_local, vendor_tarball = process_project(
            args.crate, args.version, do_patch, do_patch_foreign, args.store_crate, do_vendor
        )
    except NoVersionsError:
        log.error(f"No versions are available for crate {args.crate!r}.")
        sys.exit(1)
    except InvalidProjectError:
        log.error(f"Invalid argument: {args.crate!r} is not a local file or directory")
        sys.exit(1)
    except InvalidVersionError:
        log.error(
            "Could not determine project name and version automatically. "
            "Please specify the project version on the command line."
        )
        sys.exit(1)

    if not license_files and not args.ignore_missing_license_files:
        log.error(
            "No license files were detected. "
            "In almost all cases, this is an issue with the upstream project that should be reported."
        )
        log.info(
            "To temporarily ignore this issue, use the '--ignore-missing-license-files' / '-I' flag - "
            "for example, when manually including license files from the upstream project, or for test builds."
        )
        sys.exit(1)

    if metadata.is_workspace():
        base_name = project
        rpm_name = project

    elif is_local:
        base_name = metadata.packages[0].name
        rpm_name = base_name

    else:
        base_name = metadata.packages[0].name

        if args.compat:
            rpm_name = package_name_compat(base_name, version)
        else:
            rpm_name = package_name_suffixed(base_name, None)

    patch_files = (
        f"{base_name}-fix-metadata-auto.diff" if diffs[0] else None,
        f"{base_name}-fix-metadata.diff" if diffs[1] else None,
    )

    spec_file = pathlib.Path(f"{rpm_name}.spec")

    if args.target in {"fedora"} and args.existence_check and not os.path.exists(spec_file):
        # No specfile, so this is probably a new package
        if package_info := get_package_info(rpm_name):
            if args.compat:
                version_suffix = rpm_name.removeprefix(base_name)
                log.warn(
                    f"Version {version_suffix}.* of the crate {base_name!r} is already "
                    f"packaged for Fedora: {package_info['full_url']}"
                )
            else:
                log.warn(f"Crate {base_name!r} is already packaged for Fedora: {package_info['full_url']}")

            log.info("Re-run with --no-existence-check to create a new spec file from scratch.")
            sys.exit(1)

    if args.rpmautospec is None:
        args.rpmautospec = detect_rpmautospec(args.target, spec_file)

    packager = detect_packager()

    # reload and re-validate config with known feature names
    if not metadata.is_workspace():
        tomlconf = load_config(metadata.packages[0].get_feature_names(), args.target)
    else:
        tomlconf = load_config(set(), args.target)

    # basic validation for extra sources and patches
    validate_extra_sources_patches(tomlconf, vendor_tarball, patch_files)

    # special handling for epel8 target
    if args.target == "epel8":
        if metadata.is_workspace():
            try:
                package = guess_main_package(metadata, hint=project, interactive=args.interactive)
            except ValueError:
                sys.exit(1)
        else:
            package = metadata.packages[0]

        if build_meta := Version.parse(package.version).build:
            log.error(f"Crate version {package.version!r} contains build metadata: '+{build_meta}'")
            log.error(f"This is not supported by rust2rpm; remove the '+{build_meta}' suffix.")
            sys.exit(1)

        if vendor_tarball and not (package.is_bin() or package.is_cdylib()):
            log.error("Building library-only crates with vendored dependencies is not supported.")
            sys.exit(1)

        if tomlconf.package_cargo_toml_patch_comments and patch_files[1] is None:
            log.error(
                "The rust2rpm.toml configuration file specifies comments for a Cargo.toml patch, "
                "but Cargo.toml was not patched."
            )
            sys.exit(1)

        if tomlconf.package_url:
            log.error(
                "The rust2rpm.toml configuration file specifies an override for the package URL, "
                "but this is not valid for crates packaged from crates.io."
            )
            sys.exit(1)

        if tomlconf.package_source_url:
            log.error(
                "The rust2rpm.toml configuration file specifies an override for the Source URL, "
                "but this is not valid for crates packaged from crates.io."
            )
            sys.exit(1)

        warn_if_package_uses_restrictive_dependencies(package)

        try:
            spec_contents = spec_render_epel8(
                metadata=metadata,
                rpm_name=rpm_name,
                patch_file_automatic=patch_files[0],
                patch_file_manual=patch_files[1],
                license_files=license_files,
                doc_files=doc_files,
                vendor_tarball=vendor_tarball,
                tomlconf=tomlconf,
                rpmautospec=args.rpmautospec,
                auto_changelog_entry=args.auto_changelog_entry,
                packager=packager,
            )
        except ValueError as exc:
            # this can happen for weird version requirements in ancient crates
            # that cannot be translated correctly into RPM dependencies
            log.error(f"Could not generate spec file due to invalid version requirement: {str(exc)}")
            sys.exit(1)

    # package for a workspace project
    elif metadata.is_workspace():
        try:
            main_package = guess_main_package(metadata, hint=project, interactive=args.interactive)
        except ValueError:
            sys.exit(1)

        spec_contents = spec_render_workspace(
            metadata=metadata,
            main_package=main_package,
            upstream_version=version,
            target=args.target,
            legacy=args.legacy,
            rpm_name=rpm_name,
            license_files=license_files,
            doc_files=doc_files,
            vendor_tarball=vendor_tarball,
            tomlconf=tomlconf,
            rpmautospec=args.rpmautospec,
            auto_changelog_entry=args.auto_changelog_entry,
            packager=packager,
        )

    # package for non-crate, non-workspace project
    elif is_local:
        package = metadata.packages[0]

        if build_meta := Version.parse(package.version).build:
            log.error(f"Crate version {package.version!r} contains build metadata: '+{build_meta}'")
            log.error(f"This is not supported by rust2rpm; remove the '+{build_meta}' suffix.")
            sys.exit(1)

        if tomlconf.package_cargo_toml_patch_comments and patch_files[1] is None:
            log.error(
                "The rust2rpm.toml configuration file specifies comments for a Cargo.toml patch, "
                "but Cargo.toml was not patched."
            )
            sys.exit(1)

        warn_if_package_uses_restrictive_dependencies(package)

        spec_contents = spec_render_project(
            metadata=metadata,
            upstream_version=version,
            target=args.target,
            legacy=args.legacy,
            rpm_name=rpm_name,
            patch_file_automatic=patch_files[0],
            patch_file_manual=patch_files[1],
            license_files=license_files,
            doc_files=doc_files,
            vendor_tarball=vendor_tarball,
            tomlconf=tomlconf,
            rpmautospec=args.rpmautospec,
            auto_changelog_entry=args.auto_changelog_entry,
            packager=packager,
        )

    # package for an actual Rust crate
    else:
        package = metadata.packages[0]

        if build_meta := Version.parse(package.version).build:
            log.error(f"Crate version {package.version!r} contains build metadata: '+{build_meta}'")
            log.error(f"This is not supported by rust2rpm; remove the '+{build_meta}' suffix.")
            sys.exit(1)

        if vendor_tarball and not (package.is_bin() or package.is_cdylib()):
            log.error("Building library-only crates with vendored dependencies is not supported.")
            sys.exit(1)

        if tomlconf.package_cargo_toml_patch_comments and patch_files[1] is None:
            log.error(
                "The rust2rpm.toml configuration file specifies comments for a Cargo.toml patch, "
                "but Cargo.toml was not patched."
            )
            sys.exit(1)

        if tomlconf.package_url:
            log.error(
                "The rust2rpm.toml configuration file specifies an override for the package URL, "
                "but this is not valid for crates packaged from crates.io."
            )
            sys.exit(1)

        if tomlconf.package_source_url:
            log.error(
                "The rust2rpm.toml configuration file specifies an override for the Source URL, "
                "but this is not valid for crates packaged from crates.io."
            )
            sys.exit(1)

        warn_if_package_uses_restrictive_dependencies(package)

        try:
            spec_contents = spec_render_crate(
                metadata=metadata,
                upstream_version=version,
                target=args.target,
                legacy=args.legacy,
                rpm_name=rpm_name,
                compat=args.compat,
                patch_file_automatic=patch_files[0],
                patch_file_manual=patch_files[1],
                license_files=license_files,
                doc_files=doc_files,
                vendor_tarball=vendor_tarball,
                tomlconf=tomlconf,
                relative_license_paths=args.relative_license_paths,
                rpmautospec=args.rpmautospec,
                auto_changelog_entry=args.auto_changelog_entry,
                packager=packager,
            )
        except ValueError as exc:
            # this can happen for weird version requirements in ancient crates
            # that cannot be translated correctly into RPM dependencies
            log.error(f"Could not generate spec file due to invalid version requirement: {str(exc)}")
            sys.exit(1)

    with open(spec_file, "w") as fobj:
        fobj.write(spec_contents)
    log.success(f"Generated: {fobj.name}")

    for fname, diff in zip(patch_files, diffs):
        if fname and diff:
            with open(fname, "w") as fobj:
                fobj.write("\n".join(diff) + "\n")
            log.success(f"Generated: {fobj.name}")


if __name__ == "__main__":
    main()
