"""Применение и откат твиков."""
import os
import shutil

from . import game, nvidia, steam, windows_tweaks as wt
from .backup import Backup
from .catalog import BY_ID
from .steam import read_text, write_text
from .winutil import IS_WIN, apply_mouse_from_registry, is_admin, process_running, restore_tracked


class Context:
    def __init__(self, log):
        self.log = log
        self.backup = Backup()
        self.steam = steam.find_steam()
        self.dota = steam.find_dota(self.steam)
        self.admin = is_admin()

    @property
    def dota_exe(self):
        return os.path.join(self.dota, "game", "bin", "win64", "dota2.exe") if self.dota else None

    @property
    def cfg_dir(self):
        return os.path.join(self.dota, "game", "dota", "cfg") if self.dota else None


def _step(ctx, title, fn):
    try:
        res = fn()
        ctx.log(f"✔ {title}" + (f": {res}" if isinstance(res, str) and res else ""))
        return True
    except PermissionError:
        ctx.log(f"✖ {title}: нет прав (запусти программу от администратора)")
    except Exception as e:  # noqa: BLE001
        ctx.log(f"✖ {title}: {e}")
    return False


def apply(ctx, sel):
    """sel: ids, fps_max, video_level, renderer, startup (список), pi_path."""
    ids = set(sel["ids"])
    log = ctx.log
    groups = {BY_ID[i].group for i in ids}
    want_game = "game" in groups or sel["video_level"] != "none"
    want_launch = "launch" in groups or sel["renderer"] != "keep"

    if (want_game or want_launch or {"gpu_pref", "fso_off"} & ids) and not ctx.dota:
        log("⚠ Dota 2 не найдена — твики игры и запуска пропущены.")
        want_game = want_launch = False
        ids -= {"gpu_pref", "fso_off"}
    if want_game and process_running("dota2.exe"):
        log("✖ Закрой Dota 2 — при выходе она перезапишет конфиги. Ничего не изменено.")
        return False
    if want_launch and process_running("steam.exe"):
        log("✖ Закрой Steam полностью (трей → Выход) — иначе он затрёт параметры запуска. Ничего не изменено.")
        return False
    if not ctx.admin:
        skipped = [i for i in ids if BY_ID[i].admin]
        for i in skipped:
            log(f"⚠ Пропущено (нужен админ): {BY_ID[i].title}")
        ids -= set(skipped)

    ok = True
    if want_game:
        log("— Игра —")
        lines = []
        if "fps_cap" in ids:
            lines.append(f"fps_max {int(sel['fps_max'])}")
        if "fps_ui" in ids:
            lines.append("fps_max_ui 60")
        if "embers" in ids:
            lines.append("dota_embers 0")
        if "showfps" in ids:
            lines.append("cl_showfps 1")
        if lines:
            def do_autoexec():
                p = os.path.join(ctx.cfg_dir, "autoexec.cfg")
                os.makedirs(ctx.cfg_dir, exist_ok=True)
                ctx.backup.backup_file(p)
                old = read_text(p) if os.path.exists(p) else ""
                write_text(p, game.merge_autoexec(old, lines))
                return ", ".join(lines)
            ok &= _step(ctx, "autoexec.cfg", do_autoexec)

        if sel["video_level"] != "none":
            def do_video():
                p = os.path.join(ctx.cfg_dir, "video.txt")
                if not os.path.exists(p):
                    return "video.txt нет — запусти Доту хотя бы раз и повтори"
                ctx.backup.backup_file(p)
                text, changed = game.tune_video(read_text(p), game.VIDEO_PRESETS[sel["video_level"]])
                write_text(p, text)
                return f"изменено настроек: {len(changed)}"
            ok &= _step(ctx, "Графика (video.txt)", do_video)

    if want_launch:
        log("— Параметры запуска —")
        add, remove = [], set()
        for tid, flag in (("novid", "-novid"), ("high", "-high"), ("map_dota", "-map dota"), ("console", "-console")):
            if tid in ids:
                add.append(flag)
        if sel["renderer"] != "keep":
            remove |= steam.RENDERER_FLAGS
            add.append("-" + sel["renderer"])
        cfgs = steam.localconfigs(ctx.steam)
        if not cfgs:
            log("⚠ Не найден localconfig.vdf — зайди в Steam хотя бы раз.")
        for p in cfgs:
            uid = os.path.basename(os.path.dirname(os.path.dirname(p)))
            ok &= _step(ctx, f"Steam-аккаунт {uid}", lambda p=p: steam.apply_launch(p, add, remove, ctx.backup))

    win_ids = [i for i in ids if BY_ID[i].group == "windows"]
    if win_ids:
        log("— Windows —")
    for i in win_ids:
        t = BY_ID[i]
        if i == "power":
            fn = lambda: wt.power_plan(ctx.backup)
        elif i == "gpu_pref":
            fn = lambda: wt.gpu_pref(ctx.backup, ctx.dota_exe)
        elif i == "fso_off":
            fn = lambda: wt.fso_off(ctx.backup, ctx.dota_exe)
        elif i == "nagle":
            fn = lambda: f"сетевых адаптеров: {wt.nagle_off(ctx.backup)}"
        else:
            fn = lambda i=i: wt.apply_reg(i, ctx.backup)
        ok &= _step(ctx, t.title + (" (после перезагрузки)" if t.reboot else ""), fn)

    if sel.get("startup"):
        log("— Автозагрузка —")
        for item in sel["startup"]:
            ok &= _step(ctx, f"Отключено: {item['name']}", lambda item=item: wt.disable_startup(ctx.backup, item))

    nv_ids = [i for i in ids if BY_ID[i].group == "nvidia"]
    if nv_ids:
        log("— NVIDIA —")
        if not nvidia.has_nvidia():
            log("⚠ Драйвер NVIDIA не найден — пропущено.")
        else:
            res = nvidia.apply(nv_ids, ctx.backup.dir, sel.get("pi_path"), log)
            log("✔ Профиль NVIDIA импортирован" if res else "⚠ Профиль NVIDIA не применён автоматически")
            ok &= bool(res)

    log("Готово." if ok else "Готово, но с ошибками — смотри строки с ✖ / ⚠.")
    return ok


