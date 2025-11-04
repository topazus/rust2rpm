import textwrap
from importlib import resources
from pathlib import Path

import pytest

from rust2rpm import log
from rust2rpm.conf import (
    ConfError,
    FileInEx,
    IniConf,
    TomlConf,
    load_config_ini,
    load_config_toml,
)
from rust2rpm.conf.ini import to_list
from rust2rpm.conf.toml import (
    TestsComments as TComments,
)
from rust2rpm.conf.toml import (
    TestsSkip as TSkip,
)
from rust2rpm.conf.toml import (
    TestsSkipExact as TSkipExact,
)
from rust2rpm.conf.toml import (
    conf_comments_to_spec_comments,
)

log.NOWRAP = True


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
            IniConf(enabled_features=["diagnostics"]),
        ),
        (
            "chrono-0.4.23.rust2rpm.conf",
            {"__doctest"},
            IniConf(all_features=True, unwanted_features=["__doctest"]),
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
            ),
        ),
        (
            "libsqlite3-sys-0.25.2.rust2rpm.conf",
            {"sqlcipher"},
            IniConf(
                buildrequires=["pkgconfig(sqlcipher)", "pkgconfig(sqlite3) >= 3.7.16"],
                lib_requires={None: ["pkgconfig(sqlite3) >= 3.7.16"], "sqlcipher": ["pkgconfig(sqlcipher)"]},
            ),
        ),
    ],
)
def test_ini_conf_load(
    filename: str,
    features: set[str],
    expected: IniConf,
):
    path = str(resources.files("rust2rpm.tests.data.config").joinpath(filename))
    conf = IniConf.load([path], "fedora", features)
    assert conf == expected

    path = str(resources.files("rust2rpm.tests.data.config").joinpath(filename))
    conf = IniConf.load([path], "fedora", None)
    assert conf == expected


@pytest.mark.parametrize(
    ("filename", "features", "expected"),
    [
        (
            "askalono-cli-0.4.6.rust2rpm.toml",
            {"diagnostics"},
            TomlConf.from_data(
                {
                    "features": {
                        "enable": [
                            "diagnostics",
                        ],
                    },
                },
                None,
            ),
        ),
        (
            "chrono-0.4.23.rust2rpm.toml",
            {"__doctest"},
            TomlConf.from_data(
                {
                    "features": {
                        "enable-all": True,
                        "hide": [
                            "__doctest",
                        ],
                    },
                },
                None,
            ),
        ),
        (
            "dotenvy-0.15.7.rust2rpm.toml",
            {"cli"},
            TomlConf.from_data(
                {
                    "features": {
                        "enable": [
                            "cli",
                        ],
                    },
                    "tests": {
                        "run": [
                            "lib",
                            "test:foo",
                        ],
                        "comments": [
                            "files required by doctests are not included in published crates",
                        ],
                    },
                },
                None,
            ),
        ),
        (
            "glib-sys-0.17.2.rust2rpm.toml",
            {"v2_58", "v2_60", "v2_62", "v2_64", "v2_66", "v2_68", "v2_70", "v2_72", "v2_74", "v2_76"},
            TomlConf.from_data(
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
                None,
            ),
        ),
        (
            "libsqlite3-sys-0.25.2.rust2rpm.toml",
            {"sqlcipher"},
            TomlConf.from_data(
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
                None,
            ),
        ),
        (
            "nix-0.24.1.rust2rpm.toml",
            set(),
            TomlConf.from_data(
                {
                    "tests": {
                        "run": "none",
                        "comments": ["tests are not reliable in containerized environments"],
                    },
                },
                None,
            ),
        ),
        (
            "reqwest-0.11.20.rust2rpm.toml",
            set(),
            TomlConf.from_data(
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
                None,
            ),
        ),
    ],
)
def test_toml_conf_load(
    filename: str,
    features: set[str],
    expected: TomlConf,
):
    path = Path(str(resources.files("rust2rpm.tests.data.config").joinpath(filename)))
    conf = TomlConf.load(path, features)
    assert conf == expected


