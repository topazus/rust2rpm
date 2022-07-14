import argparse
import ast
import configparser
import contextlib
from datetime import datetime, timezone
import difflib
import functools
import itertools
import glob
import os
import pathlib
import re
import shlex
import shutil
import sys
import tarfile
import tempfile
import subprocess

import requests
import tqdm

from . import cfg, licensing, generator
from .core.metadata import Metadata

DEFAULT_EDITOR = "vi"
XDG_CACHE_HOME = os.getenv("XDG_CACHE_HOME", os.path.expanduser("~/.cache"))
CACHEDIR = os.path.join(XDG_CACHE_HOME, "rust2rpm")
API_URL = "https://crates.io/api/v1/"
DIST_GIT_URL = "https://src.fedoraproject.org/api/0/"
LICENSES = re.compile(r"""
         COPYING(?:[.-].*)?|COPYRIGHT(?:[.-].*)?|
         EULA(?:[.-].*)?|[Ll]icen[cs]e|[Ll]icen[cs]e.*|
         (?:.*[.-])?(?:UN)?LICEN[CS]E(?:[.-].*)?|NOTICE(?:[.-].*)?|
         PATENTS(?:[.-].*)?|
         (?:agpl|l?gpl)[.-].*|CC-BY-.*|
         (?:AGPL|APACHE|BSD|GFDL|GNU|L?GPL|MIT|MPL|OFL)-.*[0-9].*
         """, re.VERBOSE)

# [target.'cfg(not(any(target_os="windows", target_os="macos")))'.dependencies]
# [target."cfg(windows)".dependencies.winapi]
# [target."cfg(target_arch = \"wasm32\")".dev-dependencies.wasm-bindgen-test]

TARGET_DEPENDENCY_LINE = re.compile(r'''
         ^ \[ target\.(?P<cfg>(?P<quote>['"])cfg\(.*\)(?P=quote))
             \.
             (?P<type> dependencies|build-dependencies|dev-dependencies)
             (?:\. (?P<feature>[a-zA-Z0-9_-]+) )?
         \] \s* $
         ''', re.VERBOSE)

def sortify(func):
    """Return a sorted list from a generator"""
    def wrapper(*args, **kwargs):
        return sorted(func(*args, **kwargs))
    return functools.update_wrapper(wrapper, func)

def read_os_release():
    try:
        f = open('/etc/os-release')
    except FileNotFoundError:
        f = open('/usr/lib/os-release')

    for line in f:
        line = line.rstrip()
        if not line or line.startswith('#'):
            continue
        m = re.match(r'([A-Z][A-Z_0-9]+)=(.*)', line)
        if m:
            name, val = m.groups()
            if val and val[0] in '"\'':
                val = ast.literal_eval(val)
            yield name, val

def get_default_target():
    os_release = dict(read_os_release())
    os_id = os_release.get("ID")
    # ID_LIKE is a space-separated list of identifiers like ID
    os_like = os_release.get("ID_LIKE", "").split()

    # Order matters here!
    if "mageia" in (os_id, *os_like):
        return "mageia"
    elif "fedora" in (os_id, *os_like):
        return "fedora"
    elif "suse" in os_like:
        return "opensuse"
    else:
        return "plain"

def detect_editor():
    terminal = os.getenv("TERM")
    terminal_is_dumb = terminal is None or terminal == "dumb"
    editor = None
    if not terminal_is_dumb:
        editor = os.getenv("VISUAL")
    if editor is None:
        editor = os.getenv("EDITOR")
    if editor is None:
        if terminal_is_dumb:
            raise Exception("Terminal is dumb, but EDITOR unset")
        else:
            editor = DEFAULT_EDITOR
    return editor

