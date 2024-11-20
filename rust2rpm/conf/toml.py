import json
import sys
import textwrap
import tomllib
from collections import defaultdict
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

import jsonschema
from cargo2rpm.metadata import FeatureFlags

from rust2rpm import log

from .common import ConfError

TOML_SCHEMA = json.loads(
    resources.files("rust2rpm").joinpath("rust2rpm.schema.json").read_text(),
)


def conf_comments_to_spec_comments(comments: list[str] | None) -> list[str]:
    if not comments:
        return []

    lines = []
    for comment in comments:
        # single-line comments: wrap to 80 columns
        if "\n" not in comment.strip():
            lines.extend(
                textwrap.wrap(
                    comment,
                    width=80,
                    initial_indent="# * ",
                    subsequent_indent="#   ",
                    break_long_words=False,
                    break_on_hyphens=False,
                ),
            )

        # multi-line comments: assume pre-formatted
        else:
            first, *rest = (line.strip() for line in comment.splitlines())
            lines.append(f"# * {first}")
            lines.extend([f"#   {line}" for line in rest])

    return lines


@dataclass(frozen=True)
class Source:
    file: str
    number: int
    comments: list[str] = field(default_factory=list)

    @staticmethod
    def from_data(data: dict) -> "Source":
        return Source(**data)

    @property
    def comment_lines(self) -> list[str]:
        return conf_comments_to_spec_comments(self.comments)

    @property
    def whitespace(self) -> str:
        return " " * (16 - (len("Source") + len(str(self.number)) + 1))


@dataclass(frozen=True)
class Patch:
    file: str
    number: int
    comments: list[str] = field(default_factory=list)

    @staticmethod
    def from_data(data: dict) -> "Patch":
        return Patch(**data)

    @property
    def comment_lines(self) -> list[str]:
        return conf_comments_to_spec_comments(self.comments)

    @property
    def whitespace(self) -> str:
        return " " * (16 - (len("Patch") + len(str(self.number)) + 1))


@dataclass(frozen=True)
class FileInEx:
    include: list[str] | None = None
    exclude: list[str] | None = None


@dataclass(frozen=True)
class Package:
    summary: str | None = None
    description: str | None = None
    url: str | None = None
    source_url: str | None = None
    supported_arches: list[str] | None = None
    suppress_cdylib_install_fixme: bool | None = None
    bin_package_name: str | None = None
    cargo_install_bin: bool | None = None
    cargo_install_lib: bool | None = None
    debuginfo_level: int | None = None

    cargo_toml_patch_comments: list[str] = field(default_factory=list)
    license_files: list[str] | FileInEx = field(default_factory=FileInEx)
    doc_files: list[str] | FileInEx = field(default_factory=FileInEx)
    extra_sources: list[Source] = field(default_factory=list)
    extra_patches: list[Patch] = field(default_factory=list)
    extra_files: list[str] = field(default_factory=list)
    exclude_crate_files: list[str] = field(default_factory=list)
    bin_renames: dict[str, str] = field(default_factory=dict)

    @staticmethod
    def from_data(data: dict) -> "Package":
        args = {key.replace("-", "_"): value for key, value in data.items()}

        if extra_sources := data.get("extra-sources"):
            args["extra_sources"] = [Source.from_data(source) for source in extra_sources]

        if extra_patches := data.get("extra-patches"):
            args["extra_patches"] = [Patch.from_data(patch) for patch in extra_patches]

        if lf_obj := data.get("license-files"):
            args["license_files"] = FileInEx(**lf_obj) if isinstance(lf_obj, dict) else lf_obj

        if df_obj := data.get("doc-files"):
            args["doc_files"] = FileInEx(**df_obj) if isinstance(df_obj, dict) else df_obj

        return Package(**args)

    @property
    def cargo_toml_patch_comment_lines(self) -> list[str]:
        return conf_comments_to_spec_comments(self.cargo_toml_patch_comments)