@pytest.mark.parametrize(
    ("filename", "features", "expected"),
    [
        (
            "askalono-cli-0.4.6.rust2rpm.conf",
            {"diagnostics"},
            TomlConf.from_data(
                {
                    "features": {
                        "enable": [
                            "diagnostics",
                        ],
                    },
                },
                None,
            ),
        ),
        (
            "chrono-0.4.23.rust2rpm.conf",
            {"__doctest"},
            TomlConf.from_data(
                {
                    "features": {
                        "enable-all": True,
                        "hide": [
                            "__doctest",
                        ],
                    },
                },
                None,
            ),
        ),
        (
            "glib-sys-0.17.2.rust2rpm.conf",
            {"v2_58", "v2_60", "v2_62", "v2_64", "v2_66", "v2_68", "v2_70", "v2_72", "v2_74", "v2_76"},
            TomlConf.from_data(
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
                None,
            ),
        ),
        (
            "libsqlite3-sys-0.25.2.rust2rpm.conf",
            {"sqlcipher"},
            TomlConf.from_data(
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
                None,
            ),
        ),
    ],
)
def test_conf_toml_from_ini(
    filename: str,
    features: set[str],
    expected: TomlConf,
):
    path = str(resources.files("rust2rpm.tests.data.config").joinpath(filename))
    conf = IniConf.load([path], "fedora", features)
    toml = conf.upgrade()
    assert toml == expected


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
    path = Path(str(resources.files("rust2rpm.tests.data.config").joinpath(filename)))
    conf = TomlConf.load(path, features)
    assert conf_comments_to_spec_comments(conf.package.cargo_toml_patch_comments) == expected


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
def test_load_config_ini(filename: str, features: set[str]):
    path = str(resources.files("rust2rpm.tests.data.config").joinpath(filename))
    load_config_ini([path], "fedora", features)