def restore(ctx):
    log, b = ctx.log, ctx.backup
    if b.is_empty():
        log("Бэкапа нет — откатывать нечего.")
        return True
    keys = b.keys()
    if any(k.startswith(("file|")) for k in keys) and process_running("dota2.exe"):
        log("✖ Закрой Dota 2 и повтори откат.")
        return False
    if any(k.startswith("launch|") for k in keys) and process_running("steam.exe"):
        log("✖ Закрой Steam полностью и повтори откат.")
        return False

    ok = True
    mouse_touched = False
    for k in keys:
        entry = b.get(k)
        if k.startswith("reg|"):
            if entry["path"] == r"Control Panel\Mouse":
                mouse_touched = True
            if entry["hive"] == "HKLM" and not ctx.admin:
                log(f"⚠ Нужен админ: {entry['path']}\\{entry['name']}")
                ok = False
                continue
            if _step(ctx, f"Реестр {entry['name']}", lambda e=entry: restore_tracked(e)):
                b.forget(k)
            else:
                ok = False
        elif k.startswith("file|"):
            def do_file(e=entry):
                if e["copy"] and os.path.exists(e["copy"]):
                    shutil.copy2(e["copy"], e["path"])
                elif e["copy"] is None and os.path.exists(e["path"]):
                    os.remove(e["path"])
            if _step(ctx, f"Файл {os.path.basename(entry['path'])}", do_file):
                b.forget(k)
            else:
                ok = False
        elif k.startswith("launch|"):
            if _step(ctx, "Параметры запуска Steam", lambda e=entry: steam.restore_launch(e)):
                b.forget(k)
            else:
                ok = False
    if "power|original" in b or "power|created" in b:
        if not _step(ctx, "Схема питания", lambda: wt.restore_power(b)):
            ok = False
    if mouse_touched and IS_WIN:
        try:
            apply_mouse_from_registry()
        except Exception:
            pass
    b.cleanup_if_empty()
    log("ℹ Профиль NVIDIA (если применялся): Панель управления NVIDIA → Управление параметрами 3D → "
        "Программные настройки → Dota 2 → «Восстановить».")
    log("Откат завершён." if ok else "Откат частично — смотри ошибки выше, можно нажать ещё раз.")
    return ok
