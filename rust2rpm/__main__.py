import sys
from pathlib import Path

from cargo2rpm.semver import Version

from rust2rpm import log
from rust2rpm.cli import CliArgs, Options, Target
from rust2rpm.conf import TomlConf, load_config_ini, load_config_toml
from rust2rpm.cratesio import NoVersionsError
from rust2rpm.distgit import get_package_info
from rust2rpm.generator import spec_render_crate, spec_render_epel8, spec_render_project, spec_render_workspace
from rust2rpm.generator_ng import (
    CrateTemplate,
    EpelEightTemplate,
    InvalidMetadataError,
    ProjectTemplate,
    WorkspaceTemplate,
)
from rust2rpm.metadata import guess_main_package, warn_if_package_uses_restrictive_dependencies
from rust2rpm.project import CrateProject, InvalidVersionError, LocalProject, OfflineError, Project
from rust2rpm.utils import detect_packager, detect_rpmautospec, guess_crate_name


def validate_extra_sources(conf: TomlConf, vendor_tarball: str | None):
    if extra_sources := conf.package.extra_sources:
        min_source_number = 2 if vendor_tarball else 1
        safe_source_number = 2

        for extra_source in extra_sources:
            if extra_source.number == 0:
                log.error(
                    f"Extra source {extra_source.file!r} conflicts with the primary tarball. "
                    f"Use a number larger than {min_source_number} instead.",
                )
                sys.exit(1)
            if extra_source.number == 1 and vendor_tarball:
                log.error(
                    f"Extra source {extra_source.file!r} conflicts with the vendor tarball. "
                    f"Use a number larger than {min_source_number} instead.",
                )
                sys.exit(1)

            # no conflict now, but maybe later
            if extra_source.number < safe_source_number:
                log.warn(
                    f"Extra source {extra_source.file!r} might conflict with other files in the future. "
                    "Using source numbers >= 2 is recommended.",
                )


def validate_extra_patches(conf: TomlConf, patch_files: tuple[Path | None, Path | None]):
    if extra_patches := conf.package.extra_patches:
        min_patch_number = 0
        if patch_files[0]:
            min_patch_number += 1
        if patch_files[1]:
            min_patch_number += 1
        safe_patch_number = 2

        for extra_patch in extra_patches:
            if extra_patch.number == 0 and patch_files[0]:
                log.error(
                    f"Extra patch {extra_patch.file!r} conflicts with the automatically generated patch. "
                    f"Use a number larger than {min_patch_number} instead.",
                )
                sys.exit(1)
            if extra_patch.number == 0 and patch_files[1]:
                log.error(
                    f"Extra patch {extra_patch.file!r} conflicts with the manually created patch. "
                    f"Use a number larger than {min_patch_number} instead.",
                )
                sys.exit(1)
            if extra_patch.number == 1 and patch_files[0] and patch_files[1]:
                log.error(
                    f"Extra patch {extra_patch.file!r} conflicts with the manually created patch. "
                    f"Use a number larger than {min_patch_number} instead.",
                )
                sys.exit(1)

            # no conflict now, but maybe later
            if extra_patch.number < safe_patch_number:
                log.warn(
                    f"Extra patch {extra_patch.file!r} might conflict with other patches in the future. "
                    "Using patch numbers >= 2 is recommended.",
                )


def load_config(
    target: str,
    *,
    path: Path | None = None,
    features: set[str] | None = None,
    migrate: bool = False,
) -> TomlConf:
    ini_paths = [".rust2rpm.conf", "_rust2rpm.conf", "rust2rpm.conf"]
    toml_path = path or Path("rust2rpm.toml")

    # check if both new and old config format are present
    if path is None:
        for ini_path in ini_paths:
            if Path(ini_path).exists() and toml_path.exists():
                log.error(f"Both rust2rpm.toml and {ini_path!s} exist.")
                sys.exit(1)

    tomlconf = load_config_toml(toml_path, features)
    if tomlconf is not None:
        return tomlconf

    distconf = load_config_ini(ini_paths, target, features)
    if distconf is not None:

        log.warn(
            "The rust2rpm.conf file format is deprecated and support for it will be removed "
            "removed in a future release of rust2rpm. The current settings have been "
            "automatically migrated to the new TOML based format (rust2rpm.toml).",
        )

        if migrate:
            # automatically migrate to TOML format
            with toml_path.open("w") as file:
                file.write(distconf.migrate(features))

            for ini_path in ini_paths:
                if Path(ini_path).exists():
                    Path(ini_path).unlink()

        return distconf.upgrade()

    return TomlConf()