@dataclass(frozen=True)
class PrePostScripts:
    pre: list[str] = field(default_factory=list)
    post: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Scripts:
    prep: PrePostScripts = field(default_factory=PrePostScripts)
    build: PrePostScripts = field(default_factory=PrePostScripts)
    install: PrePostScripts = field(default_factory=PrePostScripts)
    check: PrePostScripts = field(default_factory=PrePostScripts)

    @staticmethod
    def from_data(data: dict) -> "Scripts":
        prep = PrePostScripts(**value) if (value := data.get("prep")) else PrePostScripts()
        build = PrePostScripts(**value) if (value := data.get("build")) else PrePostScripts()
        install = PrePostScripts(**value) if (value := data.get("install")) else PrePostScripts()
        check = PrePostScripts(**value) if (value := data.get("check")) else PrePostScripts()

        return Scripts(prep, build, install, check)


@dataclass(frozen=True)
class Tests:
    run: list[str] | None = None
    skip: list[str] | None = field(default_factory=list)
    skip_exact: bool | None = None
    comments: list[str] | None = None

    @staticmethod
    def from_data(data: dict) -> "Tests":
        # validate the "tests.run" setting:
        # both "all" and "none" cannot be combimed with other values
        if tests_run := data.get("run"):
            if "all" in tests_run and len(tests_run) != 1:
                msg = f"Invalid set of tests to run: {tests_run!r}"
                raise ConfError(msg)
            if "none" in tests_run and len(tests_run) != 1:
                msg = f"Invalid set of tests to run: {tests_run!r}"
                raise ConfError(msg)

        args = {key.replace("-", "_"): value for key, value in data.items()}
        return Tests(**args)

    @property
    def comment_lines(self) -> list[str]:
        return conf_comments_to_spec_comments(self.comments)


@dataclass(frozen=True)
class Features:
    enable_all: bool = False
    enable: list[str] = field(default_factory=list)
    disable_default: bool = False
    hide: list[str] = field(default_factory=list)

    @staticmethod
    def from_data(data: dict, validate_features: set[str] | None = None) -> "Features":
        # validate the "features.enable-all" and "features.disable-default" settings:
        # both cannot be enabled at the same time
        if data.get("enable-all") is True and data.get("disable-default") is True:
            msg = "Conflicting settings for features: 'enable-all' and 'disable-default'"
            raise ConfError(msg)

        if validate_features is not None:
            # validate the "features.enable" setting:
            # list elements must be valid feature names
            if enable_list := data.get("enable"):
                for enabled in enable_list:
                    if enabled not in validate_features:
                        msg = f"Unrecognized enabled feature: {enabled}"
                        raise ConfError(msg)

            # validate the "features.hide" setting:
            # list elements must be valid feature names
            if hide_list := data.get("hide"):
                for hidden in hide_list:
                    if hidden not in validate_features:
                        msg = f"Unrecognized hidden feature: {hidden}"
                        raise ConfError(msg)

        # warn when conflicting settings are used
        if (data.get("enable-all") is True) and (data.get("hide") is not None and len(data["hide"]) > 0):
            log.warn(
                "Conflicting settings for features: "
                "All features are enabled for the build but some feature subpackages are hidden. "
                "This is likely an error.",
            )

        args = {key.replace("-", "_"): value for key, value in data.items()}
        return Features(**args)


@dataclass(frozen=True)
class Requires:
    build: list[str] = field(default_factory=list)
    test: list[str] = field(default_factory=list)
    lib: list[str] = field(default_factory=list)
    bin: list[str] = field(default_factory=list)
    features: defaultdict[str, list[str]] = field(default_factory=lambda: defaultdict(list))

    @staticmethod
    def from_data(data: dict, validate_features: set[str] | None = None) -> "Requires":
        args = {key.replace("-", "_"): value for key, value in data.items()}

        # validate the "requires.features" setting
        # dictionary keys must be valid feature names
        if validate_features is not None and (feature_requires := data.get("features")):
            for feature in feature_requires:
                if feature not in validate_features:
                    msg = f"Unrecognized Requires for feature: {feature}"
                    raise ConfError(msg)

        return Requires(**args)


