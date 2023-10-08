import shutil
import subprocess

from rust2rpm import log


def generate_vendor_tarball(toml_path: str, project_name: str, project_version: str) -> str:
    tarball_name = f"{project_name}-{project_version}-vendor.tar.xz"

    log.info("Generating vendor tarball ...")

    ret = subprocess.run(
        ["cargo", "vendor", "--versioned-dirs", "--manifest-path", toml_path, "vendor/"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    ret.check_returncode()

    log.info("Compressing vendor tarball ...")

    ret = subprocess.run(["tar", "-cJvf", tarball_name, "vendor/"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    ret.check_returncode()

    shutil.rmtree("vendor/")

    return tarball_name