def detect_packager():
    # If we're forcing the fallback...
    if os.getenv("RUST2RPM_NO_DETECT_PACKAGER") is not None:
        return None

    # If we're supplying packager identity through an environment variable...
    packager_identity = os.getenv("RUST2RPM_PACKAGER")
    if packager_identity is not None:
        return packager_identity

    # If we're detecting packager identity through rpmdev-packager...
    rpmdev_packager = shutil.which("rpmdev-packager")
    if rpmdev_packager is not None:
        return subprocess.check_output(rpmdev_packager, universal_newlines=True).strip()

    # If we're detecting packager identity through git configuration...
    git = shutil.which("git")
    if git is not None:
        name = subprocess.check_output([git, "config", "user.name"], universal_newlines=True).strip()
        email = subprocess.check_output([git, "config", "user.email"], universal_newlines=True).strip()
        return f"{name} <{email}>"

    return None

def file_mtime(path):
    return datetime.fromtimestamp(os.stat(path).st_mtime, timezone.utc).isoformat()

@contextlib.contextmanager
def remove_on_error(path):
    try:
        yield
    except: # this is supposed to include ^C
        os.unlink(path)
        raise

def package_name_suffixed(name, suffix):
    joiner = '_' if suffix and name[-1].isdigit() else ''
    return 'rust-' + name + joiner + (suffix or '')

def local_toml(toml, version):
    if os.path.isdir(toml):
        doc_files = get_doc_files(toml)
        license_files = get_license_files(toml)
        toml = os.path.join(toml, "Cargo.toml")
    else:
        doc_files = []
        license_files = []

    return toml, None, version, doc_files, license_files

def local_crate(crate, version):
    cratename, version = os.path.basename(crate)[:-6].rsplit("-", 1)
    return crate, cratename, version

def query_newest_version(crate):
    url = requests.compat.urljoin(API_URL, f"crates/{crate}/versions")
    req = requests.get(url, headers={"User-Agent": "rust2rpm"})
    req.raise_for_status()
    versions = req.json()["versions"]
    for struct in versions:
        version = struct["num"]
        if struct["yanked"]:
            print(f'Ignoring yanked version {version}')
        elif re.search('alpha|beta|rc|pre', version):
            print(f'Ignoring pre-release version {version}')
        else:
            print(f'Found version {version}')
            return version

    raise ValueError("Couldn't find any release versions. Specify a version explicitly.")

def download(crate, version):
    if version is None:
        # Now we need to get latest version
        version = query_newest_version(crate)

    os.makedirs(CACHEDIR, exist_ok=True)
    cratef_base = f"{crate}-{version}.crate"
    cratef = os.path.join(CACHEDIR, cratef_base)
    if not os.path.isfile(cratef):
        url = requests.compat.urljoin(API_URL, f"crates/{crate}/{version}/download#")
        req = requests.get(url, stream=True, headers={"User-Agent": "rust2rpm"})
        req.raise_for_status()
        total = int(req.headers["Content-Length"])
        with remove_on_error(cratef), open(cratef, "wb") as f:
            for chunk in tqdm.tqdm(req.iter_content(), f"Downloading {cratef_base}".format(cratef_base),
                                   total=total, unit="B", unit_scale=True):
                f.write(chunk)
    return cratef, crate, version

@contextlib.contextmanager
def files_from_crate(cratef, crate, version):
    """Unpacks cratef and returns path to toml file, list of doc files, list of license files"""
    with tempfile.TemporaryDirectory() as tmpdir:
        target_dir = f"{tmpdir}/"
        with tarfile.open(cratef, "r") as archive:
            for n in archive.getnames():
                if not os.path.abspath(os.path.join(target_dir, n)).startswith(target_dir):
                    raise Exception("Unsafe filenames!")
            archive.extractall(target_dir)
        toml = f"{tmpdir}/{crate}-{version}/Cargo.toml"
        if not os.path.isfile(toml):
            raise IOError("crate does not contain Cargo.toml file")
        root_path = f"{tmpdir}/{crate}-{version}"
        doc_files = get_doc_files(root_path)
        license_files = get_license_files(root_path)
        yield toml, doc_files, license_files

