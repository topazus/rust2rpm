import os
import textwrap
from importlib import resources

import pytest

from rust2rpm.conf import ConfError, IniConf, TomlConf, conf_comments_to_spec_comments, load_config, to_list


@pytest.mark.parametrize(
    ("string", "expected"),
    [
        ("1\n2", ["1", "2"]),
        ("1\n\n   2", ["1", "2"]),
        ("   2   ", ["2"]),
        ("\n\n", []),
    ],
    ids=repr,
)
def test_to_list(string: str, expected: list[str]):
    assert to_list(string) == expected


@pytest.mark.parametrize(
    ("filename", "features", "expected"),
    [
        (
            "askalono-cli-0.4.6.rust2rpm.conf",
            {"diagnostics"},
            IniConf(enabled_features=["diagnostics"], conf_file=True),
        ),
        (
            "chrono-0.4.23.rust2rpm.conf",
            {"__doctest"},
            IniConf(all_features=True, unwanted_features=["__doctest"], conf_file=True),
        ),
        (
            "glib-sys-0.17.2.rust2rpm.conf",
            {"v2_58", "v2_60", "v2_62", "v2_64", "v2_66", "v2_68", "v2_70", "v2_72", "v2_74", "v2_76"},
            IniConf(
                unwanted_features=["v2_76"],
                buildrequires=["pkgconfig(glib-2.0) >= 2.56"],
                lib_requires={
                    None: ["pkgconfig(glib-2.0) >= 2.56"],
                    "v2_58": ["pkgconfig(glib-2.0) >= 2.58"],
                    "v2_60": ["pkgconfig(glib-2.0) >= 2.60"],
                    "v2_62": ["pkgconfig(glib-2.0) >= 2.62"],
                    "v2_64": ["pkgconfig(glib-2.0) >= 2.64"],
                    "v2_66": ["pkgconfig(glib-2.0) >= 2.66"],
                    "v2_68": ["pkgconfig(glib-2.0) >= 2.68"],
                    "v2_70": ["pkgconfig(glib-2.0) >= 2.70"],
                    "v2_72": ["pkgconfig(glib-2.0) >= 2.72"],
                    "v2_74": ["pkgconfig(glib-2.0) >= 2.74"],
                },
                conf_file=True,
            ),
        ),
        (
            "libsqlite3-sys-0.25.2.rust2rpm.conf",
            {"sqlcipher"},
            IniConf(
                buildrequires=["pkgconfig(sqlcipher)", "pkgconfig(sqlite3) >= 3.7.16"],
                lib_requires={None: ["pkgconfig(sqlite3) >= 3.7.16"], "sqlcipher": ["pkgconfig(sqlcipher)"]},
                conf_file=True,
            ),
        ),
    ],
)
def test_ini_conf_load(
    filename: str,
    features: set[str],
    expected: IniConf,
):
    path = str(resources.files("rust2rpm.tests.samples").joinpath(filename))
    conf = IniConf.load([path], "fedora", features)
    assert conf == expected


