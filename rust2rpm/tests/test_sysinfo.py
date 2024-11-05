from rust2rpm.sysinfo import get_default_target


def test_get_default_target():
    assert get_default_target() in {"fedora", "mageia", "opensuse"}
