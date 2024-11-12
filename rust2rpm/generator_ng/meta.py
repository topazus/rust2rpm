import time
from abc import ABCMeta, abstractmethod
from dataclasses import dataclass
from typing import Any


class InvalidMetadataError(ValueError):
    pass


class InvalidTargetError(ValueError):
    pass


class Template(metaclass=ABCMeta):
    @abstractmethod
    def render(self) -> str: ...


class Parameters:
    pass


def parameters_as_dict(p: Parameters) -> dict[str, Any]:
    return {attr: getattr(p, attr) for attr in dir(p) if not attr.startswith("_")}


@dataclass(frozen=True)
class TargetParameters(metaclass=ABCMeta):
    _date: time.struct_time | None
    _packager: str | None
    _use_rpmautospec: bool

    @property
    @abstractmethod
    def rpm_release(self) -> str:
        """RPM package Release (exact value depends on the target OS)"""

    @property
    @abstractmethod
    def rpm_group(self) -> str | None:
        """RPM package Group (not defined on for all target OS)"""

    @property
    @abstractmethod
    def include_build_requires(self) -> bool:
        """toggle between dynamically generated and static BuildRequires"""

    @property
    @abstractmethod
    def include_requires(self) -> bool:
        """toggle between dynamically generated and static Requires"""

    @property
    @abstractmethod
    def include_provides(self) -> bool:
        """toggle between dynamically generated and static Provides"""

    @property
    @abstractmethod
    def rpm_changelog_date(self) -> str:
        """date for automatically generated %changelog entry"""

    @property
    @abstractmethod
    def rpm_changelog_packager(self) -> str:
        """packager for automatically generated %changelog entry"""

    @property
    @abstractmethod
    def spec_copyright_year(self) -> str | None:
        """copyright year for templates that include it (OpenSUSE)"""

    @property
    @abstractmethod
    def rpm_buildrequires(self) -> list[str]:
        """list of generated RPM BuildRequires"""

    @property
    @abstractmethod
    def rpm_test_requires(self) -> list[str]:
        """list of generated RPM BuildRequires that are gated by an "%if %{with check}"" conditional"""

    @property
    @abstractmethod
    def rpm_requires(self) -> dict[str | None, list[str]]:
        """map of feature names to lists of generated RPM Requires for library sub-packages"""

    @property
    @abstractmethod
    def rpm_provides(self) -> dict[str | None, str]:
        """map of feature names to lists of generated RPM Provides for library sub-packages"""

    @property
    @abstractmethod
    def use_rpmautospec(self) -> bool:
        """toggle usage of RPMAutospec in generated spec files"""


@dataclass(frozen=True)
class ParametersFedora(TargetParameters, metaclass=ABCMeta):
    @property
    def rpm_release(self) -> str:
        return "%autorelease" if self._use_rpmautospec else "1%{?dist}"

    @property
    def rpm_group(self) -> str | None:
        return None

    @property
    def include_build_requires(self) -> bool:
        return False

    @property
    def include_requires(self) -> bool:
        return False

    @property
    def include_provides(self) -> bool:
        return False

    @property
    def rpm_changelog_date(self) -> str:
        date_format = "%a %b %d %Y"
        return time.strftime(date_format, self._date) if self._date else time.strftime(date_format)

    @property
    def rpm_changelog_packager(self) -> str:
        return self._packager or "rust2rpm <nobody@fedoraproject.org>"

    @property
    def spec_copyright_year(self) -> str | None:
        return None

    @property
    def rpm_buildrequires(self) -> list[str]:
        return []

    @property
    def rpm_test_requires(self) -> list[str]:
        return []

    @property
    def rpm_requires(self) -> dict[str | None, list[str]]:
        return {}

    @property
    def rpm_provides(self) -> dict[str | None, str]:
        return {}

    @property
    def use_rpmautospec(self) -> bool:
        return self._use_rpmautospec