@pytest.mark.parametrize(
    ("filename", "features", "expected"),
    [
        (
            "askalono-cli-0.4.6.rust2rpm.toml",
            {"diagnostics"},
            TomlConf(
                {
                    "features": {
                        "enable": [
                            "diagnostics",
                        ],
                    },
                },
            ),
        ),
        (
            "chrono-0.4.23.rust2rpm.toml",
            {"__doctest"},
            TomlConf(
                {
                    "features": {
                        "enable-all": True,
                        "hide": [
                            "__doctest",
                        ],
                    },
                },
            ),
        ),
        (
            "dotenvy-0.15.7.rust2rpm.toml",
            set(),
            TomlConf(
                {
                    "tests": {
                        "run": [
                            "lib",
                            "tests",
                        ],
                        "comments": [
                            "files required by doctests are not included in published crates",
                        ],
                    },
                },
            ),
        ),
        (
            "glib-sys-0.17.2.rust2rpm.toml",
            {"v2_58", "v2_60", "v2_62", "v2_64", "v2_66", "v2_68", "v2_70", "v2_72", "v2_74", "v2_76"},
            TomlConf(
                {
                    "tests": {
                        "run": ["none"],
                        "comments": [
                            "tests are known to be broken upstream: https://github.com/gtk-rs/gtk-rs-core/issues/64",
                        ],
                    },
                    "features": {
                        "hide": ["v2_76"],
                    },
                    "requires": {
                        "build": [
                            "pkgconfig(glib-2.0) >= 2.56",
                        ],
                        "lib": [
                            "pkgconfig(glib-2.0) >= 2.56",
                        ],
                        "features": {
                            "v2_58": ["pkgconfig(glib-2.0) >= 2.58"],
                            "v2_60": ["pkgconfig(glib-2.0) >= 2.60"],
                            "v2_62": ["pkgconfig(glib-2.0) >= 2.62"],
                            "v2_64": ["pkgconfig(glib-2.0) >= 2.64"],
                            "v2_66": ["pkgconfig(glib-2.0) >= 2.66"],
                            "v2_68": ["pkgconfig(glib-2.0) >= 2.68"],
                            "v2_70": ["pkgconfig(glib-2.0) >= 2.70"],
                            "v2_72": ["pkgconfig(glib-2.0) >= 2.72"],
                            "v2_74": ["pkgconfig(glib-2.0) >= 2.74"],
                        },
                    },
                },
            ),
        ),
        (
            "libsqlite3-sys-0.25.2.rust2rpm.toml",
            {"sqlcipher"},
            TomlConf(
                {
                    "requires": {
                        "build": [
                            "pkgconfig(sqlcipher)",
                            "pkgconfig(sqlite3) >= 3.7.16",
                        ],
                        "lib": [
                            "pkgconfig(sqlite3) >= 3.7.16",
                        ],
                        "features": {
                            "sqlcipher": [
                                "pkgconfig(sqlcipher)",
                            ],
                        },
                    },
                },
            ),
        ),
        (
            "nix-0.24.1.rust2rpm.toml",
            set(),
            TomlConf(
                {
                    "tests": {
                        "run": ["none"],
                        "comments": ["tests are not reliable in containerized environments"],
                    },
                },
            ),
        ),
        (
            "reqwest-0.11.20.rust2rpm.toml",
            set(),
            TomlConf(
                {
                    "tests": {
                        "skip": [
                            "test_allowed_methods",
                            "test_badssl_modern",
                            "test_badssl_self_signed",
                        ],
                        "skip-exact": True,
                        "comments": [
                            "skip tests which require internet access",
                        ],
                    },
                },
            ),
        ),
    ],
)
def test_toml_conf_load(
    filename: str,
    features: set[str],
    expected: TomlConf,
):
    path = str(resources.files("rust2rpm.tests.samples").joinpath(filename))
    conf = TomlConf.load(path, features)
    assert conf == expected


