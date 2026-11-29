"""Твики Windows. Каждое изменение реестра проходит через set_tracked (с бэкапом)."""
import re

from .winutil import (REG_BINARY, REG_DWORD, REG_SZ, apply_mouse_from_registry,
                      reg_get, reg_subkeys, reg_values, run, set_tracked)

GUID_RE = re.compile(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}")
ULTIMATE = "e9a42b02-d5df-448d-aa00-03f14749eb61"
HIGH_PERF = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"

REG_TWEAKS = {
    "game_mode": [
        ("HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled", REG_DWORD, 1),
        ("HKCU", r"Software\Microsoft\GameBar", "AllowAutoGameMode", REG_DWORD, 1),
    ],
    "dvr_off": [
        ("HKCU", r"System\GameConfigStore", "GameDVR_Enabled", REG_DWORD, 0),
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR", "AppCaptureEnabled", REG_DWORD, 0),
    ],
    "hags": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode", REG_DWORD, 2),
    ],
    "priority": [
        ("HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\dota2.exe\PerfOptions",
         "CpuPriorityClass", REG_DWORD, 3),
    ],
    "mouse": [
        ("HKCU", r"Control Panel\Mouse", "MouseSpeed", REG_SZ, "0"),
        ("HKCU", r"Control Panel\Mouse", "MouseThreshold1", REG_SZ, "0"),
        ("HKCU", r"Control Panel\Mouse", "MouseThreshold2", REG_SZ, "0"),
    ],
}


def apply_reg(tweak_id, backup):
    for hive, path, name, typ, val in REG_TWEAKS[tweak_id]:
        set_tracked(backup, hive, path, name, typ, val)
    if tweak_id == "mouse":
        apply_mouse_from_registry()


def gpu_pref(backup, exe):
    set_tracked(backup, "HKCU", r"Software\Microsoft\DirectX\UserGpuPreferences", exe, REG_SZ, "GpuPreference=2;")


def fso_off(backup, exe):
    set_tracked(backup, "HKCU", r"Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers",
                exe, REG_SZ, "~ DISABLEDXMAXIMIZEDWINDOWEDMODE")


def nagle_off(backup):
    base = r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"
    n = 0
    for guid in reg_subkeys("HKLM", base):
        p = base + "\\" + guid
        _, _, dhcp = reg_get("HKLM", p, "DhcpIPAddress")
        _, _, ips = reg_get("HKLM", p, "IPAddress")
        ips = ips if isinstance(ips, list) else []
        active = (dhcp and dhcp != "0.0.0.0") or any(ip and ip != "0.0.0.0" for ip in ips)
        if not active:
            continue
        set_tracked(backup, "HKLM", p, "TcpAckFrequency", REG_DWORD, 1)
        set_tracked(backup, "HKLM", p, "TCPNoDelay", REG_DWORD, 1)
        n += 1
    return n


# ---------- схема питания ----------

def power_plan(backup):
    _, out, _ = run(["powercfg", "/getactivescheme"])
    m = GUID_RE.search(out)
    if m:
        backup.remember("power|original", m.group(0))
    created = backup.get("power|created")
    _, lst, _ = run(["powercfg", "/list"])
    target = None
    if created and created.lower() in lst.lower():
        target = created
    else:
        rc, out, _ = run(["powercfg", "-duplicatescheme", ULTIMATE])
        m = GUID_RE.search(out)
        if rc == 0 and m:
            target = m.group(0)
            backup.set("power|created", target)
    name = "Максимальная производительность (Ultimate)"
    if not target:
        target, name = HIGH_PERF, "Высокая производительность"
    rc, out, err = run(["powercfg", "/setactive", target])
    if rc != 0:
        raise RuntimeError((err or out).strip() or "powercfg вернул ошибку")
    return name


def restore_power(backup):
    orig = backup.get("power|original")
    created = backup.get("power|created")
    if orig:
        run(["powercfg", "/setactive", orig])
    if created and (not orig or created.lower() != orig.lower()):
        run(["powercfg", "/delete", created])
    backup.forget("power|original")
    backup.forget("power|created")


# ---------- автозагрузка (так же, как это делает Диспетчер задач) ----------

RUN_SOURCES = [("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Run"),
               ("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run")]
APPROVED = {"HKCU": r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run",
            "HKLM": r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"}


def list_startup():
    items = []
    for hive, path in RUN_SOURCES:
        for name, val, _ in reg_values(hive, path):
            ok, _, st = reg_get(hive, APPROVED[hive], name)
            disabled = ok and isinstance(st, bytes) and len(st) > 0 and st[0] % 2 == 1
            if not disabled:
                items.append({"hive": hive, "name": name, "cmd": str(val)})
    return items


def disable_startup(backup, item):
    set_tracked(backup, item["hive"], APPROVED[item["hive"]], item["name"], REG_BINARY, bytes([3]) + bytes(11))
