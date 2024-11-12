from abc import ABCMeta, abstractmethod
from dataclasses import dataclass

from cargo2rpm.metadata import Metadata


class InvalidVersionError(ValueError):
    pass


@dataclass(frozen=True)
class Project(metaclass=ABCMeta):
    name: str
    version: str
    metadata: Metadata

    doc_files: list[str]
    license_files: list[str]

    automatic_diff: list[str] | None
    manual_diff: list[str] | None
    vendor_tarball: str | None

    @property
    @abstractmethod
    def rpm_name(self) -> str: ...
