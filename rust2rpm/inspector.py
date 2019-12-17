import argparse
import glob
import os
import sys

from . import Metadata
from .metadata import normalize_deps


def _get_binaries(cargo_toml):
    manifest = Metadata.manifest(cargo_toml, check=False)
    return [
        t['name'] for t in manifest.get('targets', []) if 'bin' in t['kind']
    ]


def _cargo_toml(source_path, path, exclude_vendor=True):
    """Find a Cargo.toml related with a binary."""
    # If path is aready a Cargo.toml file, we are done
    if path.endswith('Cargo.toml'):
        return os.path.join(source_path, path)

    binary = os.path.basename(path)
    cargo_tomls = glob.glob(os.path.join(source_path, '**/Cargo.toml'),
                            recursive=True)
    for cargo_toml in cargo_tomls:
        if exclude_vendor and 'vendor' in cargo_toml.split(os.sep):
            continue

        if binary in _get_binaries(cargo_toml):
            return cargo_toml
    raise Exception(f'Cargo.toml not found for binary {binary}')


def _go_to_top_cargo_toml(source_path, path):
    """Find the top Cargo.toml and change directory."""
    path = os.path.dirname(path)
    while path != source_path:
        if os.path.exists(os.path.join(path, 'Cargo.toml')):
            os.chdir(path)
        path = os.path.dirname(path)


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("-n", "--name", action="store_true", help="Print name")
    group.add_argument("-v", "--version", action="store_true", help="Print version")
    group.add_argument("-rv", "--rpm-version", action="store_true", help="Print version (in RPM format)")
    group.add_argument("-t", "--target-kinds", action="store_true", help="Print target kinds")
    group.add_argument("-l", "--list-features", action="store_true", help="Print features")
    group.add_argument("-P", "--provides", action="store_true", help="Print Provides")
    group.add_argument("-R", "--requires", action="store_true", help="Print Requires")
    group.add_argument("-BR", "--build-requires", action="store_true", help="Print BuildRequires")
    group.add_argument("-TR", "--test-requires", action="store_true", help="Print TestRequires")
    group.add_argument("-PV", "--provides-vendor", action="store_true", help="Print Provides when vendoring")
    fgroup = parser.add_mutually_exclusive_group()
    fgroup.add_argument("-a", "--all-features", action="store_true", help="Activate all features")
    fgroup.add_argument("-f", "--features", default="default", help="Feature(s) to work on (comma-separated)")
    parser.add_argument("--force", action="store_true", help="Force print vendoring provides")
    parser.add_argument("-p", "--path", help="Path where the source project is living")
    parser.add_argument("file", nargs="*", help="Path(s) to Cargo.toml")
    args = parser.parse_args()

    args.path = os.path.abspath(args.path) if args.path else os.getcwd()

    files = args.file or sys.stdin.readlines()
    files = [_cargo_toml(args.path, f.rstrip()) for f in files]

    features = set()
    for f in args.features.split(","):
        features.add(f or None)

    def print_deps(deps):
        if len(deps) > 0:
            print("\n".join(sorted(normalize_deps(deps))))

    def process_metadata(md):
        if args.name:
            print(md.name)
        if args.version:
            print(md._version)
        if args.rpm_version:
            print(md.version)
        if args.target_kinds:
            print("\n".join(set(tgt.kind for tgt in md.targets)))
        if args.list_features:
            for f in sorted(f for f in md.dependencies if f is not None):
                print(f)
        if args.provides:
            for f in features:
                print(md.provides(f))
        if args.requires:
            # Someone should own /usr/share/cargo/registry
            print("cargo")
            if args.all_features:
                print_deps(md.all_dependencies)
            else:
                for f in features:
                    print_deps(md.requires(f))
        if args.build_requires:
            print("rust-packaging")
            if args.all_features:
                print_deps(md.all_dependencies)
            else:
                for f in features:
                    print_deps(md.requires(f, resolve=True))
        if args.test_requires:
            print_deps(md.dev_dependencies)
        if args.provides_vendor:
            # Print the vendoring providers only if the 'vendor'
            # directory is present
            if args.force or os.path.isdir('vendor'):
                print_deps(md.resolved_dependencies())

    for f in files:
        # We need to change directory, so cargo can find any local
        # configuration file
        _go_to_top_cargo_toml(args.path, f)

        mds = Metadata.from_file(f)
        if isinstance(mds, list):
            for md in mds:
                process_metadata(md)
        else:
            process_metadata(mds)


if __name__ == "__main__":
    main()
