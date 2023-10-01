from importlib import resources
from typing import Optional

import pytest

from rust2rpm.conf import Rust2RpmConf, to_list


@pytest.mark.parametrize(
    "filename,features,expected",
    [
        (
            "askalono-cli-0.4.6.rust2rpm.conf",
            {"diagnostics"},
            Rust2RpmConf(enabled_features=["diagnostics"]),
        ),
        (
            "chrono-0.4.23.rust2rpm.conf",
            {"__doctest"},
            Rust2RpmConf(all_features=True, unwanted_features=["__doctest"]),
        ),
        (
            "libsqlite3-sys-0.25.2.rust2rpm.conf",
            {"sqlcipher"},
            Rust2RpmConf(
                buildrequires=["pkgconfig(sqlcipher)", "pkgconfig(sqlite3) >= 3.7.16"],
                lib_requires={None: ["pkgconfig(sqlite3) >= 3.7.16"], "sqlcipher": ["pkgconfig(sqlcipher)"]},
            ),
        ),
        (
            "glib-sys-0.17.2.rust2rpm.conf",
            {"v2_58", "v2_60", "v2_62", "v2_64", "v2_66", "v2_68", "v2_70", "v2_72", "v2_74", "v2_76"},
            Rust2RpmConf(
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
    ],
)
def test_rust2rpm_conf_load(
    filename: str,
    features: set[str],
    expected: Rust2RpmConf,
):
    path = str(resources.files("rust2rpm.tests.samples").joinpath(filename))
    conf = Rust2RpmConf.load([path], "fedora", features)
    assert conf == expected


def test_to_list():
    assert to_list("1\n2") == ["1", "2"]
    assert to_list("1\n\n   2") == ["1", "2"]
    assert to_list("   2   ") == ["2"]
    assert to_list("\n\n") == []
