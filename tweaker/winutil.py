"""Обёртки над Windows: реестр, процессы, права администратора."""
import os
import subprocess
import sys

IS_WIN = os.name == "nt"
if IS_WIN:
    import ctypes
    import winreg

REG_SZ, REG_BINARY, REG_DWORD = 1, 3, 4
NO_WINDOW = 0x08000000


# ---------- процессы ----------

def _decode(b):
    for enc in ("utf-8", "cp866", "cp1251"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("utf-8", "replace")


def run(args, timeout=60):
    kw = {"creationflags": NO_WINDOW} if IS_WIN else {}
    p = subprocess.run(args, capture_output=True, timeout=timeout, **kw)
    return p.returncode, _decode(p.stdout), _decode(p.stderr)


def process_running(name):
    if not IS_WIN:
        return False
    try:
        _, out, _ = run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/NH", "/FO", "CSV"])
    except Exception:
        return False
    return f'"{name.lower()}"' in out.lower()


# ---------- права ----------

def is_admin():
    if not IS_WIN:
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin():
    if getattr(sys, "frozen", False):
        exe, args = sys.executable, sys.argv[1:]
    else:
        exe, args = sys.executable, sys.argv
    params = " ".join(f'"{a}"' for a in args + ["--no-elevate"])
    r = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
    return r > 32


# ---------- реестр ----------

def _hive(h):
    return {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}[h]


def _flags(access):
    return access | winreg.KEY_WOW64_64KEY


def reg_get(hive, path, name):
    if not IS_WIN:
        return False, None, None
    try:
        with winreg.OpenKey(_hive(hive), path, 0, _flags(winreg.KEY_READ)) as k:
            v, t = winreg.QueryValueEx(k, name)
            return True, t, v
    except OSError:
        return False, None, None


def reg_set(hive, path, name, typ, value):
    with winreg.CreateKeyEx(_hive(hive), path, 0, _flags(winreg.KEY_SET_VALUE)) as k:
        winreg.SetValueEx(k, name, 0, typ, value)


def reg_delete(hive, path, name):
    try:
        with winreg.OpenKey(_hive(hive), path, 0, _flags(winreg.KEY_SET_VALUE)) as k:
            winreg.DeleteValue(k, name)
    except FileNotFoundError:
        pass


def reg_values(hive, path):
    out = []
    if not IS_WIN:
        return out
    try:
        with winreg.OpenKey(_hive(hive), path, 0, _flags(winreg.KEY_READ)) as k:
            i = 0
            while True:
                try:
                    name, val, typ = winreg.EnumValue(k, i)
                except OSError:
                    break
                out.append((name, val, typ))
                i += 1
    except OSError:
        pass
    return out


def reg_subkeys(hive, path):
    out = []
    if not IS_WIN:
        return out
    try:
        with winreg.OpenKey(_hive(hive), path, 0, _flags(winreg.KEY_READ)) as k:
            i = 0
            while True:
                try:
                    out.append(winreg.EnumKey(k, i))
                except OSError:
                    break
                i += 1
    except OSError:
        pass
    return out


def _ser(v):
    return {"hex": v.hex()} if isinstance(v, bytes) else v


def _deser(v):
    return bytes.fromhex(v["hex"]) if isinstance(v, dict) and "hex" in v else v


def set_tracked(backup, hive, path, name, typ, value):
    """Записать значение, предварительно запомнив исходное."""
    key = f"reg|{hive}|{path}|{name}"
    if key not in backup:
        ok, t, v = reg_get(hive, path, name)
        backup.remember(key, {"hive": hive, "path": path, "name": name,
                              "exists": ok, "type": t, "value": _ser(v)})
    reg_set(hive, path, name, typ, value)


def restore_tracked(entry):
    if entry["exists"]:
        reg_set(entry["hive"], entry["path"], entry["name"], entry["type"], _deser(entry["value"]))
    else:
        reg_delete(entry["hive"], entry["path"], entry["name"])


# ---------- разное ----------

def refresh_rate():
    if not IS_WIN:
        return 60
    try:
        user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
        hdc = user32.GetDC(0)
        hz = gdi32.GetDeviceCaps(hdc, 116)  # VREFRESH
        user32.ReleaseDC(0, hdc)
        return hz if hz > 1 else 60
    except Exception:
        return 60


def apply_mouse_from_registry():
    """Применить настройки ускорения мыши из реестра без перезахода в систему."""
    vals = []
    for name in ("MouseThreshold1", "MouseThreshold2", "MouseSpeed"):
        ok, _, v = reg_get("HKCU", r"Control Panel\Mouse", name)
        try:
            vals.append(int(v) if ok else 0)
        except (TypeError, ValueError):
            vals.append(0)
    arr = (ctypes.c_int * 3)(*vals)
    ctypes.windll.user32.SystemParametersInfoW(0x0004, 0, arr, 0x01 | 0x02)


def gpu_name():
    if not IS_WIN:
        return ""
    try:
        _, out, _ = run(["powershell", "-NoProfile", "-Command",
                         "(Get-CimInstance Win32_VideoController).Name"], timeout=20)
        names = [l.strip() for l in out.splitlines() if l.strip()]
        nv = [n for n in names if "nvidia" in n.lower()]
        return (nv or names or [""])[0]
    except Exception:
        return ""