@pytest.mark.parametrize(
    ("filename", "features"),
    [
        ("askalono-cli-0.4.6.rust2rpm.toml", {"diagnostics"}),
        ("bindgen-cli-0.69.4.rust2rpm.toml", set()),
        ("chrono-0.4.23.rust2rpm.toml", {"__doctest"}),
        ("difftastic-0.61.0.rust2rpm.toml", set()),
        ("example-complicated.toml", set()),
        ("example-full.toml", set()),
        ("example-most.toml", set()),
        ("example-some.toml", set()),
        ("dotenvy-0.15.7.rust2rpm.toml", {"cli"}),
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
def test_load_config_toml(filename: str, features: set[str]):
    path = Path(str(resources.files("rust2rpm.tests.data.config").joinpath(filename)))
    load_config_toml(path, features, warnings=True)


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
    path = str(resources.files("rust2rpm.tests.data.config").joinpath(filename))
    assert Path(path).exists()
    IniConf.load([path], "fedora", features).migrate(features)


def test_load_complicated_example():
    path = Path(str(resources.files("rust2rpm.tests.data.config").joinpath("example-complicated.rust2rpm.toml")))
    conf = TomlConf.load(path, set())

    assert conf.tests.run == ["lib", "doc", "bin:foo-cli", "test:test"]
    assert conf.tests.skip == TSkip(
        lib=["hello"],
        doc=["'src/lib.rs'"],
        bin={"foo-cli": ["broken"]},
        test={"test": ["internet"]},
    )
    assert conf.tests.skip_exact == TSkipExact(
        lib=True,
        doc=False,
        bin={"foo-cli": True},
        test={"test": False},
    )
    assert conf.tests.comments == TComments(
        lib=["skip saying hello"],
        doc=["skip broken doctests"],
        bin={"foo-cli": ["skip broken tests"]},
        test={"test": ["no internet"]},
    )


@pytest.mark.parametrize(
    "features",
    [{"foobar", "barbaz", "bazbar", "barbar"}, None],
    ids=repr,
)
def test_load_full_example(features: set[str] | None):  # noqa: PLR0915
    path = Path(str(resources.files("rust2rpm.tests.data.config").joinpath("example-full.rust2rpm.toml")))
    conf = TomlConf.load(path, features)

    # [package] table
    assert conf.package.summary == "Summary"
    assert conf.package.description == "Description Line 1\nDescription Line 2"
    assert conf.package.url == "https://example.com/rust2rpm/example-full"
    assert conf.package.supported_arches == ["x86_64", "aarch64"]
    assert conf.package.bin_package_name == "hello"
    assert conf.package.cargo_install_bin is True
    assert conf.package.cargo_install_lib is True
    assert conf.package.suppress_cdylib_install_fixme is True
    assert conf.package.debuginfo_level == 2
    assert conf.package.cargo_toml_patch_comments == ["hello", "world"]

    assert isinstance(conf.package.license_files, FileInEx)
    assert conf.package.license_files.include == ["LICENXE-MIT", "LICENXE-Apache"]
    assert conf.package.license_files.exclude == ["COPYRIGHTIE", "COPYWRONGIE"]

    assert isinstance(conf.package.doc_files, list)
    assert conf.package.doc_files == ["README.rstuvwxyz", "NEWSIES"]

    assert isinstance(conf.package.extra_sources, list)
    assert conf.package.extra_sources[0].number == 3
    assert conf.package.extra_sources[0].file == "man.1"
    assert conf.package.extra_sources[0].comments == ["a man page"]
    assert conf.package.extra_sources[0].comment_lines == ["# * a man page"]

    assert isinstance(conf.package.extra_patches, list)
    assert conf.package.extra_patches[0].number == 3
    assert conf.package.extra_patches[0].file == "a.patch"
    assert conf.package.extra_patches[0].comments == ["a patch"]
    assert conf.package.extra_patches[0].comment_lines == ["# * a patch"]

    assert conf.package.extra_files == ["%{_mandir}/man1/man.1*"]
    assert conf.package.exclude_crate_files == ["assets/"]
    assert conf.package.bin_renames == {"hello": "world"}

    # [scripts] table
    assert conf.scripts.prep.pre == ['echo "HELLO!"']
    assert conf.scripts.prep.post == ['echo "GOODBYE!"']
    assert conf.scripts.build.pre == ['echo "HELLO!"']
    assert conf.scripts.build.post == ['echo "GOODBYE!"']
    assert conf.scripts.install.pre == ['echo "HELLO!"']
    assert conf.scripts.install.post == ['echo "GOODBYE!"']
    assert conf.scripts.check.pre == ['echo "HELLO!"']
    assert conf.scripts.check.post == ['echo "GOODBYE!"']

    # [tests] table
    assert conf.tests.run == ["bin:foo-cli", "lib", "doc", "test:foo_test"]
    assert conf.tests.skip == ["foo", "bar"]
    assert conf.tests.skip_exact is True
    assert conf.tests.comments == ["run most but not all tests"]

    # [features] table
    assert conf.features.enable_all is False
    assert conf.features.enable == ["foobar", "barbaz"]
    assert conf.features.disable_default is False
    assert conf.features.hide == ["bazbar"]

    # [requires] table
    assert conf.requires.build == ["echo"]
    assert conf.requires.test == ["echo"]
    assert conf.requires.bin == ["echo"]
    assert conf.requires.lib == ["echo"]
    assert conf.requires.features == {"barbar": ["echo"]}


def test_load_some_example():
    path = Path(str(resources.files("rust2rpm.tests.data.config").joinpath("example-some.rust2rpm.toml")))
    conf = TomlConf.load(path, set())

    assert isinstance(conf.package.license_files, list)
    assert conf.package.license_files == ["LICENXE-MIT", "LICENXE-Apache"]

    assert isinstance(conf.package.doc_files, FileInEx)
    assert conf.package.doc_files.include == ["README.rstuvwxyz", "NEWSIES"]
    assert conf.package.doc_files.exclude == ["HELLO"]

    assert conf.package.extra_sources == []
    assert conf.package.extra_patches == []

    assert conf.tests.run is False
    assert conf.tests.comments == ["run no tests"]


@pytest.mark.parametrize(
    ("string", "warning"),
    [
        (
            textwrap.dedent(
                """\
                [tests]
                run = ["none"]
                comments = []
                """,
            ),
            "Using the string 'none' for the 'tests.run' setting is deprecated, use 'false' boolean instead.",
        ),
        (
            textwrap.dedent(
                """\
                [tests]
                run = ["all"]
                comments = []
                """,
            ),
            "Using the string 'all' for the 'tests.run' setting is deprecated, use a 'true' boolean instead.",
        ),
        (
            textwrap.dedent(
                """\
                [tests]
                run = "none"
                comments = []
                """,
            ),
            "Using the string 'none' for the 'tests.run' setting is deprecated, use 'false' boolean instead.",
        ),
        (
            textwrap.dedent(
                """\
                [tests]
                run = "all"
                comments = []
                """,
            ),
            "Using the string 'all' for the 'tests.run' setting is deprecated, use a 'true' boolean instead.",
        ),
        (
            textwrap.dedent(
                """\
                [tests]
                run = true
                skip.lib = ["hello"]
                comments = []
                """,
            ),
            "Skipping tests for 'lib' targets only has no effect if they are not run separately.",
        ),
        (
            textwrap.dedent(
                """\
                [tests]
                run = true
                skip-exact.lib = true
                comments = []
                """,
            ),
            "Using exact test name matches for 'lib' targets only has no effect if they are not run separately.",
        ),
        (
            textwrap.dedent(
                """\
                [tests]
                run = true
                comments.lib = []
                """,
            ),
            "Specifying comments for 'lib' target tests only has no effect if they are not run separately.",
        ),
    ],
    ids=repr,
)
def test_toml_load_warn(capsys, string: str, warning: str):  # noqa: ANN001
    TomlConf.from_str(string, set(), warnings=True)
    stderr = capsys.readouterr().err
    assert warning in stderr


@pytest.mark.parametrize(
    ("string", "error"),
    [
        (
            textwrap.dedent(
                """\
                [ubuntu]
                """,
            ),
            "Invalid section: 'ubuntu'",
        ),
        (
            textwrap.dedent(
                """\
                [DEFAULT]
                hello = world
                """,
            ),
            "Invalid key: 'hello'",
        ),
        (
            textwrap.dedent(
                """\
                [DEFAULT]
                unwanted-features = nightly
                """,
            ),
            "Unrecognized \"unwanted\" feature: 'nightly'",
        ),
        (
            textwrap.dedent(
                """\
                [DEFAULT]

                [fedora]
                enabled-features = nightly
                """,
            ),
            "Unrecognized \"enabled\" feature: 'nightly'",
        ),
    ],
    ids=repr,
)
def test_ini_load_fail(string: str, error: str):
    with pytest.raises(ConfError) as exc:
        IniConf.from_str(string, "fedora", set())
    assert error in str(exc.exconly())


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
                hide = ["default"]
                """,
            ),
            "The 'default' feature is implicitly defined by cargo, it cannot be hidden.",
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
        (
            textwrap.dedent(
                """\
                [package]
                supported-arches = ["x86_64"]
                unsupported-arches = ["aarch64"]
                """,
            ),
            "The 'supported-arches' and 'unsupported-arches' settings are mutually exclusive.",
        ),
    ],
    ids=repr,
)
def test_toml_load_fail(string: str, error: str):
    with pytest.raises(ConfError) as exc:
        TomlConf.from_str(string, set())
    assert error in str(exc.exconly())