@dataclass(frozen=True)
class TomlConf:
    package: Package = field(default_factory=Package)
    scripts: Scripts = field(default_factory=Scripts)
    tests: Tests = field(default_factory=Tests)
    features: Features = field(default_factory=Features)
    requires: Requires = field(default_factory=Requires)

    @staticmethod
    def from_data(data: dict, validate_features: set[str] | None) -> "TomlConf":
        jsonschema.validate(data, TOML_SCHEMA)

        # the "default" feature is always implicitly defined
        if validate_features is not None and "default" not in validate_features:
            validate_features.add("default")

        package = Package.from_data(data.get("package") or {})
        scripts = Scripts.from_data(data.get("scripts") or {})
        tests = Tests.from_data(data.get("tests") or {})

        features = Features.from_data(data.get("features") or {}, validate_features)
        requires = Requires.from_data(data.get("requires") or {}, validate_features)

        return TomlConf(package, scripts, tests, features, requires)

    @staticmethod
    def from_str(value: str, validate_features: set[str] | None) -> "TomlConf":
        toml = tomllib.loads(value)
        return TomlConf.from_data(toml, validate_features)

    @staticmethod
    def load(path: Path, features: set[str] | None) -> "TomlConf":
        with path.open() as file:
            contents = file.read()

        return TomlConf.from_str(contents, features)

    def to_bcond_check(self) -> int:
        if tests_run := self.tests.run:
            return 0 if "none" in tests_run else 1
        return 1

    def to_feature_flags(self) -> FeatureFlags:
        return FeatureFlags(
            all_features=self.features.enable_all is True,
            no_default_features=self.features.disable_default is True,
            features=sorted(set(self.features.enable) if self.features.enable else set()),
        )

    def to_cargo_test_args(self) -> list[str]:
        if skip := self.tests.skip:
            skip_flags = []
            for name in skip:
                skip_flags.extend(["--skip", name])
        else:
            skip_flags = []

        skip_exact_flag = ["--exact"] if self.tests.skip_exact is True else []

        if (run := self.tests.run) and not ("all" in run or "none" in run):
            multi = []
            for kind in run:
                if skip_flags:
                    multi.append(" " + " ".join(["--", f"--{kind}", "--", *skip_exact_flag, *skip_flags]))
                else:
                    multi.append(" " + " ".join(["--", f"--{kind}"]))
            return multi

        if skip_flags:
            return [" " + " ".join(["--", "--", *skip_exact_flag, *skip_flags])]

        return []

    def to_bin_rename_commands(self) -> list[str]:
        return [
            f"mv %{{buildroot}}/%{{_bindir}}/{old} %{{buildroot}}/%{{_bindir}}/{new}"
            for old, new in self.package.bin_renames.items()
        ]


def load_config_toml(path: Path, features: set[str] | None = None) -> TomlConf | None:
    try:
        tomlconf = TomlConf.load(path, features)

    except FileNotFoundError:
        return None

    except tomllib.TOMLDecodeError as exc:
        log.error("Cannot read rust2rpm.toml file (TOML syntax error):")
        log.error(str(exc))
        sys.exit(1)

    except jsonschema.ValidationError as exc:
        if not exc.path:
            log.error("Invalid rust2rpm.toml file (unknown setting or table):")
            log.error(exc.message)
        else:
            err_path = ""
            for elem in exc.path:
                if isinstance(elem, int):
                    err_path += f"[{elem}]"
                else:
                    err_path += f".{elem}"
            log.error(f"Invalid rust2rpm.toml file (invalid setting at {err_path!r}):")
            log.error(exc.message)
        sys.exit(1)

    except ConfError as exc:
        log.error("Invalid rust2rpm.toml file:")
        log.error(str(exc))
        sys.exit(1)

    else:
        return tomlconf