def load_project(args: CliArgs, conf: TomlConf) -> Project:
    project: Project

    try:
        if args.path:
            if args.path.is_dir():
                project = LocalProject.from_project_folder(
                    args.path,
                    args.name,
                    args.version,
                    conf,
                    args.options,
                )
                name = project.name
                return project

            if args.path.name == "Cargo.toml":
                project = LocalProject.from_cargo_toml_path(
                    args.path,
                    args.name,
                    args.version,
                    conf,
                    args.options,
                )
                name = project.name
                return project

            if args.path.name.endswith(".crate"):
                project = CrateProject.from_local_crate(
                    args.path,
                    conf,
                    args.options,
                )
                name = project.name
                return project

            msg = (
                "Invalid path argument."
                if args.path.exists()
                else f"Invalid path argument: {args.path!s} is not a local file or directory"
            )
            log.error(msg)
            sys.exit(1)

        else:  # pragma nocover: requires internet access
            if guessed_name := args.name or guess_crate_name():
                name = guessed_name
            else:
                log.error("Neither pkgid nor --path was specified and auto-detection failed.")
                sys.exit(1)

            project = CrateProject.from_crates_io(
                name,
                args.version,
                conf,
                args.options,
            )

    except NoVersionsError:  # pragma nocover: requires internet access
        log.error(f"No versions are available for crate {name!r}.")
        sys.exit(1)

    except InvalidVersionError:
        log.error(
            "Could not determine project name and version automatically. "
            "Please specify the project version on the command line.",
        )
        sys.exit(1)

    except OfflineError as exc:
        log.error(str(exc))
        sys.exit(1)

    else:
        return project


def use_rpmautospec(args: CliArgs, spec_file: Path) -> bool:
    return detect_rpmautospec(args.target, spec_file) if args.options.rpmautospec is None else args.options.rpmautospec


def patch_file_names(project: Project, args: CliArgs) -> tuple[Path | None, Path | None]:
    target_directory = args.output_directory or Path()
    return (
        target_directory / f"{project.name}-fix-metadata-auto.diff" if project.automatic_diff else None,
        target_directory / f"{project.name}-fix-metadata.diff" if project.manual_diff else None,
    )


def existence_check(project: Project, args: CliArgs, spec_file: Path):  # pragma nocover: requires internet access
    if (
        args.target in {Target.FEDORA}
        and args.options.existence_check
        and not args.options.offline
        and not spec_file.exists()
        and (package_info := get_package_info(project.rpm_name))
    ):
        if args.options.compat:
            version_suffix = project.rpm_name.removeprefix(project.name)
            log.warn(
                f"Version {version_suffix}.* of the crate {project.name!r} is already "
                f"packaged for Fedora: {package_info['full_url']}",
            )
        else:
            log.warn(f"Crate {project.name!r} is already packaged for Fedora: {package_info['full_url']}")

        log.info("Re-run with --no-existence-check to create a new spec file from scratch.")
        sys.exit(1)


def license_file_check(project: Project, options: Options):
    if not project.license_files and not options.ignore_missing_license_files:
        log.error(
            "No license files were detected. "
            "In almost all cases, this is an issue with the upstream project that should be reported.",
        )
        log.info(
            "To temporarily ignore this issue, use the '--ignore-missing-license-files' / '-I' flag - "
            "for example, when manually including license files from the upstream project, or for test builds.",
        )
        sys.exit(1)


