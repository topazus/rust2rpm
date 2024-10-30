import pytest

from rust2rpm.utils import package_name_compat, package_name_suffixed


@pytest.mark.parametrize(
    ("crate", "suffix", "expected"),
    [
        ("syn", "0.4", "rust-syn0.4"),
        ("syn", "1", "rust-syn1"),
        ("socket2", "0.3", "rust-socket2_0.3"),
        ("version-compare", "0.0.11", "rust-version-compare0.0.11"),
    ],
    ids=repr,
)
def test_package_name_suffixed(crate: str, suffix: str, expected: str):
    assert package_name_suffixed(crate, suffix) == expected


@pytest.mark.parametrize(
    ("crate", "version", "expected"),
    [
        ("syn", "0.4.0", "rust-syn0.4"),
        ("syn", "1.0.109", "rust-syn1"),
        ("socket2", "0.3.4", "rust-socket2_0.3"),
        ("version-compare", "0.0.11", "rust-version-compare0.0.11"),
    ],
    ids=repr,
)
def test_package_name_compat(crate: str, version: str, expected: str):
    assert package_name_compat(crate, version) == expected
