import os
import pwd
import stat
import sys


DEFAULT_DATA_DIR = "/data"
DEFAULT_RUN_USER = "submanager"


def prepare_data_dir(path: str, uid: int, gid: int) -> None:
    os.makedirs(path, exist_ok=True)
    for target in _walk_paths(path):
        _chown_if_needed(target, uid, gid)
        _ensure_owner_write_access(target)


def drop_privileges(user: str, uid: int, gid: int) -> None:
    os.initgroups(user, gid)
    os.setgid(gid)
    os.setuid(uid)


def main(argv: list[str]) -> int:
    if not argv:
        print("docker_entrypoint.py: no command supplied", file=sys.stderr)
        return 2

    run_user = os.environ.get("SUBMANAGER_RUN_USER", DEFAULT_RUN_USER)
    data_dir = os.environ.get("SUBMANAGER_DATA_DIR", DEFAULT_DATA_DIR)

    if os.geteuid() == 0:
        user_info = pwd.getpwnam(run_user)
        try:
            prepare_data_dir(data_dir, user_info.pw_uid, user_info.pw_gid)
        except OSError as exc:
            print(
                f"docker_entrypoint.py: failed to prepare {data_dir}: {exc}",
                file=sys.stderr,
            )
            return 1
        drop_privileges(run_user, user_info.pw_uid, user_info.pw_gid)

    os.execvp(argv[0], argv)
    return 127


def _walk_paths(path: str):
    yield path
    for current_dir, dirs, files in os.walk(path):
        for name in dirs:
            yield os.path.join(current_dir, name)
        for name in files:
            yield os.path.join(current_dir, name)


def _ensure_owner_write_access(path: str) -> None:
    current_mode = stat.S_IMODE(os.stat(path).st_mode)
    owner_bits = stat.S_IRUSR | stat.S_IWUSR
    if os.path.isdir(path):
        owner_bits |= stat.S_IXUSR
    desired_mode = current_mode | owner_bits
    if desired_mode != current_mode:
        os.chmod(path, desired_mode)


def _chown_if_needed(path: str, uid: int, gid: int) -> None:
    current = os.stat(path)
    if current.st_uid != uid or current.st_gid != gid:
        os.chown(path, uid, gid)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
