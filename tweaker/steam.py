"""Поиск Steam, Dota 2 и работа с параметрами запуска (localconfig.vdf)."""
import glob
import os

from . import vdf
from .winutil import reg_get

DOTA_APPID = "570"
APP_PATH = ["UserLocalConfigStore", "Software", "Valve", "Steam", "apps", DOTA_APPID]
RENDERER_FLAGS = {"-vulkan", "-dx11", "-dx12", "-gl"}


def read_text(p):
    with open(p, encoding="utf-8", errors="surrogateescape") as f:
        return f.read()


def write_text(p, text):
    tmp = p + ".dtw_tmp"
    with open(tmp, "w", encoding="utf-8", errors="surrogateescape", newline="\n") as f:
        f.write(text)
    os.replace(tmp, p)


def find_steam():
    cands = []
    ok, _, v = reg_get("HKCU", r"Software\Valve\Steam", "SteamPath")
    if ok and v:
        cands.append(v)
    ok, _, v = reg_get("HKLM", r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath")
    if ok and v:
        cands.append(v)
    cands += [r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"]
    for c in cands:
        c = os.path.normpath(c)
        if os.path.isdir(os.path.join(c, "steamapps")):
            return c
    return None


def library_folders(steam):
    libs = [steam]
    p = os.path.join(steam, "steamapps", "libraryfolders.vdf")
    try:
        root = vdf.loads(read_text(p))
        lf = vdf.get(root, "libraryfolders") or []
        for k, v in lf:
            if isinstance(v, list):
                lp = vdf.get(v, "path")
            elif k.isdigit():
                lp = v
            else:
                lp = None
            if lp:
                libs.append(os.path.normpath(lp))
    except (OSError, ValueError):
        pass
    seen, out = set(), []
    for l in libs:
        key = os.path.normcase(l)
        if key not in seen:
            seen.add(key)
            out.append(l)
    return out


def find_dota(steam):
    if not steam:
        return None
    for lib in library_folders(steam):
        d = os.path.join(lib, "steamapps", "common", "dota 2 beta")
        if os.path.isfile(os.path.join(d, "game", "bin", "win64", "dota2.exe")):
            return d
    return None


def localconfigs(steam):
    if not steam:
        return []
    return glob.glob(os.path.join(steam, "userdata", "*", "config", "localconfig.vdf"))


def merge_launch_options(existing, add, remove=()):
    """Добавить флаги, убрав их старые копии и конфликтующие флаги."""
    rm = {r.lower() for r in remove} | {a.split()[0].lower() for a in add}
    toks = (existing or "").split()
    out, i = [], 0
    while i < len(toks):
        t = toks[i]
        if t.lower() in rm:
            if t.lower() == "-map" and i + 1 < len(toks) and not toks[i + 1].startswith(("-", "+")):
                i += 1
            i += 1
            continue
        out.append(t)
        i += 1
    out += add
    return " ".join(out)


def apply_launch(cfg_path, add, remove, backup):
    root = vdf.loads(read_text(cfg_path))
    node = vdf.path(root, APP_PATH, create=True)
    orig = vdf.get(node, "LaunchOptions")
    orig = orig if isinstance(orig, str) else None
    backup.remember(f"launch|{cfg_path}", {"path": cfg_path, "value": orig})
    new = merge_launch_options(orig or "", add, remove)
    vdf.set(node, "LaunchOptions", new)
    backup.safety_copy(cfg_path, "localconfig")
    write_text(cfg_path, vdf.dumps(root))
    return new


def restore_launch(entry):
    p = entry["path"]
    if not os.path.exists(p):
        return
    root = vdf.loads(read_text(p))
    node = vdf.path(root, APP_PATH, create=True)
    if entry["value"] is None:
        vdf.delete(node, "LaunchOptions")
    else:
        vdf.set(node, "LaunchOptions", entry["value"])
    write_text(p, vdf.dumps(root))
