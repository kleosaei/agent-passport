"""File I/O helpers: encoding-tolerant reads, atomic writes, snapshots and profiles."""
import datetime
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

from .i18n import t

_PROFILE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


def read_text_file(path, lang="en"):
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "big5"):
        try:
            return raw.decode(enc), None
        except UnicodeDecodeError:
            continue
    return None, t(lang, "err.decode", path=path)


def load_passport_file(path, lang="en"):
    """Return (data, error_message). Never raises for missing/bad files."""
    try:
        text, err = read_text_file(path, lang)
    except FileNotFoundError:
        return None, t(lang, "err.not_found", path=path)
    except OSError as exc:
        return None, t(lang, "err.not_found", path=str(exc))
    if err:
        return None, err
    try:
        return json.loads(text), None
    except json.JSONDecodeError as exc:
        return None, t(lang, "err.bad_json", path=path, msg=exc)


def save_json(path, data):
    """Atomic JSON write (temp file in the same directory + os.replace)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# --- snapshots --------------------------------------------------------------

def snapshot_dir(path):
    p = Path(path)
    return p.with_name(p.name + ".snapshots")


def take_snapshot(path):
    """Copy the current file bytes into <file>.snapshots/<timestamp>.json."""
    p = Path(path)
    if not p.is_file():
        return None
    directory = snapshot_dir(p)
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    dest = directory / f"{stamp}.json"
    shutil.copyfile(p, dest)
    return dest


def list_snapshots(path):
    directory = snapshot_dir(path)
    if not directory.is_dir():
        return []
    return sorted((x for x in directory.iterdir() if x.is_file()), key=lambda x: x.name)


def restore_snapshot(path, which):
    """Restore ``path`` from a snapshot name (or 'latest').

    The current content is snapshotted first so the restore itself can be
    undone. Returns the restored snapshot path, or None when not found.
    """
    snaps = list_snapshots(path)
    if not snaps:
        return None
    chosen = snaps[-1] if which in ("latest", "") else None
    if chosen is None:
        for snap in snaps:
            if snap.name == which or snap.stem == which:
                chosen = snap
                break
    if chosen is None:
        return None
    data = chosen.read_bytes()
    if Path(path).is_file():
        take_snapshot(path)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path) + ".restore.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)
    return chosen


# --- profiles ---------------------------------------------------------------

def passport_home():
    env = os.environ.get("AGENT_PASSPORT_HOME")
    return Path(env) if env else Path.home() / ".agent-passport"


def profiles_dir():
    return passport_home() / "profiles"


def valid_profile_name(name):
    return bool(_PROFILE_NAME_RE.match(name or ""))


def profile_path(name):
    return profiles_dir() / f"{name}.passport.json"


def current_profile():
    marker = passport_home() / "current"
    try:
        name = marker.read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    return name if valid_profile_name(name) else ""


def set_current_profile(name):
    home = passport_home()
    home.mkdir(parents=True, exist_ok=True)
    (home / "current").write_text(name + "\n", encoding="utf-8")


def resolve_target(file_arg):
    """Explicit path > active profile > ./passport.json."""
    if file_arg:
        return Path(file_arg)
    name = current_profile()
    if name:
        return profile_path(name)
    return Path("passport.json")
