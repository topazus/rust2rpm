"""Module containing functionality for interacting with the <https://src.fedoraproject.org> API."""

from enum import StrEnum, auto
from http import HTTPStatus
from urllib.parse import urljoin

import requests

DIST_GIT_API_URL = "https://src.fedoraproject.org/api/0/"


class PackageState(StrEnum):
    """Different states a package can be in (missing. retired, current)."""

    MISSING = auto()
    RETIRED = auto()
    CURRENT = auto()


def get_package_info(package: str) -> tuple[PackageState, str | None]:  # pragma nocover: requires internet access
    """Query src.fedoraproject.org API for information about a package.

    Arguments:
        package: The (source) name of the package under the `rpms/` namespace.

    Returns:
        Tuple of PackageState and an optional URL string. If the package
        doesn't exist, no URL is returned. If the package currently exists or
        did exist in the past and is currently retired in the rawhide branch, a
        URL is returned.

    """
    # check if the dist-git repository exists

    url = urljoin(DIST_GIT_API_URL, f"rpms/{package}")
    req = requests.get(url, headers={"User-Agent": "rust2rpm"}, timeout=10)
    data = req.json()

    if req.status_code == HTTPStatus.NOT_FOUND:
        return PackageState.MISSING, None

    # check if there is a spec file on the rawhide branch

    full_url = data["full_url"]
    if not full_url.endswith("/"):
        # ensure the base URL has a trailing slash;
        # otherwise urljoin mangles the URL
        full_url += "/"

    spec_url = urljoin(full_url, "blob/rawhide/f/dead.package")
    req = requests.head(spec_url, headers={"User-Agent": "rust2rpm"}, timeout=10)

    if req.ok:
        return PackageState.RETIRED, full_url

    if req.status_code == HTTPStatus.NOT_FOUND:
        return PackageState.CURRENT, full_url

    req.raise_for_status()

    msg = f"Unhandled HTTP response code in retirement check: {req.status_code}"
    raise ValueError(msg)
