import configparser
import os
import sys
import textwrap
import tomllib
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

import jsonschema
from cargo2rpm.metadata import FeatureFlags

from rust2rpm import log

TOML_SCHEMA = {
    "type": "object",
    "properties": {
        # package properties
        "package": {
            "type": "object",
            "properties": {
                # override package Summary
                "summary": {
                    "type": "string",
                },
                # override package description
                "description": {
                    "type": "string",
                },
                # override package project URL
                "url": {
                    "type": "string",
                },
                # override package source URL
                "source-url": {
                    "type": "string",
                },
                # supported target architectures
                "supported-arches": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "uniqueItems": True,
                    },
                },
                # override binary subpackage name
                "bin-package-name": {
                    "type": "string",
                },
                # override installation of binary targets
                "cargo-install-bin": {
                    "type": "boolean",
                },
                # override installation of library sources
                "cargo-install-lib": {
                    "type": "boolean",
                },
                # override default debuginfo level (2)
                "debuginfo-level": {
                    "type": "integer",
                    "enum": [0, 1, 2],
                },
                # comments for manual Cargo.toml patches (rust2rpm -p)
                "cargo-toml-patch-comments": {
                    "type": "array",
                    "items": {
                        "type": "string",
                    },
                },
                # override heuristics for %license files
                "license-files": {
                    "anyOf": [
                        {
                            "type": "array",
                            "items": {
                                "type": "string",
                                "uniqueItems": True,
                            },
                        },
                        {
                            "type": "object",
                            "properties": {
                                "include": {
                                    "type": "array",
                                    "items": {
                                        "type": "string",
                                        "uniqueItems": True,
                                    },
                                },
                                "exclude": {
                                    "type": "array",
                                    "items": {
                                        "type": "string",
                                        "uniqueItems": True,
                                    },
                                },
                            },
                            "additionalProperties": False,
                        },
                    ],
                },
                # override heuristics for %doc files
                "doc-files": {
                    "anyOf": [
                        {
                            "type": "array",
                            "items": {
                                "type": "string",
                                "uniqueItems": True,
                            },
                        },
                        {
                            "type": "object",
                            "properties": {
                                "include": {
                                    "type": "array",
                                    "items": {
                                        "type": "string",
                                        "uniqueItems": True,
                                    },
                                },
                                "exclude": {
                                    "type": "array",
                                    "items": {
                                        "type": "string",
                                        "uniqueItems": True,
                                    },
                                },
                            },
                            "additionalProperties": False,
                        },
                    ],
                },
                # additional source files
                "extra-sources": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "file": {
                                "type": "string",
                            },
                            "number": {
                                "type": "integer",
                            },
                            "comments": {
                                "type": "array",
                                "items": {
                                    "type": "string",
                                },
                            },
                        },
                        "additionalProperties": False,
                        "required": ["file", "number"],
                    },
                },
                # additional patch files
                "extra-patches": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "file": {
                                "type": "string",
                            },
                            "number": {
                                "type": "integer",
                            },
                            "comments": {
                                "type": "array",
                                "items": {
                                    "type": "string",
                                },
                            },
                        },
                        "additionalProperties": False,
                        "required": ["file", "number"],
                    },
                },
                # additional packaged files
                "extra-files": {
                    "type": "array",
                    "items": {
                        "type": "string",
                    },
                },
                # rename binaries to avoid conflicts
                "bin-renames": {
                    "type": "object",
                    "patternProperties": {
                        "^.*$": {
                            "type": "string",
                        },
                    },
                    "additionalProperties": False,
                },
            },
            "additionalProperties": False,
        },
        # additional commands for scriptlets
        "scripts": {
            "type": "object",
            "properties": {
                "prep": {
                    "type": "object",
                    "properties": {
                        "pre": {
                            "type": "array",
                            "items": {
                                "type": "string",
                            },
                        },
                        "post": {
                            "type": "array",
                            "items": {
                                "type": "string",
                            },
                        },
                    },
                    "additionalProperties": False,
                },
                "build": {
                    "type": "object",
                    "properties": {
                        "pre": {
                            "type": "array",
                            "items": {
                                "type": "string",
                            },
                        },
                        "post": {
                            "type": "array",
                            "items": {
                                "type": "string",
                            },
                        },
                    },
                    "additionalProperties": False,
                },
                "install": {
                    "type": "object",
                    "properties": {
                        "pre": {
                            "type": "array",
                            "items": {
                                "type": "string",
                            },
                        },
                        "post": {
                            "type": "array",
                            "items": {
                                "type": "string",
                            },
                        },
                    },
                    "additionalProperties": False,
                },
                "check": {
                    "type": "object",
                    "properties": {
                        "pre": {
                            "type": "array",
                            "items": {
                                "type": "string",
                            },
                        },
                        "post": {
                            "type": "array",
                            "items": {
                                "type": "string",
                            },
                        },
                    },
                    "additionalProperties": False,
                },
            },
            "additionalProperties": False,
        },
        # configure which tests are run
        "tests": {
            "type": "object",
            "properties": {
                "run": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "enum": ["none", "all", "lib", "bin", "doc", "bins", "tests"],
                        "uniqueItems": True,
                    },
                },
                "skip": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "uniqueItems": True,
                    },
                },
                "skip-exact": {
                    "type": "boolean",
                },
                "comments": {
                    "type": "array",
                    "items": {
                        "type": "string",
                    },
                },
            },
            "additionalProperties": False,
            "required": ["comments"],
        },
        # feature flags passed to cargo
        "features": {
            "type": "object",
            "properties": {
                # pass "--all-features"
                "enable-all": {
                    "type": "boolean",
                },
                # pass "--features foo,bar"
                "enable": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "uniqueItems": True,
                    },
                },
                # pass "--no-default-features"
                "disable-default": {
                    "type": "boolean",
                },
                # hide feature subpackages
                "hide": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "uniqueItems": True,
                    },
                },
            },
            "additionalProperties": False,
        },
        # additional RPM Build/Requires
        "requires": {
            "type": "object",
            "properties": {
                # additional BuildRequires
                "build": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "uniqueItems": True,
                    },
                },
                # additional BuildRequires gated by the "check" bconf
                "test": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "uniqueItems": True,
                    },
                },
                # additional Requires for the -devel subpackage
                "lib": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "uniqueItems": True,
                    },
                },
                # additional Requires for the binary subpackage
                "bin": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "uniqueItems": True,
                    },
                },
                # additional Requires for feature subpackages
                "features": {
                    "type": "object",
                    "patternProperties": {
                        "^.*$": {
                            "type": "array",
                            "items": {
                                "type": "string",
                                "uniqueItems": True,
                            },
                        },
                    },
                    "additionalProperties": False,
                },
            },
            "additionalProperties": False,
        },
    },
    "additionalProperties": False,
}