def handle_crate(project: CrateProject, args: CliArgs, conf: TomlConf) -> tuple[Path, str, Path | None, Path | None]:
    package = project.metadata.packages[0]
    spec_file = (args.output_directory or Path()) / f"{project.rpm_name}.spec"
    patch_files = patch_file_names(project, args)
    packager = detect_packager()

    license_file_check(project, args.options)
    existence_check(project, args, spec_file)

    # basic validation for extra sources and patches
    validate_extra_sources(conf, project.vendor_tarball)
    validate_extra_patches(conf, patch_files)

    if build_meta := Version.parse(package.version).build:
        log.error(f"Crate version {package.version!r} contains build metadata: '+{build_meta}'")
        log.error(f"This is not supported by rust2rpm; remove the '+{build_meta}' suffix.")
        sys.exit(1)

    if project.vendor_tarball and not (package.is_bin() or package.is_cdylib()):
        log.error("Building library-only crates with vendored dependencies is not supported.")
        sys.exit(1)

    if conf.package.cargo_toml_patch_comments and patch_files[1] is None:
        log.error(
            "The rust2rpm.toml configuration file specifies comments for a Cargo.toml patch, "
            "but Cargo.toml was not patched.",
        )
        sys.exit(1)

    if conf.package.url:
        log.error(
            "The rust2rpm.toml configuration file specifies an override for the package URL, "
            "but this is not valid for crates packaged from crates.io.",
        )
        sys.exit(1)

    if conf.package.source_url:
        log.error(
            "The rust2rpm.toml configuration file specifies an override for the Source URL, "
            "but this is not valid for crates packaged from crates.io.",
        )
        sys.exit(1)

    warn_if_package_uses_restrictive_dependencies(package)

    try:
        spec_contents_old = spec_render_crate(
            metadata=project.metadata,
            upstream_version=project.version,
            target=args.target,
            legacy=args.options.legacy,
            rpm_name=project.rpm_name,
            compat=args.options.compat,
            patch_file_automatic=patch_files[0].name if patch_files[0] else None,
            patch_file_manual=patch_files[1].name if patch_files[1] else None,
            license_files=project.license_files,
            doc_files=project.doc_files,
            vendor_tarball=project.vendor_tarball,
            tomlconf=conf,
            relative_license_paths=args.options.relative_license_paths,
            rpmautospec=use_rpmautospec(args, spec_file),
            auto_changelog_entry=args.options.auto_changelog_entry,
            packager=packager,
        )

        generator = CrateTemplate(
            project=project,
            conf=conf,
            target=args.target,
            legacy=args.options.legacy,
            date=None,
            packager=packager,
            use_relative_license_paths=args.options.relative_license_paths,
            use_rpmautospec=use_rpmautospec(args, spec_file),
            make_changelog_entry=args.options.auto_changelog_entry,
        )
        spec_contents = generator.render()

    except InvalidMetadataError as exc:
        # this can happen for crates that do not specify a license
        log.error(str(exc.args))
        sys.exit(1)

    except ValueError as exc:
        # this can happen for weird version requirements in ancient crates
        # that cannot be translated correctly into RPM dependencies
        log.error(f"Could not generate spec file due to invalid version requirement: {exc!s}")
        sys.exit(1)

    if spec_contents_old != spec_contents:
        import difflib

        diff = "\n".join(
            difflib.unified_diff(spec_contents_old.splitlines(), spec_contents.splitlines()),
        )

        with Path("spec.diff").open("w") as file:
            file.write(diff)

        log.warn("Difference between old and new rendering paths - written to spec.diff")

    return spec_file, spec_contents, patch_files[0], patch_files[1]


