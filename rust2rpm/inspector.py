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

    def process_metadata(md):
        data = []
        if args.name:
            data.append(md.name)
        if args.version:
            data.append(md._version)
        if args.rpm_version:
            data.append(md.version)
        if args.target_kinds:
            data.extend('\n'.join(set(tgt.kind for tgt in md.targets)))
        if args.list_features:
            data.extend(f for f in md.dependencies if f is not None)
        if args.provides:
            data.extend(md.provides(f) for f in features)
        if args.requires:
            # Someone should own /usr/share/cargo/registry
            data.append('cargo')
            if args.all_features:
                data.extend(md.all_dependencies)
            else:
                for f in features:
                    data.extend(md.requires(f))
        if args.build_requires:
            data.append("rust-packaging")
            if args.all_features:
                data.extend(md.all_dependencies)
            else:
                for f in features:
                    data.extend(md.requires(f, resolve=True))
        if args.test_requires:
            data.extend(md.dev_dependencies)
        if args.provides_vendor:
            # Print the vendoring providers only if the 'vendor'
            # directory is present
            if args.force or os.path.isdir('vendor'):
                data.extend(md.resolved_dependencies())
        return data

    for f in files:
        # We need to change directory, so cargo can find any local
        # configuration file
        _go_to_top_cargo_toml(args.path, f)

        data = []
        mds = Metadata.from_file(f)
        for md in mds:
            data.extend(process_metadata(md))
        # Converting a data element to string can generate a multiple
        # line string.  We flatten the lines via a double interation.
        for line in sorted({d for dat in data for d in str(dat).splitlines()}):
            print(line)


if __name__ == "__main__":
    main()