def to_list(s: str, *, sort: bool = True) -> list[str]:
    f = sorted if sort else list
    return f(filter(None, (elem.strip() for elem in s.splitlines())))


class ConfError(ValueError):
    pass


@dataclass
class IniConf:
    summary: str | None = None
    supported_arches: list[str] | None = None
    all_features: bool | None = None
    unwanted_features: list[str] | None = None
    enabled_features: list[str] | None = None
    buildrequires: list[str] | None = None
    testrequires: list[str] | None = None
    bin_requires: list[str] | None = None
    lib_requires: dict[str | None, list[str]] | None = None
    conf_file: bool = False

    @staticmethod
    def load(filenames: list[str], target: str, features: set[str] | None) -> "IniConf":
        conf = configparser.ConfigParser(interpolation=configparser.ExtendedInterpolation())
        confs = conf.read(filenames)

        if len(confs) > 1:  # pragma nocover
            raise FileExistsError

        # clean up configuration files with deprecated names
        if ".rust2rpm.conf" in confs:  # pragma nocover
            os.rename(".rust2rpm.conf", "rust2rpm.conf")
            log.info("Renamed deprecated, hidden .rust2rpm.conf file to rust2rpm.conf.")

        if "_rust2rpm.conf" in confs:  # pragma nocover
            os.rename("_rust2rpm.conf", "rust2rpm.conf")
            log.info("Renamed deprecated _rust2rpm.conf file to rust2rpm.conf.")

        # merge target-specific configuration with default configuration
        if target not in conf:
            conf.add_section(target)
        merged = conf[target]

        # validate configuration file
        valid_targets = ["fedora", "epel8", "mageia", "opensuse", "plain"]
        valid_keys = [
            "summary",
            "supported-arches",
            "all-features",
            "unwanted-features",
            "enabled-features",
            "buildrequires",
            "testrequires",
            "lib.requires",
            "bin.requires",
        ]

        if features is not None:
            # the "default" feature is always implicitly defined
            if "default" not in features:
                features.add("default")

            valid_keys.extend(f"lib+{feature}.requires" for feature in features)

        # check section names
        for section in conf:
            if section != "DEFAULT" and section not in valid_targets:
                msg = f"Invalid section: {section!r}"
                raise ConfError(msg)

        # check setting keys
        for key in merged:
            if key not in valid_keys:
                msg = f"Invalid key: {key!r}"
                raise ConfError(msg)

        # parse configuration and validate settings
        settings = {}

        if summary := merged.get("summary"):
            settings["summary"] = summary

        if supported_arches := merged.get("supported-arches"):
            settings["supported_arches"] = to_list(supported_arches, sort=False)

        if merged.get("all-features"):
            all_features = merged.getboolean("all-features")
            settings["all_features"] = all_features

        if unwanted_features := merged.get("unwanted-features"):
            settings["unwanted_features"] = to_list(unwanted_features)

            if features is not None:
                for unwanted_feature in settings["unwanted_features"]:
                    if unwanted_feature not in features:
                        msg = f'Unrecognized "unwanted" feature: {unwanted_feature!r}'
                        raise ConfError(msg)

        if enabled_features := merged.get("enabled-features"):
            settings["enabled_features"] = to_list(enabled_features)

            if features is not None:
                for enabled_feature in settings["enabled_features"]:
                    if enabled_feature not in features:
                        msg = f'Unrecognized "enabled" feature: {enabled_feature!r}'
                        raise ConfError(msg)

        if buildrequires := merged.get("buildrequires"):
            settings["buildrequires"] = to_list(buildrequires)
        if testrequires := merged.get("testrequires"):
            settings["testrequires"] = to_list(testrequires)
        if bin_requires := merged.get("bin.requires"):
            settings["bin_requires"] = to_list(bin_requires)

        if lib_requires := merged.get("lib.requires"):
            if "lib_requires" not in settings:
                settings["lib_requires"] = {}
            settings["lib_requires"][None] = to_list(lib_requires)  # type: ignore[index]

        if features is not None:
            for feature in features:
                if lib_feature_requires := merged.get(f"lib+{feature}.requires"):
                    if "lib_requires" not in settings:
                        settings["lib_requires"] = {}
                    settings["lib_requires"][feature] = to_list(lib_feature_requires)  # type: ignore[index]

        settings["conf_file"] = len(confs) == 1

        return IniConf(**settings)  # type: ignore[arg-type]

    def upgrade(self, features: set[str] | None) -> str:
        # check if the written config would be valid
        old = TomlConf.from_conf(self)

        lines = []

        if self.summary or self.supported_arches:
            lines.append("[package]")
            if summary := self.summary:
                lines.append(f'summary = "{summary}"')
            if supported_arches := self.supported_arches:
                lines.append("supported-arches = [")
                lines.extend([f'    "{arch}",' for arch in supported_arches])
                lines.append("]")
            lines.append("")

        if self.all_features or self.unwanted_features or self.enabled_features:
            lines.append("[features]")
            if self.all_features is True:
                lines.append("enable-all = true")
            if enabled_features := self.enabled_features:
                lines.append("enable = [")
                lines.extend([f'    "{feature}",' for feature in enabled_features])
                lines.append("]")
            if unwanted_features := self.unwanted_features:
                lines.append("hide = [")
                lines.extend([f'    "{feature}",' for feature in unwanted_features])
                lines.append("]")
            lines.append("")

        if self.buildrequires or self.testrequires or self.bin_requires or self.lib_requires:
            lines.append("[requires]")
            if buildrequires := self.buildrequires:
                lines.append("build = [")
                lines.extend([f'    "{dep}",' for dep in buildrequires])
                lines.append("]")
            if testrequires := self.testrequires:
                lines.append("test = [")
                lines.extend([f'    "{dep}",' for dep in testrequires])
                lines.append("]")
            if bin_requires := self.bin_requires:
                lines.append("bin = [")
                lines.extend([f'    "{dep}",' for dep in bin_requires])
                lines.append("]")
            if lib_requires := self.lib_requires:
                if no_feature_deps := lib_requires.pop(None, []):
                    lines.append("lib = [")
                    lines.extend([f'    "{dep}",' for dep in no_feature_deps])
                    lines.append("]")
                for feature, feature_deps in lib_requires.items():
                    lines.append(f"features.{feature} = [")
                    lines.extend([f'    "{dep}",' for dep in feature_deps])
                    lines.append("]")
            lines.append("")

        toml = "\n".join(lines)

        new = TomlConf.from_str(toml, features)

        # check if contents are equivalent
        if old != new:  # pragma nocover: no known failure cases
            msg = "Failed to convert rust2rpm.conf to rust2rpm.toml automatically."
            raise ConfError(msg)

        return toml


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
    def cargo_toml_patch_comment_lines(self) -> list[str] | None:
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
    def comment_lines(self) -> list[str] | None:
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
        if validate_features and "default" not in validate_features:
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
    def load(path: str, features: set[str] | None) -> "TomlConf":
        with open(path) as file:
            contents = file.read()

        return TomlConf.from_str(contents, features)

    @staticmethod
    def from_conf(conf: IniConf) -> "TomlConf":
        settings: dict[str, Any] = {}

        package: dict[str, Any] = {}
        if conf.summary:
            package["summary"] = conf.summary
        if conf.supported_arches:
            package["supported-arches"] = conf.supported_arches
        if package:
            settings["package"] = package

        features: dict[str, Any] = {}
        if conf.all_features is not None:
            features["enable-all"] = conf.all_features
        if conf.enabled_features:
            features["enable"] = conf.enabled_features
        if conf.unwanted_features:
            features["hide"] = conf.unwanted_features
        if features:
            settings["features"] = features

        requires: dict[str, Any] = {}
        if conf.buildrequires:
            requires["build"] = conf.buildrequires
        if conf.testrequires:
            requires["test"] = conf.testrequires
        if conf.bin_requires:
            requires["bin"] = conf.bin_requires
        if conf.lib_requires:
            for key, value in conf.lib_requires.items():
                if key is None:
                    requires["lib"] = value
                else:
                    if "features" not in requires:
                        requires["features"] = {}
                    requires["features"][key] = value
        if requires:
            settings["requires"] = requires

        # feature names were already validated
        return TomlConf.from_data(settings, None)

    def to_bcond_check(self) -> bool:
        if tests_run := self.tests.run:
            return "none" not in tests_run
        return True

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


