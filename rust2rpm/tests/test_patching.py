import os
from importlib import resources
from pathlib import Path
from typing import cast

import pytest

from rust2rpm.patching import preprocess_cargo_toml


@pytest.mark.parametrize(
    ("filename", "features", "expected"),
    [
        (
            "cxx-build-1.0.71.toml",
            {
                "experimental-async-fn",
                "parallel",
            },
            "cxx-build-1.0.71.toml.patched",
        ),
        (
            "nix-0.24.1.toml",
            {
                "acct",
                "aio",
                "default",
                "dir",
                "env",
                "event",
                "feature",
                "fs",
                "hostname",
                "inotify",
                "ioctl",
                "kmod",
                "mman",
                "mount",
                "mqueue",
                "net",
                "personality",
                "poll",
                "process",
                "pthread",
                "ptrace",
                "quota",
                "reboot",
                "resource",
                "sched",
                "signal",
                "socket",
                "term",
                "time",
                "ucontext",
                "uio",
                "user",
                "zerocopy",
            },
            "nix-0.24.1.toml.patched",
        ),
        (
            "tokio-1.19.2.toml",
            {
                "default",
                "fs",
                "full",
                "io-std",
                "io-util",
                "macros",
                "net",
                "process",
                "rt",
                "rt-multi-thread",
                "signal",
                "stats",
                "sync",
                "test-util",
                "time",
            },
            "tokio-1.19.2.toml.patched",
        ),
    ],
)
def test_drop_foreign_dependencies(filename: str, features: set[str], expected: str):
    before_path = resources.files("rust2rpm.tests.data.cargo").joinpath(filename)
    before_path = cast(Path, before_path)
    after_path = resources.files("rust2rpm.tests.data.cargo").joinpath(expected)
    after_path = cast(Path, after_path)

    toml_before = before_path.read_text()
    patched = preprocess_cargo_toml(toml_before, features) or toml_before

    if os.getenv("UPDATE_FIXTURES") == "1":  # pragma nocover
        # helper mode to create / update test fixtures
        after_path.write_text(patched)

    toml_after = after_path.read_text()

    assert patched == toml_after
