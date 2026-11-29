"""Профиль NVIDIA для dota2.exe через NVIDIA Profile Inspector (.nip импорт).

Сам драйвер мы не трогаем: генерируем .nip и отдаём его Profile Inspector'у.
Откат — кнопка «Восстановить» для профиля Dota 2 в Панели управления NVIDIA.
"""
import os
import sys

from .winutil import run

# id твика: (ID настройки драйвера, значение, описание)
SETTINGS = {
    "nv_power": (0x1057EB71, 1, "Управление электропитанием → предпочтителен режим макс. производительности"),
    "nv_latency": (0x007BA09E, 1, "Режим низкой задержки → Вкл (1 заранее подготовленный кадр)"),
    "nv_vsync": (0x00A879CF, 0x08416747, "Вертикальная синхронизация → Выкл"),
    "nv_threaded": (0x20C1221E, 1, "Потоковая оптимизация → Вкл"),
    "nv_texture": (0x00CE2691, 20, "Фильтрация текстур (качество) → Высокая производительность"),
}
PI_NAME = "nvidiaProfileInspector.exe"


def has_nvidia():
    windir = os.environ.get("WINDIR", r"C:\Windows")
    return os.path.exists(os.path.join(windir, "System32", "nvapi64.dll"))


def build_nip(ids, exe_name="dota2.exe"):
    rows = []
    for i in ids:
        sid, val, _ = SETTINGS[i]
        rows.append(
            "      <ProfileSetting>\n"
            "        <SettingNameInfo> </SettingNameInfo>\n"
            f"        <SettingID>{sid}</SettingID>\n"
            f"        <SettingValue>{val}</SettingValue>\n"
            "        <ValueType>Dword</ValueType>\n"
            "      </ProfileSetting>")
    return (
        '<?xml version="1.0" encoding="utf-16"?>\n'
        '<ArrayOfProfile>\n  <Profile>\n'
        '    <ProfileName>Dota 2</ProfileName>\n'
        f'    <Executeables>\n      <string>{exe_name}</string>\n    </Executeables>\n'
        '    <Settings>\n' + "\n".join(rows) + '\n    </Settings>\n'
        '  </Profile>\n</ArrayOfProfile>\n')


def find_profile_inspector(hint=None):
    cands = []
    if hint:
        cands.append(hint)
    base = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(sys.argv[0]))
    cands += [os.path.join(base, PI_NAME), os.path.join(os.getcwd(), PI_NAME)]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def apply(ids, out_dir, pi_hint, log):
    os.makedirs(out_dir, exist_ok=True)
    nip = os.path.join(out_dir, "dota2_tweaks.nip")
    with open(nip, "w", encoding="utf-16") as f:
        f.write(build_nip(ids))
    for i in ids:
        log("  • " + SETTINGS[i][2])
    pi = find_profile_inspector(pi_hint)
    if not pi:
        log(f"  Profile Inspector не найден. Файл профиля сохранён: {nip}")
        log("  Скачай nvidiaProfileInspector (github.com/Orbmu2k/nvidiaProfileInspector), "
            "положи рядом с программой или укажи путь и нажми «Применить» ещё раз.")
        return False
    rc, out, err = run([pi, "-silentImport", nip], timeout=60)
    if rc != 0:
        log(f"  Profile Inspector вернул код {rc}. Импортируй вручную: Import → {nip}")
        return False
    return True
