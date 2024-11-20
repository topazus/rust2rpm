import jinja2
from cargo2rpm.metadata import FeatureFlags, Package

from rust2rpm import log
from rust2rpm.conf import TomlConf
from rust2rpm.metadata import package_uses_rust_1_60_feature_syntax

MAX_SUMMARY_WIDTH = 80

RUST_PACKAGING_DEPS: dict[int, str] = {
    0: "rust-toolset",
    21: "rust-packaging >= 21",
    23: "rust-packaging >= 23",
    24: "cargo-rpm-macros >= 24",
    25: "cargo-rpm-macros >= 25",
    26: "cargo-rpm-macros >= 26",
}


RUST_PACKAGING_TARGET_MIN: dict[str, int] = {
    "fedora": 24,
    "mageia": 21,
    "opensuse": 21,
    "plain": 21,
}


def min_rust_packaging_dep(  # noqa: PLR0913
    package: Package,
    target: str,
    vendor_tarball: str | None,
    *,
    is_bin: bool,
    is_cdylib: bool,
    cargo_install_lib: bool,
    cargo_install_bin: bool,
) -> int:
    if (not cargo_install_lib) or (not cargo_install_bin):
        min_dep = 26
    elif vendor_tarball:
        min_dep = 25
    elif package_uses_rust_1_60_feature_syntax(package.features):
        min_dep = 24
    elif is_bin or is_cdylib:
        min_dep = 23
    else:
        min_dep = 21

    return max((min_dep, RUST_PACKAGING_TARGET_MIN[target]))


def normalize_spdx_expr(expr: str) -> str:
    if "/" in expr:
        log.info("Replacing deprecated '/' operator in SPDX license expression with 'OR'")
        parts = [part.strip() for part in expr.split("/")]
        return " OR ".join(parts)
    return expr


def cargo_args_from_flags(
    feature_flags: FeatureFlags,
    required_features: set[str],
    enabled_by_default: set[str],
) -> str:
    if feature_flags.all_features:
        cargo_args = " -a"

    elif required_features:
        # remove required features that are already part of the enabled feature set
        for f in enabled_by_default:
            if f in required_features:
                required_features.remove(f)

        # merge, de-duplicate, and re-sort lists of enabled features
        if features_enable := feature_flags.features:
            enabled_features = sorted(set.union(set(required_features), set(features_enable)))
        else:
            enabled_features = sorted(required_features)

        cargo_args_list = ["-n"] if feature_flags.no_default_features else []

        if len(enabled_features) > 0:
            cargo_args_list.append(f"-f {','.join(enabled_features)}")

        cargo_args = " " + " ".join(cargo_args_list) if cargo_args_list else ""

    elif feature_flags.features:
        # list of features is already sorted when parsing the configuration file
        cargo_args_list = ["-n"] if feature_flags.no_default_features else []

        cargo_args_list.append(f"-f {','.join(feature_flags.features)}")
        cargo_args = " " + " ".join(cargo_args_list)

    elif feature_flags.no_default_features:
        cargo_args = " -n"

    else:
        cargo_args = ""

    return cargo_args


def make_rpm_summary(tomlconf: TomlConf, package: Package) -> str:
    if rpm_summary := tomlconf.package.summary:
        if len(rpm_summary) > MAX_SUMMARY_WIDTH:
            log.warn(
                f"The package Summary specified in rust2rpm.toml is too long (>{MAX_SUMMARY_WIDTH} characters).",
            )
    elif rpm_summary := package.get_summary():
        if len(rpm_summary) > MAX_SUMMARY_WIDTH:
            log.warn(
                f"Heuristics for generating a short Summary failed. The generated Summary string "
                f"is too long (>{MAX_SUMMARY_WIDTH} characters) and needs to be shortened "
                f"manually. This setting can be persisted with a 'package.summary' setting in "
                f"'rust2rpm.toml'.",
            )
    else:
        rpm_summary = "# FIXME"

    return rpm_summary


def spec_file_template(filename: str) -> jinja2.Template:
    env = jinja2.Environment(
        loader=jinja2.ChoiceLoader([jinja2.FileSystemLoader(["/"]), jinja2.PackageLoader("rust2rpm", "templates")]),
        extensions=["jinja2.ext.do"],
        trim_blocks=True,
        lstrip_blocks=True,
        autoescape=False,
        undefined=jinja2.StrictUndefined,
        keep_trailing_newline=True,
    )

    return env.get_template(filename)
