from dataclasses import dataclass
from functools import cached_property

from rust2rpm.cli import CliArgs, Target
from rust2rpm.conf import TomlConf
from rust2rpm.sysinfo import get_default_target


@dataclass(frozen=True)
class Options:
    cli_args: CliArgs
    conf: TomlConf

    @staticmethod
    def default() -> "Options":
        return Options(CliArgs.parse([]), TomlConf())

    @cached_property
    def target(self) -> Target:
        return self.cli_args.target or Target(get_default_target())

    @property
    def do_compat(self) -> bool:
        return self.cli_args.do_compat

    @property
    def do_patch(self) -> bool:
        return self.cli_args.do_patch or len(self.conf.package.cargo_toml_patch_comments) > 0

    @property
    def do_patch_foreign(self) -> bool:
        return self.cli_args.do_patch_foreign

    @property
    def do_vendor(self) -> bool:
        return self.cli_args.do_vendor or self.target == "epel8"