def filter_out_features_re(dropped_features):
    # This is a bit simplistic. But it doesn't seem worth the trouble to write
    # a grammar for this. Can be always done later. If we parse this using a
    # grammar, we beget the question how to preserve formatting idiosyncrasies.
    # Regexp replacement makes it trivial to minimize changes.
    match_features = '|'.join(dropped_features)
    match_suffix = f'(?:/[{cfg.IDENT_CHARS[1]}]+)?'

    return re.compile(fr'''(?P<comma> ,)? \s* (?P<quote>['"])
                           ({match_features}) {match_suffix}
                           (?P=quote) \s* (?(comma) |,?) \s*
                      ''', re.VERBOSE)

def drop_foreign_dependencies(lines):
    dropped_lines = 0
    dropped_features = set()
    good_lines = []

    value = True
    for line in lines:
        # print(f'{line=}')
        # [target.'cfg(not(any(target_os="windows", target_os="macos")))'.dependencies]
        if m := TARGET_DEPENDENCY_LINE.match(line):
            expr = m.group('cfg')
            expr = ast.literal_eval(expr)
            # print(f'matched: {expr=}')
            try:
                value = cfg.parse_and_evaluate(expr)
            except (ValueError, cfg.ParseException):
                print(f'Could not evaluate {expr!r}, treating as true')
                value = True

            if not value:
                feature = m.group('feature')
                print(f'Skipping section {line.rstrip()} ({feature=})')
                dropped_features.add(feature)

        elif line.startswith('['):
            # previous section ended, let's keep printing lines again
            value = True

        # print(f'→ {value}')

        if value:
            good_lines += [line]
        else:
            dropped_lines += 1

    if not dropped_lines:
        # nothing to do, let's bail out
        return None

    good_lines2 = []
    in_features = False
    filt = filter_out_features_re(dropped_features)
    for line in good_lines:
        if line.rstrip() == '[features]':
            in_features = True
        elif line.startswith('['):
            in_features = False
        elif in_features:
            line = re.sub(filt, '', line)
            if not line:
                continue

        good_lines2 += [line]

    return good_lines2


def make_diff(path, lines1, mtime1, lines2, mtime2):
    relpath = "/".join(path.split("/")[-2:])
    return list(difflib.unified_diff(lines1, lines2,
                                     fromfile=path, tofile=path,
                                     fromfiledate=mtime1, tofiledate=mtime2))


def make_patches(args, toml):
    """Returns up to two patches (automatic and manual).

    For the manual patch, an editor is spawned on toml and a diff is
    made after the editor returns.
    """
    mtime_before = file_mtime(toml)
    toml_before = open(toml).readlines()

    diff1 = diff2 = None

    # We always do the automatic part before asking the user for more edits.
    if toml_after := args.patch_foreign and drop_foreign_dependencies(toml_before):
        diff1 = make_diff(toml,
                          toml_before, mtime_before,
                          toml_after, mtime_before)
    else:
        toml_after = toml_before

    if args.patch:
        with tempfile.NamedTemporaryFile("w+t", dir=os.path.dirname(toml),
                                         prefix="Cargo.", suffix=".toml") as tmpfile:
            tmpfile.writelines(toml_after)
            tmpfile.flush()

            editor = detect_editor()
            subprocess.check_call([editor, tmpfile.name])

            mtime_after2 = file_mtime(tmpfile.name)
            toml_after2 = open(tmpfile.name).readlines()

            diff2 = make_diff(toml,
                              toml_after, mtime_before,
                              toml_after2, mtime_after2)

    return diff1, diff2

def _is_path(path):
    return "/" in path or path in {".", ".."}

@sortify
def get_license_files(path):
    """Heuristic match on file names to detect license files"""
    exclude = { "vendor", "example", "examples", "_example", "_examples",
                "testdata", "_testdata", ".github", "tests", "test" }
    for root, dirs, files in os.walk(path, topdown=True):
        dirs[:] = [d for d in dirs if d not in exclude]
        for f in files:
            if LICENSES.match(f):
                yield os.path.relpath(os.path.join(root, f), path)

