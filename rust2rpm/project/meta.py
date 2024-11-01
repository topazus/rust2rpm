from abc import ABCMeta, abstractmethod
from dataclasses import dataclass

from cargo2rpm.metadata import Metadata


class InvalidVersionError(ValueError):
    pass


@dataclass(frozen=True)
class Project(metaclass=ABCMeta):
    name: str
    version: str
    diffs: tuple[list[str] | None, list[str] | None]
    metadata: Metadata
    doc_files: list[str]
    license_files: list[str]
    vendor_tarball: str | None

    @property
    @abstractmethod
    def rpm_name(self) -> str: ...
