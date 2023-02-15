"""
Functionality for rendering the spec file template.

FIXME: document which parameters the template actually uses
"""

import time
from typing import Optional

from cargo2rpm.metadata import Metadata, Version, FeatureFlags
from cargo2rpm import rpm
import jinja2

from rust2rpm import __version__, log
from rust2rpm.licensing import translate_license
from rust2rpm.metadata import guess_main_package, package_uses_rust_1_60_feature_syntax


def to_list(s):
    if not s:
        return []
    return list(filter(None, (l.strip() for l in s.splitlines())))


def spec_file_template(filename: str):
    env = jinja2.Environment(
        loader=jinja2.ChoiceLoader([jinja2.FileSystemLoader(["/"]), jinja2.PackageLoader("rust2rpm", "templates")]),
        extensions=["jinja2.ext.do"],
        trim_blocks=True,
        lstrip_blocks=True,
    )

    env.globals["to_list"] = to_list

    return env.get_template(filename)


def template_args_fedora(date: Optional[time.struct_time], packager: Optional[str], rpmautospec: bool) -> dict:
    kwargs = dict()

    kwargs["include_build_requires"] = False
    kwargs["include_provides"] = False
    kwargs["include_requires"] = False

    if rpmautospec:
        kwargs["rpm_release"] = "%autorelease"
    else:
        kwargs["rpm_release"] = "1%{?dist}"

    kwargs["rpm_changelog_date"] = time.strftime(*(["%a %b %d %Y"] + ([date] if date else [])))
    kwargs["rpm_changelog_packager"] = packager or "rust2rpm <nobody@fedoraproject.org>"

    return kwargs


def template_args_mageia(date: Optional[time.struct_time], packager: Optional[str]) -> dict:
    kwargs = dict()

    kwargs["include_build_requires"] = True
    kwargs["include_provides"] = False
    kwargs["include_requires"] = False

    kwargs["rpm_release"] = "%mkrel 1"
    kwargs["rpm_group"] = "Development/Rust"

    kwargs["rpm_changelog_date"] = time.strftime(*(["%a %b %d %Y"] + ([date] if date else [])))
    kwargs["rpm_changelog_packager"] = packager or "rust2rpm <nobody@mageia.org>"

    return kwargs


def template_args_opensuse(date: Optional[time.struct_time], packager: Optional[str]) -> dict:
    kwargs = dict()

    kwargs["include_build_requires"] = True
    kwargs["include_provides"] = False
    kwargs["include_requires"] = False

    kwargs["spec_copyright_year"] = time.strftime("%Y")
    kwargs["rpm_release"] = "0"
    kwargs["rpm_group"] = "Development/Libraries/Rust"

    kwargs["rpm_changelog_date"] = time.strftime(*(["%a %b %d %T %Z %Y"] + ([date] if date else [])))
    kwargs["rpm_changelog_packager"] = packager or "rust2rpm <opensuse-packaging@opensuse.org>"

    return kwargs


def template_args_plain(date: Optional[time.struct_time], packager: Optional[str]) -> dict:
    kwargs = dict()

    kwargs["include_build_requires"] = True
    kwargs["include_provides"] = True
    kwargs["include_requires"] = True

    kwargs["rpm_release"] = "1%{?dist}"

    kwargs["rpm_changelog_date"] = time.strftime(*(["%a %b %d %Y"] + ([date] if date else [])))
    kwargs["rpm_changelog_packager"] = packager or "rust2rpm <packager@example.com>"

    return kwargs


