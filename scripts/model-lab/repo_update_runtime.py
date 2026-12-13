"""Task-specific cached Node/Bash image; historical runtimes stay pinned separately."""
import json

IMAGE = 'sha256:873f586f3794f52281bd039bf02c048a0be08fde619338f9941bad1eb6b34530'


def verify_image(docker):
    rows = json.loads(docker('image', 'inspect', IMAGE))
    if (not isinstance(rows, list) or len(rows) != 1
            or rows[0].get('Id') != IMAGE or rows[0].get('Architecture') != 'amd64'
            or rows[0].get('Os') != 'linux'):
        raise ValueError('Exact cached repository shell runtime identity/platform differs')
    return {'id': IMAGE, 'architecture': 'amd64', 'os': 'linux'}


SCRATCH = '/shell-fixtures'
SCRATCH_OPTIONS = 'rw,exec,nosuid,nodev,size=64m,mode=1777'


def scratch_options():
    return ['--tmpfs', SCRATCH + ':' + SCRATCH_OPTIONS]


def verify_scratch(info):
    if info.get('HostConfig', {}).get('Tmpfs', {}).get(SCRATCH) != SCRATCH_OPTIONS:
        raise ValueError('Repository shell fixture executable scratch profile differs')