@dataclass(frozen=True)
class ParametersMageia(TargetParameters, metaclass=ABCMeta):
    @property
    def rpm_release(self) -> str:
        return "%mkrel 1"

    @property
    def rpm_group(self) -> str | None:
        return "Development/Rust"

    @property
    def include_build_requires(self) -> bool:
        return True

    @property
    def include_requires(self) -> bool:
        return False

    @property
    def include_provides(self) -> bool:
        return False

    @property
    def rpm_changelog_date(self) -> str:
        date_format = "%a %b %d %Y"
        return time.strftime(date_format, self._date) if self._date else time.strftime(date_format)

    @property
    def rpm_changelog_packager(self) -> str:
        return self._packager or "rust2rpm <nobody@mageia.org>"

    @property
    def spec_copyright_year(self) -> str | None:
        return None

    @property
    def rpm_requires(self) -> dict[str | None, list[str]]:
        return {}

    @property
    def rpm_provides(self) -> dict[str | None, str]:
        return {}

    @property
    def use_rpmautospec(self) -> bool:
        return False


@dataclass(frozen=True)
class ParametersOpenSUSE(TargetParameters, metaclass=ABCMeta):
    @property
    def rpm_release(self) -> str:
        return "0"

    @property
    def rpm_group(self) -> str | None:
        return "Development/Libraries/Rust"

    @property
    def include_build_requires(self) -> bool:
        return True

    @property
    def include_requires(self) -> bool:
        return False

    @property
    def include_provides(self) -> bool:
        return False

    @property
    def rpm_changelog_date(self) -> str:
        date_format = "%a %b %d %T %Z %Y"
        return time.strftime(date_format, self._date) if self._date else time.strftime(date_format)

    @property
    def rpm_changelog_packager(self) -> str:
        return self._packager or "rust2rpm <opensuse-packaging@opensuse.org>"

    @property
    def spec_copyright_year(self) -> str | None:
        return time.strftime("%Y")

    @property
    def rpm_requires(self) -> dict[str | None, list[str]]:
        return {}

    @property
    def rpm_provides(self) -> dict[str | None, str]:
        return {}

    @property
    def use_rpmautospec(self) -> bool:
        return False


@dataclass(frozen=True)
class ParametersEpelEight(TargetParameters, metaclass=ABCMeta):
    @property
    def rpm_release(self) -> str:
        return "%autorelease" if self._use_rpmautospec else "1%{?dist}"

    @property
    def rpm_group(self) -> str | None:
        return None

    @property
    def include_build_requires(self) -> bool:
        return False

    @property
    def include_requires(self) -> bool:
        return False

    @property
    def include_provides(self) -> bool:
        return False

    @property
    def rpm_changelog_date(self) -> str:
        date_format = "%a %b %d %Y"
        return time.strftime(date_format, self._date) if self._date else time.strftime(date_format)

    @property
    def rpm_changelog_packager(self) -> str:
        return self._packager or "rust2rpm <nobody@fedoraproject.org>"

    @property
    def spec_copyright_year(self) -> str | None:
        return None

    @property
    def rpm_buildrequires(self) -> list[str]:
        return []

    @property
    def rpm_test_requires(self) -> list[str]:
        return []

    @property
    def rpm_requires(self) -> dict[str | None, list[str]]:
        return {}

    @property
    def rpm_provides(self) -> dict[str | None, str]:
        return {}

    @property
    def use_rpmautospec(self) -> bool:
        return self._use_rpmautospec


@dataclass(frozen=True)
class ParametersPlain(TargetParameters, metaclass=ABCMeta):
    @property
    def rpm_release(self) -> str:
        return "1%{?dist}"

    @property
    def rpm_group(self) -> str | None:
        return None

    @property
    def include_build_requires(self) -> bool:
        return True

    @property
    def include_requires(self) -> bool:
        return True

    @property
    def include_provides(self) -> bool:
        return True

    @property
    def rpm_changelog_date(self) -> str:
        date_format = "%a %b %d %Y"
        return time.strftime(date_format, self._date) if self._date else time.strftime(date_format)

    @property
    def rpm_changelog_packager(self) -> str:
        return self._packager or "rust2rpm <packager@example.com>"

    @property
    def spec_copyright_year(self) -> str | None:
        return time.strftime("%Y")

    @property
    def use_rpmautospec(self) -> bool:
        return False
