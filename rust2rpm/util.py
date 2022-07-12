import contextlib
import os
import sys
import shlex
import shutil
import subprocess
import requests

DEFAULT_EDITOR = "vi"

@contextlib.contextmanager
def remove_on_error(path):
    try:
        yield
    except: # this is supposed to include ^C
        os.unlink(path)
        raise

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

def detect_editor():
    terminal = os.getenv('TERM')
    terminal_is_dumb = terminal is None or terminal == 'dumb'
    editor = None
    if not terminal_is_dumb:
        editor = os.getenv('VISUAL')
    if editor is None:
        editor = os.getenv('EDITOR')
    if editor is None:
        if terminal_is_dumb:
            raise Exception('Terminal is dumb, but $EDITOR unset')
        editor = DEFAULT_EDITOR
    return editor

def detect_packager():
    # If we're forcing the fallback...
    if os.getenv('RUST2RPM_NO_DETECT_PACKAGER') is not None:
        return None

    # If we're supplying packager identity through an environment variable...
    packager_identity = os.getenv('RUST2RPM_PACKAGER')
    if packager_identity is not None:
        return packager_identity

    # If we're detecting packager identity through rpmdev-packager...
    rpmdev_packager = shutil.which('rpmdev-packager')
    if rpmdev_packager is not None:
        return subprocess.check_output(rpmdev_packager, universal_newlines=True).strip()

    # If we're detecting packager identity through git configuration...
    git = shutil.which('git')
    if git is not None:
        name = subprocess.check_output([git, 'config', 'user.name'], universal_newlines=True).strip()
        email = subprocess.check_output([git, 'config', 'user.email'], universal_newlines=True).strip()
        return f'{name} <{email}>'

    return None
