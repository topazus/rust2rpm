from importlib import resources
from typing import Optional

import pytest

from rust2rpm.conf import Rust2RpmConf


@pytest.mark.parametrize(
    "filename,features,all_features,unwanted_features,enabled_features,buildrequires,testrequires,bin_requires,lib_requires",
    [
        (
            "askalono-cli-0.4.6.rust2rpm.conf",
            {"diagnostics"},
            False,
            list(),
            ["diagnostics"],
            list(),
            list(),
            list(),
            dict(),
        ),
        (
            "chrono-0.4.23.rust2rpm.conf",
            {"__doctest"},
            True,
            ["__doctest"],
            list(),
            list(),
            list(),
            list(),
            dict(),
        ),
        (
            "libsqlite3-sys-0.25.2.rust2rpm.conf",
            {"sqlcipher"},
            False,
            list(),
            list(),
            ["pkgconfig(sqlcipher)", "pkgconfig(sqlite3) >= 3.7.16"],
            list(),
            list(),
            {None: ["pkgconfig(sqlite3) >= 3.7.16"], "sqlcipher": ["pkgconfig(sqlcipher)"]},
        ),
        (
            "glib-sys-0.17.2.rust2rpm.conf",
            {"v2_58", "v2_60", "v2_62", "v2_64", "v2_66", "v2_68", "v2_70", "v2_72", "v2_74", "v2_76"},
            False,
            ["v2_76"],
            list(),
            ["pkgconfig(glib-2.0) >= 2.56"],
            list(),
            list(),
            {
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
    ],
)
def test_rust2rpm_conf_load(
    filename: str,
    features: set[str],
    all_features: bool,
    unwanted_features: list[str],
    enabled_features: list[str],
    buildrequires: list[str],
    testrequires: list[str],
    bin_requires: list[str],
    lib_requires: dict[Optional[str], list[str]],
):
    path = str(resources.files("rust2rpm.tests.samples").joinpath(filename))
    conf = Rust2RpmConf.load(path, "fedora", features)

    assert conf.all_features == all_features
    assert conf.unwanted_features == unwanted_features
    assert conf.enabled_features == enabled_features
    assert conf.buildrequires == buildrequires
    assert conf.testrequires == testrequires
    assert conf.bin_requires == bin_requires
    assert conf.lib_requires == lib_requires