def load_config(target: str, features: set[str] | None = None, path: str | None = None) -> TomlConf:
    # if specifed, load from path, else fall back to "rust2rpm.toml"
    try:
        tomlconf = TomlConf.load(path or "rust2rpm.toml", features)

    except FileNotFoundError:
        if path is not None:
            log.error(f"File not found: {path}")
            sys.exit(1)

        tomlconf = None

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

    if tomlconf:
        return tomlconf

    # fall back to rust2rpm.conf and translate
    try:
        # known file names (only in the current working directory)
        filenames = [".rust2rpm.conf", "_rust2rpm.conf", "rust2rpm.conf"]
        distconf = IniConf.load(filenames, target, features)

    except FileExistsError:
        log.error(
            "More than one *rust2rpm.conf file is present in this directory. "
            "Ensure that there is only one, and that it has the correct contents.",
        )
        sys.exit(1)

    except ConfError as exc:
        log.error("Invalid rust2rpm configuration file:")
        log.error(str(exc))
        sys.exit(1)

    if distconf.conf_file:
        log.warn(
            "The rust2rpm.conf file format is deprecated and support for it will "
            "be removed in a future release of rust2rpm. Please migrate settings "
            "to the new TOML based format (rust2rpm.toml).",
        )
        return TomlConf.from_conf(distconf)

    return TomlConf()
