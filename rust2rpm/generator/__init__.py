"""Module containing template rendering and template parameter gathering functionality."""

from .parameters import InvalidMetadataError
from .template import Template

__all__ = [
    "InvalidMetadataError",
    "Template",
]
