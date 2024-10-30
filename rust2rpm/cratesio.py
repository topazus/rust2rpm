import os
from urllib.parse import urljoin

import requests
import tqdm
from cargo2rpm.semver import Version

from rust2rpm import log
from rust2rpm.utils import remove_on_error

CRATES_IO_API_URL = "https://crates.io/api/v1/"
XDG_CACHE_HOME = os.getenv("XDG_CACHE_HOME", os.path.expanduser("~/.cache"))
CACHE_DIR = os.path.join(XDG_CACHE_HOME, "rust2rpm")


class NoVersionsError(Exception):
    pass


def query_available_versions(crate: str, *, stable: bool = True) -> list[Version]:
    url = urljoin(CRATES_IO_API_URL, f"crates/{crate}/versions")
    req = requests.get(url, headers={"User-Agent": "rust2rpm"}, timeout=10)
    req.raise_for_status()
    versions = req.json()["versions"]

    parsed_versions = map(lambda x: Version.parse(x["num"]), filter(lambda x: not x["yanked"], versions))

    if stable:
        return list(filter(lambda x: x.pre is None, parsed_versions))
    else:
        return list(parsed_versions)


def query_newest_version(crate: str) -> str:
    url = urljoin(CRATES_IO_API_URL, f"crates/{crate}/versions")
    req = requests.get(url, headers={"User-Agent": "rust2rpm"}, timeout=10)
    req.raise_for_status()
    versions = req.json()["versions"]

    def is_stable(s: dict) -> bool:
        return Version.parse(s["num"]).pre is None

    def is_not_yanked(s: dict) -> bool:
        return not s["yanked"]

    # return the most recent, non-yanked stable version

    def is_not_yanked_and_stable(s: dict) -> bool:
        return is_stable(s) and is_not_yanked(s)

    not_yanked_and_stable = [*filter(is_not_yanked_and_stable, versions)]
    if len(not_yanked_and_stable) > 0:
        version = not_yanked_and_stable[0]["num"]
        return version

    # there are no non-yanked stable versions:
    # fall back to the latest pre-release

    not_yanked = [*filter(is_not_yanked, versions)]
    if len(not_yanked) > 0:
        version = not_yanked[0]["num"]
        log.warn(f"No stable versions available. Falling back to the latest pre-release version {version!r}.")
        return version

    # there are no non-yanked versions: fatal
    raise NoVersionsError()


def download_crate(name: str, version: str | None = None) -> tuple[str, str]:
    if version is None:
        # query crates.io for the latest version
        version = query_newest_version(name)

    os.makedirs(CACHE_DIR, exist_ok=True)

    crate_file_name = f"{name}-{version}.crate"
    crate_file_path = os.path.join(CACHE_DIR, crate_file_name)

    if not os.path.isfile(crate_file_path):
        url = urljoin(CRATES_IO_API_URL, f"crates/{name}/{version}/download#")
        req = requests.get(url, stream=True, headers={"User-Agent": "rust2rpm"}, timeout=10)
        req.raise_for_status()
        total = int(req.headers["Content-Length"])

        with remove_on_error(crate_file_path), open(crate_file_path, "wb") as f:
            for chunk in tqdm.tqdm(
                req.iter_content(),
                f"Downloading {crate_file_name}",
                total=total,
                unit="B",
                unit_scale=True,
            ):
                f.write(chunk)

    return crate_file_path, version