def handle_epel8(project: CrateProject, args: CliArgs, conf: TomlConf) -> tuple[Path, str, Path | None, Path | None]:
    package = project.metadata.packages[0]
    spec_file = (args.output_directory or Path()) / f"{project.rpm_name}.spec"
    patch_files = patch_file_names(project, args)
    packager = detect_packager()

    license_file_check(project, args.options)
    existence_check(project, args, spec_file)

    # basic validation for extra sources and patches
    validate_extra_sources(conf, project.vendor_tarball)
    validate_extra_patches(conf, patch_files)

    if build_meta := Version.parse(package.version).build:
        log.error(f"Crate version {package.version!r} contains build metadata: '+{build_meta}'")
        log.error(f"This is not supported by rust2rpm; remove the '+{build_meta}' suffix.")
        sys.exit(1)

    if project.vendor_tarball and not (package.is_bin() or package.is_cdylib()):
        log.error("Building library-only crates with vendored dependencies is not supported.")
        sys.exit(1)

    if conf.package.cargo_toml_patch_comments and patch_files[1] is None:
        log.error(
            "The rust2rpm.toml configuration file specifies comments for a Cargo.toml patch, "
            "but Cargo.toml was not patched.",
        )
        sys.exit(1)

    if conf.package.url:
        log.error(
            "The rust2rpm.toml configuration file specifies an override for the package URL, "
            "but this is not valid for crates packaged from crates.io.",
        )
        sys.exit(1)

    if conf.package.source_url:
        log.error(
            "The rust2rpm.toml configuration file specifies an override for the Source URL, "
            "but this is not valid for crates packaged from crates.io.",
        )
        sys.exit(1)

    warn_if_package_uses_restrictive_dependencies(package)

    try:
        spec_contents_old = spec_render_epel8(
            metadata=project.metadata,
            rpm_name=project.rpm_name,
            patch_file_automatic=patch_files[0].name if patch_files[0] else None,
            patch_file_manual=patch_files[1].name if patch_files[1] else None,
            license_files=project.license_files,
            doc_files=project.doc_files,
            vendor_tarball=project.vendor_tarball,
            tomlconf=conf,
            rpmautospec=use_rpmautospec(args, spec_file),
            auto_changelog_entry=args.options.auto_changelog_entry,
            packager=packager,
        )

        generator = EpelEightTemplate(
            project=project,
            conf=conf,
            date=None,
            packager=packager,
            use_rpmautospec=use_rpmautospec(args, spec_file),
            make_changelog_entry=args.options.auto_changelog_entry,
        )
        spec_contents = generator.render()

    except InvalidMetadataError as exc:
        # this can happen for crates that do not specify a license
        log.error(str(exc.args))
        sys.exit(1)

    except ValueError as exc:
        # this can happen for weird version requirements in ancient crates
        # that cannot be translated correctly into RPM dependencies
        log.error(f"Could not generate spec file due to invalid version requirement: {exc!s}")
        sys.exit(1)

    if spec_contents_old != spec_contents:
        import difflib

        diff = "\n".join(
            difflib.unified_diff(spec_contents_old.splitlines(), spec_contents.splitlines()),
        )

        with Path("spec.diff").open("w") as file:
            file.write(diff)

        log.warn("Difference between old and new rendering paths - written to spec.diff")

    return spec_file, spec_contents, patch_files[0], patch_files[1]


def handle_local(project: LocalProject, args: CliArgs, conf: TomlConf) -> tuple[Path, str, Path | None, Path | None]:
    package = project.metadata.packages[0]
    spec_file = (args.output_directory or Path()) / f"{project.rpm_name}.spec"
    patch_files = patch_file_names(project, args)
    packager = detect_packager()

    license_file_check(project, args.options)
    existence_check(project, args, spec_file)

    # basic validation for extra sources and patches
    validate_extra_sources(conf, project.vendor_tarball)
    validate_extra_patches(conf, patch_files)

    if build_meta := Version.parse(package.version).build:
        log.error(f"Crate version {package.version!r} contains build metadata: '+{build_meta}'")
        log.error(f"This is not supported by rust2rpm; remove the '+{build_meta}' suffix.")
        sys.exit(1)

    if conf.package.cargo_toml_patch_comments and patch_files[1] is None:
        log.error(
            "The rust2rpm.toml configuration file specifies comments for a Cargo.toml patch, "
            "but Cargo.toml was not patched.",
        )
        sys.exit(1)

    warn_if_package_uses_restrictive_dependencies(package)

    try:
        spec_contents_old = spec_render_project(
            metadata=project.metadata,
            upstream_version=project.version,
            target=args.target,
            legacy=args.options.legacy,
            rpm_name=project.rpm_name,
            patch_file_automatic=patch_files[0].name if patch_files[0] else None,
            patch_file_manual=patch_files[1].name if patch_files[1] else None,
            license_files=project.license_files,
            doc_files=project.doc_files,
            vendor_tarball=project.vendor_tarball,
            tomlconf=conf,
            rpmautospec=use_rpmautospec(args, spec_file),
            auto_changelog_entry=args.options.auto_changelog_entry,
            packager=packager,
        )

        generator = ProjectTemplate(
            project=project,
            conf=conf,
            target=args.target,
            legacy=args.options.legacy,
            date=None,
            packager=packager,
            use_rpmautospec=use_rpmautospec(args, spec_file),
            make_changelog_entry=args.options.auto_changelog_entry,
        )
        spec_contents = generator.render()

    except InvalidMetadataError as exc:
        # this can happen for crates that do not specify a license
        log.error(str(exc.args))
        sys.exit(1)

    if spec_contents_old != spec_contents:
        import difflib

        diff = "\n".join(
            difflib.unified_diff(spec_contents_old.splitlines(), spec_contents.splitlines()),
        )

        with Path("spec.diff").open("w") as file:
            file.write(diff)

        log.warn("Difference between old and new rendering paths - written to spec.diff")

    return spec_file, spec_contents, patch_files[0], patch_files[1]


