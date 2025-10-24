"""Module containing Jinja2 template handling and rendering."""

import time
from dataclasses import dataclass
from typing import Any

import jinja2

from rust2rpm.conf import TomlConf
from rust2rpm.project import Project
from rust2rpm.sysinfo import Target

from .parameters import Parameters, ParametersFedora, ParametersMageia, ParametersOpenSUSE, ParametersPlain


def spec_file_template(filename: str) -> jinja2.Template:
    """Load Jinja2 spec file template."""
    env = jinja2.Environment(
        loader=jinja2.ChoiceLoader([jinja2.FileSystemLoader(["/"]), jinja2.PackageLoader("rust2rpm", "templates")]),
        extensions=["jinja2.ext.do"],
        trim_blocks=True,
        lstrip_blocks=True,
        autoescape=False,
        undefined=jinja2.StrictUndefined,
        keep_trailing_newline=True,
    )

    return env.get_template(filename)


def parameters_as_dict(p: Parameters) -> dict[str, Any]:
    """Convert `Parameters` into a dictionary suitable for passing to `jinja2.Template.render`.

    Class attributes that start with underscores are ignored.
    """
    return {attr: getattr(p, attr) for attr in dir(p) if not attr.startswith("_")}


@dataclass(frozen=True)
class Template:
    """Template for rendering spec files with the "crate" template."""

    project: Project
    """Project for which the spec file is rendered."""

    conf: TomlConf
    """Global rust2rpm configuration."""

    target: Target
    """Target for which the spec file is rendered."""

    date: time.struct_time | None
    """Optional timestamp for generated changelog entries.
    Falls back to the current time if not specified."""

    packager: str | None
    """Optional user identification for generated changelog entries.
    Falls back to dummy values if not specified."""

    use_relative_license_paths: bool
    """Predicate that controls whether relative or absolute paths are used
    for %license files in %files listings."""

    use_rpmautospec: bool
    """Predicate that controls whether rpmautospec is used for
    the Release tag and %changelog."""

    make_changelog_entry: bool
    """Predicate that controls whether a changelog entry is automatically generated."""

    def render(self) -> str:
        """Render spec file from template with the computed parameters."""
        template = spec_file_template("crate.spec")

        parameter_cls: type[Parameters]
        match self.target:
            case Target.FEDORA:
                parameter_cls = ParametersFedora
            case Target.MAGEIA:
                parameter_cls = ParametersMageia
            case Target.OPENSUSE:
                parameter_cls = ParametersOpenSUSE
            case Target.PLAIN:
                parameter_cls = ParametersPlain
            case x:  # pragma nocover
                msg = f"{x} is not a supported target for project-type packages"
                raise ValueError(msg)

        parameters = parameter_cls(
            _project=self.project,
            _conf=self.conf,
            _target=self.target,
            _use_relative_license_paths=self.use_relative_license_paths,
            _make_changelog_entry=self.make_changelog_entry,
            _date=self.date,
            _packager=self.packager,
            _use_rpmautospec=self.use_rpmautospec,
        )

        contents = template.render(**parameters_as_dict(parameters))

        if not contents.endswith("\n"):
            contents += "\n"

        return contents
