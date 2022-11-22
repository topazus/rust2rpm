import argparse
import subprocess


def query(crate: str, release: str):
    if release == "rawhide":
        repos = ["rawhide", "rawhide-source"]
    else:
        repos = ["fedora", "fedora-source", "updates", "updates-source"]

    cmd = ["dnf", "--quiet", "--installroot", "/tmp/dnf/"]
    for repo in repos:
        cmd.extend(["--repo", repo])

    cmd.extend(["--releasever", release])

    cmd.extend(
        [
            "repoquery",
            "--whatrequires",
            f"rust-{crate}-devel",
            "--whatrequires",
            f"rust-{crate}+*-devel",
        ]
    )

    ret = subprocess.run(cmd, stdout=subprocess.PIPE)
    ret.check_returncode()

    dependents = ret.stdout.decode().strip().split("\n")

    return dependents


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("crate", action="store", help="Name of the crate (with optional compat suffix)")
    parser.add_argument(
        "release", action="store", default="rawhide", nargs="?", help="Fedora release to check (default: rawhide)"
    )
    args = parser.parse_args()

    crate = args.crate
    release = args.release

    try:
        dependents = query(crate, release)
    except subprocess.CalledProcessError as e:
        print("Failed to query DNF repository metadata:")
        print(e)
        return 1

    if not dependents:
        print(f"Crate {crate!r} is a leaf package in Fedora {release}.")
    elif all(dep.startswith(f"rust-{crate}+") for dep in dependents):
        print(f"Crate {crate!r} is a leaf package in Fedora {release}.")
        print("The only dependent packages are its own sub-packages.")
    else:
        print(f"The following packages depend on the current version of {crate!r}:")
        for dep in dependents:
            print("-", dep)

    return 0


if __name__ == "__main__":
    exit(main())
