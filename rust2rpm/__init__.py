from rust2rpm import licensing

__all__ = ["licensing"]

# Versioning policy:
#
# - Increment major version if rendered spec files have changed
#   (for example, because of changes to the template).
# - Increment only the minor version if spec file rendering is unchanged since
#   the release of the last major version, but new features were added.
# - Increment only the patch version if there were only bug fixes since the
#   release of the last minor version.
#
# Only the major version is included in the header of generated spec files.
__version__ = "25.0.4"

TARGET_ARCHES = [
    "x86_64",
    "x86",
    "aarch64",
    "arm",
    "powerpc64",
    "s390x",
    "riscv64",
]
