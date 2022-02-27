import pytest

from rust2rpm import cfg

def test_pyparsing_run_tests():
    g = cfg.cfg_grammar()

    g.run_tests("""\
    cfg(target_os = "macos")
    cfg(any(foo, bar))
    cfg(all(unix, target_pointer_width = "32"))
    cfg(not(foo))
    """)

@pytest.mark.parametrize('expr, expected', [
    ('cfg(target_os = "macos")',
     False),
    ('cfg(any(foo, bar))',
     False),
    ('cfg(all(unix, target_pointer_width = "16"))',
     False),
    ('cfg(not(foo))',
     True),

    ('cfg(unix)',
     True),
    ('cfg(not(unix))',
     False),
    ('cfg(windows)',
     False),
    ('cfg(linux)',   # not defined
     False),
    ('cfg(not(windows))',
     True),
    ('cfg(any(unix, windows))',
     True),
    ('cfg(any(windows, unix))',
     True),
    ('cfg(any(windows, windows, windows))',
     False),

    ('cfg(target_os = "linux")',
     True),
    ('cfg(any(target_os = "linux"))',
     True),
    ('cfg(all(target_os = "linux"))',
     True),
    ('cfg(any(target_os = "linux", target_os = "macos"))',
     True),

    ('cfg(any(target_pointer_width = "16", target_pointer_width = "32", target_pointer_width = "64"))',
     True),
    ('cfg(all(target_pointer_width = "16", target_pointer_width = "32", target_pointer_width = "64"))',
     False),

])
def test_expressions(expr, expected):
    parsed = cfg.cfg_grammar().parse_string(expr)
    value = cfg.evaluate(parsed[0])
    assert value == expected