def handle_workspace(project: LocalProject, args: CliArgs, conf: TomlConf) -> tuple[Path, str]:
    try:
        main_package = guess_main_package(project.metadata, hint=args.name or project.name)
    except ValueError:
        sys.exit(1)

    spec_file = (args.output_directory or Path()) / f"{project.rpm_name}.spec"
    packager = detect_packager()

    license_file_check(project, args.options)
    existence_check(project, args, spec_file)

    # basic validation for extra sources and patches
    validate_extra_sources(conf, project.vendor_tarball)

    try:
        spec_contents_old = spec_render_workspace(
            metadata=project.metadata,
            main_package=main_package,
            upstream_version=project.version,
            target=args.target,
            legacy=args.options.legacy,
            rpm_name=project.rpm_name,
            license_files=project.license_files,
            doc_files=project.doc_files,
            vendor_tarball=project.vendor_tarball,
            tomlconf=conf,
            rpmautospec=use_rpmautospec(args, spec_file),
            auto_changelog_entry=args.options.auto_changelog_entry,
            packager=packager,
        )

        generator = WorkspaceTemplate(
            project=project,
            conf=conf,
            target=args.target,
            legacy=args.options.legacy,
            date=None,
            packager=packager,
            use_rpmautospec=use_rpmautospec(args, spec_file),
            make_changelog_entry=args.options.auto_changelog_entry,
        )
        spec_contents = generator.render()

    except InvalidMetadataError as exc:
        # this can happen for crates that do not specify a license
        log.error(str(exc.args))
        sys.exit(1)

    if spec_contents_old != spec_contents:
        import difflib

        diff = "\n".join(
            difflib.unified_diff(spec_contents_old.splitlines(), spec_contents.splitlines()),
        )

        with Path("spec.diff").open("w") as file:
            file.write(diff)

        log.warn("Difference between old and new rendering paths - written to spec.diff")

    return spec_file, spec_contents


def main(argv: list[str] | None = None):
    args = CliArgs.parse(argv)

    # validate config and exit early if config is invalid
    conf = load_config(args.target, path=args.config_file, features=None, migrate=False)
    if args.options.validate_only:
        sys.exit(0)

    # force generation of a Cargo.toml patch if comments are configured
    args.options.patch = args.options.patch or len(conf.package.cargo_toml_patch_comments) > 0

    project = load_project(args, conf)

    # validate config with known feature names
    if isinstance(project, CrateProject):
        feature_names = project.package.get_feature_names()
        conf = load_config(args.target, path=args.config_file, features=feature_names, migrate=True)
    else:
        conf = load_config(args.target, path=args.config_file, features=None, migrate=True)

    # special handling for epel8 target
    if args.target == Target.EPEL8 and isinstance(project, CrateProject):
        spec_file, spec_contents, *patch_files = handle_epel8(project, args, conf)

    # package for a workspace project
    elif isinstance(project, LocalProject) and project.metadata.is_workspace():
        spec_file, spec_contents = handle_workspace(project, args, conf)
        patch_files = [None, None]

    # package for non-crate, non-workspace project
    elif isinstance(project, LocalProject):
        spec_file, spec_contents, *patch_files = handle_local(project, args, conf)

    # package for an actual Rust crate
    elif isinstance(project, CrateProject):
        spec_file, spec_contents, *patch_files = handle_crate(project, args, conf)

    else:
        log.error("Invalid project - this should not happen.")
        sys.exit(1)

    # ensure output directory exists
    if out_dir := args.output_directory:
        out_dir.mkdir(parents=True, exist_ok=True)

    # write spec file
    with spec_file.open("w") as fobj:
        fobj.write(spec_contents)
    log.success(f"Generated: {fobj.name}")

    # write patch files
    for fname, diff in zip(patch_files, [project.automatic_diff, project.manual_diff], strict=True):
        if fname and diff:
            with Path(fname).open("w") as fobj:
                fobj.write("\n".join(diff) + "\n")
            log.success(f"Generated: {fobj.name}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