@pytest.mark.parametrize(
    ("filename", "features", "expected"),
    [
        (
            "askalono-cli-0.4.6.rust2rpm.conf",
            {"diagnostics"},
            TomlConf(
                {
                    "features": {
                        "enable": [
                            "diagnostics",
                        ],
                    },
                },
            ),
        ),
        (
            "chrono-0.4.23.rust2rpm.conf",
            {"__doctest"},
            TomlConf(
                {
                    "features": {
                        "enable-all": True,
                        "hide": [
                            "__doctest",
                        ],
                    },
                },
            ),
        ),
        (
            "glib-sys-0.17.2.rust2rpm.conf",
            {"v2_58", "v2_60", "v2_62", "v2_64", "v2_66", "v2_68", "v2_70", "v2_72", "v2_74", "v2_76"},
            TomlConf(
                {
                    "features": {
                        "hide": ["v2_76"],
                    },
                    "requires": {
                        "build": [
                            "pkgconfig(glib-2.0) >= 2.56",
                        ],
                        "lib": [
                            "pkgconfig(glib-2.0) >= 2.56",
                        ],
                        "features": {
                            "v2_58": ["pkgconfig(glib-2.0) >= 2.58"],
                            "v2_60": ["pkgconfig(glib-2.0) >= 2.60"],
                            "v2_62": ["pkgconfig(glib-2.0) >= 2.62"],
                            "v2_64": ["pkgconfig(glib-2.0) >= 2.64"],
                            "v2_66": ["pkgconfig(glib-2.0) >= 2.66"],
                            "v2_68": ["pkgconfig(glib-2.0) >= 2.68"],
                            "v2_70": ["pkgconfig(glib-2.0) >= 2.70"],
                            "v2_72": ["pkgconfig(glib-2.0) >= 2.72"],
                            "v2_74": ["pkgconfig(glib-2.0) >= 2.74"],
                        },
                    },
                },
            ),
        ),
        (
            "libsqlite3-sys-0.25.2.rust2rpm.conf",
            {"sqlcipher"},
            TomlConf(
                {
                    "requires": {
                        "build": [
                            "pkgconfig(sqlcipher)",
                            "pkgconfig(sqlite3) >= 3.7.16",
                        ],
                        "lib": [
                            "pkgconfig(sqlite3) >= 3.7.16",
                        ],
                        "features": {
                            "sqlcipher": [
                                "pkgconfig(sqlcipher)",
                            ],
                        },
                    },
                },
            ),
        ),
    ],
)
def test_conf_toml_from_ini(
    filename: str,
    features: set[str],
    expected: TomlConf,
):
    path = str(resources.files("rust2rpm.tests.samples").joinpath(filename))
    conf = IniConf.load([path], "fedora", features)
    toml = TomlConf.from_conf(conf)
    assert toml == expected


@pytest.mark.parametrize(
    ("filename", "features", "expected"),
    [
        (
            "dotenvy-0.15.7.rust2rpm.toml",
            set(),
            ["# * files required by doctests are not included in published crates"],
        ),
        (
            "reqwest-0.11.20.rust2rpm.toml",
            set(),
            ["# * skip tests which require internet access"],
        ),
    ],
    ids=repr,
)
def test_conf_to_test_comments(filename: str, features: set[str], expected: str):
    path = str(resources.files("rust2rpm.tests.samples").joinpath(filename))
    conf = TomlConf.load(path, features)
    assert conf_comments_to_spec_comments(conf.tests_comments) == expected


@pytest.mark.parametrize(
    ("filename", "features", "expected"),
    [
        (
            "difftastic-0.61.0.rust2rpm.toml",
            set(),
            [
                "# * drop crossterm/windows",
                "# * unpin libmimalloc-sys",
                "# * relax upper bounds on:",
                "#   - assert_cmd",
                "#   - bumpalo",
                "#   - home",
                "#   - ignore",
            ],
        ),
    ],
    ids=repr,
)
def test_conf_to_patch_comments(filename: str, features: set[str], expected: str):
    path = str(resources.files("rust2rpm.tests.samples").joinpath(filename))
    conf = TomlConf.load(path, features)
    assert conf_comments_to_spec_comments(conf.package_cargo_toml_patch_comments) == expected


@pytest.mark.parametrize(
    ("filename", "features", "expected"),
    [
        (
            "dotenvy-0.15.7.rust2rpm.toml",
            set(),
            [" -- --lib", " -- --tests"],
        ),
        (
            "reqwest-0.11.20.rust2rpm.toml",
            set(),
            [" -- -- --exact --skip test_allowed_methods --skip test_badssl_modern --skip test_badssl_self_signed"],
        ),
    ],
    ids=repr,
)
def test_conf_to_cargo_test_args(filename: str, features: set[str], expected: str):
    path = str(resources.files("rust2rpm.tests.samples").joinpath(filename))
    conf = TomlConf.load(path, features)
    assert conf.to_cargo_test_args() == expected