@sortify
def get_doc_files(path):
    """Heuristic match on file names to detect documentation files"""
    plus = re.compile(r"""
        .*\.(?:md|markdown|mdown|mkdn|rst|txt)|AUTHORS|
        AUTHORS[.-].*|CONTRIBUTORS|CONTRIBUTORS[.-].*|README|
        README[.-].*|CHANGELOG|CHANGELOG[.-].*|TODO|TODO[.-].*
        """,
        re.IGNORECASE | re.VERBOSE)
    minus = re.compile(r"CMakeLists\.txt|.*\.tpl|.*\.in")

    for root, dirs, files in os.walk(path, topdown=True):
        dirs[:] = []
        for f in files:
            if plus.fullmatch(f) and not LICENSES.fullmatch(f) and not minus.fullmatch(f):
                yield os.path.relpath(os.path.join(root, f), path)

def get_package_info(package):
    """Download information about package from dist-git.

    Returns JSON with package metadata, or None if the package is
    unnkown or the spec file is not present.

    >>> rust2rpm.__main__.get_package_info('rust-alacritty')
    {...
    'name': 'rust-alacritty',
    'namespace': 'rpms',
    ...}
    """

    url = requests.compat.urljoin(DIST_GIT_URL, f"rpms/{package}")
    req = requests.get(url, headers={"User-Agent": "rust2rpm"})
    json = req.json()
    if 'name' not in json:
        return None

    # E.g. https://src.fedoraproject.org/rpms/rust-tiny_http0.6/blob/rawhide/f/rust-tiny_http0.6.spec
    full_url = json['full_url']
    spec_url = requests.compat.urljoin(full_url, f'blob/rawhide/f/rust-{package}.spec')
    req = requests.head(spec_url, headers={"User-Agent": "rust2rpm"})

    if not req.ok:
        # The repo exists, but doesn't have the spec file. We most
        # likely want to create a spec file to add to that repo.
        return None

    return json

def make_diff_metadata(args, crate, version):
    if _is_path(crate):
        # Only things that look like a paths are considered local arguments
        if crate.endswith(".crate"):
            cratef, crate, version = local_crate(crate, version)
        else:
            if args.store_crate:
                raise ValueError("--store-crate can only be used for a crate")

            toml, crate, version, doc_files, license_files = local_toml(crate, version)
            diffs = make_patches(args, toml)
            metadata = Metadata.from_file(toml)
            if len(metadata) > 1:
                print(f"Warning: multiple metadata for {toml}")
            metadata = metadata[0]
            return metadata.name, diffs, metadata, doc_files, license_files
    else:
        cratef, crate, version = download(crate, version)

    with files_from_crate(cratef, crate, version) as (toml, doc_files, license_files):
        if not license_files:
            print(f"Warning: no license files detected in {crate}")

        diffs = make_patches(args, toml)
        metadata = Metadata.from_file(toml)
        if len(metadata) > 1:
            print(f"Warning: multiple metadata for {toml}, ignoring everything except the first")
        metadata = metadata[0]
    if args.store_crate:
        shutil.copy2(cratef, os.path.join(os.getcwd(), f"{metadata.name}-{version}.crate"))
    return crate, diffs, metadata, doc_files, license_files


def detect_rpmautospec(default_target, spec_file):
    """Guess whether %autorelease+%autochangelog should be used

    Returns False if we're not on Fedora or if the spec file exists and
    wasn't using rpmautospec already.
    """

    # We default to on only for selected distros for now…
    if default_target not in {"fedora"}:
        return False

    try:
        text = spec_file.read_text()
    except FileNotFoundError:
        # A new file, let's try the new thing.
        return True

    # We are redoing an existing spec file. Figure out if it had
    # %autochangelog enabled before.
    autochangelog_re = r"^\s*%(?:autochangelog|\{\??autochangelog\})\b"
    return any(re.match(autochangelog_re, line) for line in text.splitlines())


