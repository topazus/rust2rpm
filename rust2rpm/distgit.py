from urllib.parse import urljoin

import requests


DIST_GIT_API_URL = "https://src.fedoraproject.org/api/0/"


def get_package_info(package):
    """Download information about package from dist-git.

    Returns JSON with package metadata, or None if the package is
    unnkown or the spec file is not present.

    >>> get_package_info('rust-alacritty')
    {...
    'name': 'rust-alacritty',
    'namespace': 'rpms',
    ...}
    """

    url = urljoin(DIST_GIT_API_URL, f"rpms/{package}")
    req = requests.get(url, headers={"User-Agent": "rust2rpm"})
    json = req.json()
    if "name" not in json:
        return None

    # E.g. https://src.fedoraproject.org/rpms/rust-tiny_http0.6/blob/rawhide/f/rust-tiny_http0.6.spec
    full_url = json["full_url"]
    spec_url = urljoin(full_url, f"blob/rawhide/f/rust-{package}.spec")
    req = requests.head(spec_url, headers={"User-Agent": "rust2rpm"})

    if not req.ok:
        # The repo exists, but doesn't have the spec file. We most
        # likely want to create a spec file to add to that repo.
        return None

    return json
