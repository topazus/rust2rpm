from rust2rpm.sysinfo import TARGET_NAMES, get_default_target


def test_get_default_target():
    assert get_default_target() in TARGET_NAMES