def spec_render_crate(
    *,
    target: str,
    auto_changelog_entry: bool,
    rpmautospec: bool,
    relative_license_paths: bool,
    rpm_name: str,
    metadata: Metadata,
    patch_file_automatic: Optional[str],
    patch_file_manual: Optional[str],
    packager: str,
    doc_files: list[str],
    license_files: list[str],
    distconf,
    feature_flags: FeatureFlags,
    date: Optional[time.struct_time] = None,
):
    template = spec_file_template("crate.spec")

    # enforce consistent ordering of binaries
    binaries = [*metadata.get_binaries()]
    binaries.sort()

    is_bin = metadata.is_bin()
    is_lib = metadata.is_lib()

    package = metadata.packages[0]
    description = package.get_description()
    summary = package.get_summary()

    # enforce consistent ordering of feature subpackages
    features = list(sorted(package.get_feature_names()))
    if "default" in features:
        features.remove("default")
    features.insert(0, None)
    features.insert(1, "default")

    generator_version = __version__.split(".")[0]

    buildrequires = rpm.buildrequires(package, feature_flags, False)
    test_requires = set.difference(
        rpm.buildrequires(package, feature_flags, True), rpm.buildrequires(package, feature_flags, False)
    )

    rpm_buildrequires = list(sorted(buildrequires))
    rpm_test_requires = list(sorted(test_requires))
    rpm_requires = {feature: list(sorted(rpm.requires(package, feature))) for feature in features}
    rpm_provides = {feature: rpm.provides(package, feature) for feature in features}

    conf_buildrequires = to_list(distconf.get("buildrequires"))
    conf_buildrequires.sort()

    conf_test_requires = to_list(distconf.get("testrequires"))
    conf_test_requires.sort()

    conf_bin_requires = to_list(distconf.get("bin.requires"))
    conf_bin_requires.sort()

    conf_lib_requires = dict()
    for feature in features:
        if feature is None:
            conf_key = "lib"
        else:
            conf_key = f"lib+{feature}"
        conf_lib_requires[conf_key] = to_list(distconf.get(conf_key))

    conf_unwanted_features = to_list(distconf.get("unwanted-features"))
    for feature in conf_unwanted_features:
        features.remove(feature)

    if package_uses_rust_1_60_feature_syntax(package.features):
        rust_packaging_dep = "cargo-rpm-macros >= 24"
    else:
        rust_packaging_dep = "rust-packaging >= 21"

    # TODO: allow passing through more feature flags than just "--all-features"
    if feature_flags.all_features:
        cargo_args = " -a"
    else:
        cargo_args = ""

    if license_str := metadata.packages[0].license:
        license_tag, license_comments = translate_license(target, license_str)
    else:
        log.warn("No license information in crate metadata.")
        license_tag = None
        license_comments = "FIXME: No license information in crate metadata."

    template_args_common = {
        # Parameters specific to rust2rpm
        "rust2rpm_version": generator_version,
        "rust2rpm_target": target,
        "rust_packaging_dep": rust_packaging_dep,
        # Parameters for RPM package metadata
        "rpm_name": rpm_name,
        "rpm_version": Version.parse(package.version).to_rpm(),
        "rpm_summary": summary,
        "rpm_description": description,
        "rpm_license": license_tag,
        "rpm_license_comments": license_comments,
        "rpm_patch_file_automatic": patch_file_automatic,
        "rpm_patch_file_manual": patch_file_manual,
        "rpm_buildrequires": rpm_buildrequires,
        "rpm_test_requires": rpm_test_requires,
        "rpm_requires": rpm_requires,
        "rpm_provides": rpm_provides,
        "rpm_license_files": license_files,
        "rpm_doc_files": doc_files,
        # Parameters that control generation of subpackages
        "rpm_binary_package": is_bin,
        "rpm_binary_names": binaries if is_bin else [],
        "rpm_library_package": is_lib,
        "crate_features": features,
        # Parameters for crate metadata
        "crate_name": package.name,
        "crate_version": package.version,
        "crate_license": package.license,
        # Parameters derived from rust2rpm.conf
        "conf_buildrequires": conf_buildrequires,
        "conf_test_requires": conf_test_requires,
        "conf_bin_requires": conf_bin_requires,
        "conf_lib_requires": conf_lib_requires,
        # Parameters derived from command-line flags
        "cargo_args": cargo_args,
        "use_relative_license_paths": relative_license_paths,
        "use_rpmautospec": rpmautospec,
        "make_changelog_entry": auto_changelog_entry,
    }

    match target:
        case "fedora":
            template_args_target = template_args_fedora(date, packager, rpmautospec)
        case "mageia":
            template_args_target = template_args_mageia(date, packager)
        case "opensuse":
            template_args_target = template_args_opensuse(date, packager)
        case "plain":
            template_args_target = template_args_plain(date, packager)
        case _:
            raise ValueError(f"Unknown target {target!r} (this should never happen)")

    spec_contents = template.render(
        metadata=metadata,
        **template_args_common,
        **template_args_target,
    )

    if not spec_contents.endswith("\n"):
        spec_contents += "\n"

    return spec_contents


def spec_render_workspace(
    *,
    version: str,
    target: str,
    auto_changelog_entry: bool,
    rpmautospec: bool,
    relative_license_paths: bool,
    dynamic_buildrequires: bool,
    rpm_name: str,
    project: str,
    metadata: Metadata,
    packager: str,
    doc_files: list[str],
    license_files: list[str],
    distconf,
    all_features: bool,
    date: Optional[time.struct_time] = None,
) -> str:
    template = spec_file_template("workspace.spec")

    # sort binaries by name for consistent ordering
    binaries = [*metadata.get_binaries()]
    binaries.sort()

    generator_version = __version__.split(".")[0]
    description = guess_main_package(metadata).get_description()
    summary = guess_main_package(metadata).get_summary()

    template_args_commmon = {
        "rust2rpm_version": generator_version,
        "target": target,
        "project": project,
        "include_devel": False,
        "auto_changelog_entry": auto_changelog_entry,
        "rpmautospec": rpmautospec,
        "relative_license_paths": relative_license_paths,
        "generate_buildrequires": dynamic_buildrequires,
        "doc_files": doc_files,
        "license_files": license_files,
        "distconf": distconf,
        "all_features": all_features,
        "features": [],
        # new below
        "rpm_name": rpm_name,
        "rpm_version": Version.parse(version).to_rpm(),
        "rpm_summary": summary,
        "rpm_description": description,
    }

    license_strs = {package.license for package in metadata.packages}

    if len(license_strs) == 1:
        license_tag, comments = translate_license(target, list(license_strs)[0])
        template_args_commmon["rpm_license"] = license_tag
        template_args_commmon["rpm_license_comments"] = comments

    else:
        is_composite = (
            lambda x: (" " in x and " WITH " not in x and "(" not in x and ")" not in x) or "(" in x or ")" in x
        )
        license_strs = [
            license_str if not is_composite(license_str) else f"({license_str})" for license_str in license_strs
        ]
        license_strs.sort()
        license_str = " AND ".join(license_strs)
        license_tag, comments = translate_license(target, license_str)
        template_args_commmon["rpm_license"] = license_tag
        template_args_commmon["rpm_license_comments"] = comments

    match target:
        case "fedora":
            template_args_target = template_args_fedora(date, packager, rpmautospec)
        case "mageia":
            template_args_target = template_args_mageia(date, packager)
        case "opensuse":
            template_args_target = template_args_opensuse(date, packager)
        case "plain":
            template_args_target = template_args_plain(date, packager)
        case _:
            raise ValueError(f"Unknown target {target!r} (this should never happen)")

    spec_contents = template.render(
        metadata=metadata,
        patch_file_manual=None,
        patch_file_automatic=None,
        **template_args_commmon,
        **template_args_target,
    )

    if not spec_contents.endswith("\n"):
        spec_contents += "\n"

    return spec_contents
