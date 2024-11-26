"""Module containing shared functionality for loading project metadata."""


def file_name_auto_patch(name: str) -> str:
    """File name of the default name for the automatically generated Cargo.toml patch."""
    return f"{name}-fix-metadata-auto.diff"


def file_name_manual_patch(name: str) -> str:
    """File name of the default name for the manually created Cargo.toml patch."""
    return f"{name}-fix-metadata.diff"