def guess_crate_name():
    """Guess crate name from directory name and/or spec file name

    If a spec file is present, we use the %crate variable. This is the best
    option. But if we're in a new directory, and don't have a spec file yet,
    let's assume that this is a dist-git directory and extract the crate name.
    For compat packages, the directory name will contain a version suffix,
    but a compat package would almost always be created from an existing
    dist-git directory, hence there'd be a spec file, so we can ignore this.
    """
    specs = glob.glob('*.spec')
    if len(specs) > 1:
        print('Multiple spec files found, cannot guess crate name')
        return None
    if len(specs) == 1:
        crate = None
        for line in open(specs[0]):
            if m := re.match(r'^%(?:global|define)\s+crate\s+(\S+)\s+', line):
                if crate:
                    print(f'{specs[0]}: Found duplicated %crate define, cannot guess crate name')
                    return None
                crate = m.group(1)
                if '%' in crate:
                    print(f'{specs[0]}: Crate name appears to use a macro, and evaluation is not implemented')
                    return None
        if crate:
            print(f'{specs[0]}: Found crate name {crate!r}')
        else:
            print(f'{specs[0]}: %crate define not found, cannot guess crate name')
        return crate

    dirname = os.path.basename(os.getcwd())
    if m := re.match('^rust-([a-z+0-9_-]+)$', dirname):
        print(f'Using crate name {m.group(1)!r} based on the directory name')
        return m.group(1)

    return None

@contextlib.contextmanager
def exit_on_common_errors():
    """Suppress tracebacks on common "expected" exceptions"""
    try:
        yield
    except requests.exceptions.HTTPError as e:
        sys.exit(f'Failed to download metadata: {e}')
    except subprocess.CalledProcessError as e:
        cmd = shlex.join(e.cmd)
        sys.exit(f'Subcommand failed with code {e.returncode}: {cmd}')
    except FileNotFoundError as e:
        sys.exit(str(e))

def get_parser():
    default_target = get_default_target()

    parser = argparse.ArgumentParser("rust2rpm",
                                     formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--show-license-map", action="store_true",
                        help="Print license mappings and exit")
    parser.add_argument("--translate-license", action="store_true",
                        help="Print mapping for specified license and exit")
    parser.add_argument("--no-auto-changelog-entry", action="store_false",
                        default=True, dest="auto_changelog_entry",
                        help="Do not generate a changelog entry")
    parser.add_argument("--no-existence-check", action="store_false",
                        default=True, dest="existence_check",
                        help="Do not check whether the package already exists in dist-git")
    parser.add_argument("-", "--stdout", action="store_true",
                        help="Print spec and patches into stdout")
    parser.add_argument("-t", "--target", action="store",
                        choices=("plain", "fedora", "mageia", "opensuse"), default=default_target,
                        help="Distribution target")
    parser.add_argument("--no-patch-foreign", action="store_false",
                        default=True, dest="patch_foreign",
                        help="Do not automatically drop foreign dependencies in Cargo.toml")
    parser.add_argument("-p", "--patch", action="store_true",
                        help="Do manual patching of Cargo.toml")
    parser.add_argument("-s", "--store-crate", action="store_true",
                        help="Store crate in current directory")
    parser.add_argument("-a", "--rpmautospec", action="store_true",
                        default=None,
                        help="Use autorelease and autochangelog features")
    parser.add_argument("--no-rpmautospec", action="store_false",
                        dest="rpmautospec",
                        help="Do not use rpmautospec")
    parser.add_argument("--relative-license-paths", action="store_true",
                        help="Put all license files in main license directory")
    parser.add_argument("--all-features", action="store_true",
                        help="Activate all available features")
    parser.add_argument("--dynamic-buildrequires", action="store_true",
                        default=None,
                        help="Use dynamic BuildRequires feature")
    parser.add_argument("--no-dynamic-buildrequires", action="store_false",
                        dest="dynamic_buildrequires",
                        help="Do not use dynamic BuildRequires feature")
    parser.add_argument("--suffix", action="store",
                        help="Package suffix")
    parser.add_argument("crate", help="crates.io name\n"
                                      "path/to/local.crate\n"
                                      "path/to/project/",
                        nargs="?")
    parser.add_argument("version", nargs="?", help="crates.io version")

    return parser


