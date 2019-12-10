import argparse
import sys

from . import Metadata
from .metadata import normalize_deps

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
    fgroup = parser.add_mutually_exclusive_group()
    fgroup.add_argument("-a", "--all-features", action="store_true", help="Activate all features")
    fgroup.add_argument("-f", "--features", default="default", help="Feature(s) to work on (comma-separated)")
    parser.add_argument("file", nargs="*", help="Path(s) to Cargo.toml")
    args = parser.parse_args()

    files = args.file or sys.stdin.readlines()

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

    for f in files:
        f = f.rstrip()
        mds = Metadata.from_file(f)
        if isinstance(mds, list):
            for md in mds:
                process_metadata(md)
        else:
            process_metadata(mds)


if __name__ == "__main__":
    main()
