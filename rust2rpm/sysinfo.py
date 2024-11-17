import ast
import re
from pathlib import Path


def read_os_release() -> dict[str, str]:
    try:
        with Path("/etc/os-release").open() as file:
            contents = file.read()
    except FileNotFoundError:
        with Path("/usr/lib/os-release").open() as file:
            contents = file.read()

    data = {}

    for line in contents.splitlines():
        stripped = line.rstrip()
        if not stripped or stripped.startswith("#"):
            continue
        if m := re.match(r"([A-Z][A-Z_0-9]+)=(.*)", stripped):
            name, val = m.groups()
            if val and val[0] in "\"'":
                val = ast.literal_eval(val)
            data[name] = val

    return data
