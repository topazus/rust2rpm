from abc import ABCMeta, abstractmethod
from dataclasses import dataclass

from cargo2rpm.metadata import Metadata


class InvalidVersionError(ValueError):
    pass


@dataclass(frozen=True)
class PatchFile:
    name: str
    contents: list[str]


@dataclass(frozen=True)
class Project(metaclass=ABCMeta):
    name: str
    version: str
    metadata: Metadata

    doc_files: list[str]
    license_files: list[str]

    auto_patch: PatchFile | None
    manual_patch: PatchFile | None

    vendor_tarball: str | None

    @property
    @abstractmethod
    def rpm_name(self) -> str: ...