@pytest.mark.parametrize(
    ("filename", "features"),
    [
        ("askalono-cli-0.4.6.rust2rpm.toml", {"diagnostics"}),
        ("bindgen-cli-0.69.4.rust2rpm.toml", set()),
        ("chrono-0.4.23.rust2rpm.toml", {"__doctest"}),
        ("difftastic-0.61.0.rust2rpm.toml", set()),
        ("dotenvy-0.15.7.rust2rpm.toml", set()),
        (
            "glib-sys-0.17.2.rust2rpm.toml",
            {"v2_58", "v2_60", "v2_62", "v2_64", "v2_66", "v2_68", "v2_70", "v2_72", "v2_74", "v2_76"},
        ),
        ("libsqlite3-sys-0.25.2.rust2rpm.toml", {"sqlcipher"}),
        ("nix-0.24.1.rust2rpm.toml", set()),
        ("reqwest-0.11.20.rust2rpm.toml", set()),
        ("tokio-1.19.2.rust2rpm.toml", set()),
    ],
)
def test_load_config(filename: str, features: set[str]):
    path = str(resources.files("rust2rpm.tests.samples").joinpath(filename))
    load_config("fedora", features, path)


@pytest.mark.parametrize(
    ("filename", "features"),
    [
        ("askalono-cli-0.4.6.rust2rpm.conf", {"diagnostics"}),
        ("chrono-0.4.23.rust2rpm.conf", {"__doctest"}),
        ("example-full.rust2rpm.conf", {"foo", "bar", "baz"}),
        ("example-most.rust2rpm.conf", {"foo", "bar", "baz"}),
        ("example-some.rust2rpm.conf", set()),
        (
            "glib-sys-0.17.2.rust2rpm.conf",
            {"v2_58", "v2_60", "v2_62", "v2_64", "v2_66", "v2_68", "v2_70", "v2_72", "v2_74", "v2_76"},
        ),
        ("libsqlite3-sys-0.25.2.rust2rpm.conf", {"sqlcipher"}),
    ],
)
def test_conf_upgrade(filename: str, features: set[str]):
    path = str(resources.files("rust2rpm.tests.samples").joinpath(filename))
    assert os.path.exists(path)
    IniConf.load([path], "fedora", features).upgrade(features)


