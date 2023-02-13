import os

from rust2rpm import licensing

__version__ = "23"

if CARGO := os.environ.get("CARGO"):
    pass
else:
    CARGO = "cargo"

TARGET_ARCHES = [
    "x86_64",
    "x86",
    "aarch64",
    "arm",
    "powerpc64",
    "s390x",
]