@exit_on_common_errors()
def main():
    parser = get_parser()
    args = parser.parse_args()

    if args.show_license_map:
        licensing.dump_sdpx_to_fedora_map(sys.stdout)
        return

    if args.translate_license:
        license, comments = licensing.translate_license(args.target, args.crate)
        if comments:
            print(comments)
        print(license)
        return

    if args.crate is None:
        args.crate = guess_crate_name()
        if args.crate is None:
            parser.error("crate/path argument missing and autodetection failed")

    crate, diffs, metadata, doc_files, license_files = make_diff_metadata(args, args.crate, args.version)

    pkg_name = package_name_suffixed(metadata.name, args.suffix)

    patch_files = (f"{metadata.name}-automatic.diff" if diffs[0] else None,
                   f"{metadata.name}-manual.diff" if diffs[1] else None)

    spec_file = pathlib.Path(f"{pkg_name}.spec")

    if args.target in {"fedora"} and args.existence_check and not os.path.exists(spec_file):
        # No specfile, so this is probably a new package
        package_info = get_package_info(pkg_name)

        if package_info:
            if args.suffix:
                print(f"Versions {args.suffix}.* of the crate '{metadata.name}' are already")
                print(f"packaged for Fedora: {package_info['full_url']}")

            else:
                print(f"Crate '{metadata.name}' is already packaged for Fedora:")
                print(f"{package_info['full_url']}")

            print("Re-run with --no-existence-check if you still want to start from scratch.")
            sys.exit(1)

    if args.rpmautospec is None:
        args.rpmautospec = detect_rpmautospec(args.target, spec_file)

    if args.dynamic_buildrequires is None:
        args.dynamic_buildrequires = args.target == "fedora"

    packager_identity = detect_packager()

    conf = configparser.ConfigParser(interpolation=configparser.ExtendedInterpolation())
    confs = conf.read([".rust2rpm.conf", "_rust2rpm.conf", "rust2rpm.conf"])

    # clean up configuration files with deprecated names
    if len(confs) > 1:
        print("WARNING: More than one *rust2rpm.conf file is present in this directory.")
        print("         Ensure that there is only one, and that it has the correct contents.")
        sys.exit(1)

    if ".rust2rpm.conf" in confs and "rust2rpm.conf" not in confs:
        os.rename(".rust2rpm.conf", "rust2rpm.conf")
        print("Renamed deprecated, hidden .rust2rpm.conf file to rust2rpm.conf.")

    if "_rust2rpm.conf" in confs and "rust2rpm.conf" not in confs:
        os.rename("_rust2rpm.conf", "rust2rpm.conf")
        print("Renamed deprecated _rust2rpm.conf file to rust2rpm.conf.")

    if args.target not in conf:
        conf.add_section(args.target)

    conf_all_features = conf[args.target].getboolean("all-features")
    if conf_all_features is False and args.all_features:
        print("WARNING: Conflicting settings for enabling all features: The setting is \"false\"")
        print("         in rust2rpm.conf but it was enabled with the \"--all-features\" CLI flag.")

    spec_contents = generator.spec_file_render(
        args = args,
        pkg_name = pkg_name,
        crate = crate,
        metadata = metadata,
        patch_file_automatic=patch_files[0],
        patch_file_manual=patch_files[1],
        packager_identity = packager_identity,
        doc_files = doc_files,
        license_files = license_files,
        distconf = conf[args.target],
        all_features = conf_all_features or args.all_features,
    )

    if args.stdout:
        print(f"# {spec_file}")
        print(spec_contents)
        for fname, diff in zip(patch_files, diffs):
            if fname:
                print(f"# {fname}")
                print("".join(diff), end="")
    else:
        with open(spec_file, "w") as fobj:
            fobj.write(spec_contents)
            fobj.write("\n")
        print(f'Wrote {fobj.name}')
        for fname, diff in zip(patch_files, diffs):
            if fname:
                with open(fname, "w") as fobj:
                    fobj.writelines(diff)
                print(f'Wrote {fobj.name}')

if __name__ == "__main__":
    main()