@pytest.mark.parametrize(
    "features",
    [{"foobar", "barbaz", "bazbar", "barbar"}, None],
    ids=repr,
)
def test_load_full_example(features: set[str] | None):
    path = str(resources.files("rust2rpm.tests.samples").joinpath("example-full.rust2rpm.toml"))
    conf = TomlConf.load(path, features)

    # [package] table
    assert conf.package_summary == "Summary"
    assert conf.package_description == "Description Line 1\nDescription Line 2"
    assert conf.package_url == "https://example.com/rust2rpm/example-full"
    assert conf.package_source_url == "https://example.com/rust2rpm/example-full/archive/0.1.0.tar.gz"
    assert conf.package_supported_arches == ["x86_64", "aarch64"]
    assert conf.package_bin_package_name == "hello"
    assert conf.package_cargo_install_bin is True
    assert conf.package_cargo_install_lib is True
    assert conf.package_debuginfo_level == 2
    assert conf.package_cargo_toml_patch_comments == ["hello", "world"]

    assert isinstance(conf.package_license_files, dict)
    assert conf.package_license_files["include"] == ["LICENXE-MIT", "LICENXE-Apache"]
    assert conf.package_license_files["exclude"] == ["COPYRIGHTIE", "COPYWRONGIE"]

    assert isinstance(conf.package_doc_files, list)
    assert conf.package_doc_files == ["README.rstuvwxyz", "NEWSIES"]

    assert isinstance(conf.package_extra_sources, list)
    assert conf.package_extra_sources[0].number == 3
    assert conf.package_extra_sources[0].file == "man.1"
    assert conf.package_extra_sources[0].comments == ["a man page"]
    assert conf.package_extra_sources[0].comment_lines == ["# * a man page"]

    assert isinstance(conf.package_extra_patches, list)
    assert conf.package_extra_patches[0].number == 3
    assert conf.package_extra_patches[0].file == "a.patch"
    assert conf.package_extra_patches[0].comments == ["a patch"]
    assert conf.package_extra_patches[0].comment_lines == ["# * a patch"]

    assert conf.package_extra_files == ["%{_mandir}/man1/man.1*"]
    assert conf.package_bin_renames == {"hello": "world"}

    # [scripts] table
    assert conf.scripts_prep_pre == ['echo "HELLO!"']
    assert conf.scripts_prep_post == ['echo "GOODBYE!"']
    assert conf.scripts_build_pre == ['echo "HELLO!"']
    assert conf.scripts_build_post == ['echo "GOODBYE!"']
    assert conf.scripts_install_pre == ['echo "HELLO!"']
    assert conf.scripts_install_post == ['echo "GOODBYE!"']
    assert conf.scripts_check_pre == ['echo "HELLO!"']
    assert conf.scripts_check_post == ['echo "GOODBYE!"']

    # [tests] table
    assert conf.tests_run == ["bin", "lib", "doc", "tests"]
    assert conf.tests_skip == ["foo", "bar"]
    assert conf.tests_skip_exact is True
    assert conf.tests_comments == ["run most but not all tests"]
    assert conf.tests_comment_lines == ["# * run most but not all tests"]

    # [features] table
    assert conf.features_enable_all is False
    assert conf.features_enable == ["foobar", "barbaz"]
    assert conf.features_disable_default is False
    assert conf.features_hide == ["bazbar"]

    # [requires] table
    assert conf.requires_build == ["echo"]
    assert conf.requires_test == ["echo"]
    assert conf.requires_bin == ["echo"]
    assert conf.requires_lib == ["echo"]
    assert conf.requires_features == {"barbar": ["echo"]}


def test_load_some_example():
    path = str(resources.files("rust2rpm.tests.samples").joinpath("example-some.rust2rpm.toml"))
    conf = TomlConf.load(path, set())

    assert isinstance(conf.package_license_files, list)
    assert conf.package_license_files == ["LICENXE-MIT", "LICENXE-Apache"]

    assert isinstance(conf.package_doc_files, dict)
    assert conf.package_doc_files["include"] == ["README.rstuvwxyz", "NEWSIES"]
    assert conf.package_doc_files["exclude"] == ["HELLO"]

    assert conf.package_extra_sources == []
    assert conf.package_extra_patches == []

    assert conf.tests_run == ["none"]
    assert conf.tests_comments == ["run no tests"]
    assert conf.tests_comment_lines == ["# * run no tests"]


@pytest.mark.parametrize(
    ("string", "error"),
    [
        (
            textwrap.dedent(
                """\
                [tests]
                run = ["none", "lib"]
                comments = []
                """,
            ),
            "Invalid set of tests to run:",
        ),
        (
            textwrap.dedent(
                """\
                [tests]
                run = ["all", "lib"]
                comments = []
                """,
            ),
            "Invalid set of tests to run:",
        ),
        (
            textwrap.dedent(
                """\
                [features]
                enable-all = true
                disable-default = true
                """,
            ),
            "Conflicting settings for features: 'enable-all' and 'disable-default'",
        ),
        (
            textwrap.dedent(
                """\
                [features]
                enable = ["foo"]
                """,
            ),
            "Unrecognized enabled feature: foo",
        ),
        (
            textwrap.dedent(
                """\
                [features]
                hide = ["foo"]
                """,
            ),
            "Unrecognized hidden feature: foo",
        ),
        (
            textwrap.dedent(
                """\
                [requires]
                features.foo = ["bar"]
                """,
            ),
            "Unrecognized Requires for feature: foo",
        ),
    ],
    ids=repr,
)
def test_load_fail(string: str, error: str):
    with pytest.raises(ConfError) as exc:
        TomlConf.from_str(string, set())
    assert error in str(exc)
