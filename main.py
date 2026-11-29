"""Dota Tweaker — оптимизация Dota 2 и Windows с полным откатом."""
import queue
import sys
import threading
from tkinter import filedialog

from tweaker import __version__, engine, nvidia, windows_tweaks as wt
from tweaker.catalog import (BY_ID, PRESET_RENDERER, PRESET_VIDEO, PRESETS, RENDERERS, TWEAKS,
                             VIDEO_LEVELS, ids_for)
from tweaker.winutil import IS_WIN, gpu_name, is_admin, refresh_rate, relaunch_as_admin

import customtkinter as ctk

GROUP_TABS = {"game": "Игра", "launch": "Запуск", "windows": "Windows", "nvidia": "NVIDIA"}
MUTED = ("gray40", "gray65")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.title(f"Dota Tweaker {__version__}")
        self.geometry("920x760")
        self.minsize(820, 640)

        self.q = queue.Queue()
        self.busy = False
        self.ctx = engine.Context(self.log)
        self.hz = refresh_rate()
        self.has_nv = nvidia.has_nvidia()
        self.vars = {}
        self.startup_vars = []

        self._build_header()
        self._build_tabs()
        self._build_bottom()
        self.preset.set(PRESETS["comp"])
        self.on_preset(PRESETS["comp"])
        self.after(100, self._pump)
        threading.Thread(target=self._detect_gpu, daemon=True).start()

    # ---------- UI ----------

    def _build_header(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(14, 4))
        ctk.CTkLabel(top, text="Dota Tweaker", font=ctk.CTkFont(size=24, weight="bold")).pack(anchor="w")
        dota = self.ctx.dota or "не найдена"
        admin = "да" if self.ctx.admin else "нет — часть твиков недоступна"
        self.status = ctk.CTkLabel(
            top, justify="left", text_color=MUTED,
            text=f"Dota 2: {dota}\nАдмин: {admin}   •   Монитор: {self.hz} Гц   •   GPU: определяю…")
        self.status.pack(anchor="w", pady=(2, 8))

        row = ctk.CTkFrame(top, fg_color="transparent")
        row.pack(fill="x")
        ctk.CTkLabel(row, text="Пресет:").pack(side="left", padx=(0, 8))
        self.preset = ctk.CTkSegmentedButton(row, values=list(PRESETS.values()), command=self.on_preset)
        self.preset.pack(side="left")

    def _row(self, parent, tweak):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", pady=4, padx=4)
        var = ctk.BooleanVar(value=False)
        badges = (" [админ]" if tweak.admin else "") + (" [перезагрузка]" if tweak.reboot else "")
        cb = ctk.CTkCheckBox(frame, text=tweak.title + badges, variable=var)
        cb.pack(anchor="w")
        disabled_reason = None
        if tweak.admin and not self.ctx.admin:
            disabled_reason = "нужен запуск от администратора"
        if tweak.group == "nvidia" and not self.has_nv:
            disabled_reason = "видеокарта NVIDIA не найдена"
        if disabled_reason:
            cb.configure(state="disabled")
        desc = tweak.desc + (f"  ({disabled_reason})" if disabled_reason else "")
        ctk.CTkLabel(frame, text=desc, text_color=MUTED, wraplength=760, justify="left").pack(anchor="w", padx=(28, 0))
        self.vars[tweak.id] = (var, disabled_reason is None)
        return frame

    def _build_tabs(self):
        self.tabs = ctk.CTkTabview(self, height=380)
        self.tabs.pack(fill="both", expand=True, padx=16, pady=8)
        frames = {}
        for g, name in GROUP_TABS.items():
            self.tabs.add(name)
            frames[g] = ctk.CTkScrollableFrame(self.tabs.tab(name), fg_color="transparent")
            frames[g].pack(fill="both", expand=True)
        self.tabs.add("Автозагрузка")

        for t in TWEAKS:
            row = self._row(frames[t.group], t)
            if t.id == "fps_cap":
                self.fps_entry = ctk.CTkEntry(row, width=80)
                self.fps_entry.insert(0, str(self._default_fps()))
                self.fps_entry.pack(anchor="w", padx=(28, 0), pady=(2, 0))

        g = frames["game"]
        ctk.CTkLabel(g, text="Графика (video.txt):", font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=(12, 2), padx=4)
        self.video = ctk.CTkOptionMenu(g, values=list(VIDEO_LEVELS.values()))
        self.video.pack(anchor="w", padx=4)
        ctk.CTkLabel(g, text_color=MUTED, wraplength=760, justify="left", text=(
            "Мягко — убирает анимации меню, V-Sync, фоновых зверушек. Соревновательно — плюс туман, SSAO, траву, "
            "ветер, тени попроще. Картошка — всё, что можно. Меняются только настройки, которые уже есть в файле.")
        ).pack(anchor="w", padx=4)

        l = frames["launch"]
        ctk.CTkLabel(l, text="Рендер:", font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=(12, 2), padx=4)
        self.renderer = ctk.CTkOptionMenu(l, values=list(RENDERERS.values()))
        self.renderer.pack(anchor="w", padx=4)
        ctk.CTkLabel(l, text_color=MUTED, wraplength=760, justify="left", text=(
            "На современных NVIDIA/AMD обычно быстрее Vulkan, на старых и встроенных — DirectX 11. "
            "Проверь оба со счётчиком FPS. Для этой вкладки Steam должен быть полностью закрыт.")
        ).pack(anchor="w", padx=4)

        n = frames["nvidia"]
        ctk.CTkLabel(n, text="NVIDIA Profile Inspector:", font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=(12, 2), padx=4)
        prow = ctk.CTkFrame(n, fg_color="transparent")
        prow.pack(fill="x", padx=4)
        self.pi_entry = ctk.CTkEntry(prow, width=520, placeholder_text="путь к nvidiaProfileInspector.exe")
        found = nvidia.find_profile_inspector()
        if found:
            self.pi_entry.insert(0, found)
        self.pi_entry.pack(side="left")
        ctk.CTkButton(prow, text="Обзор…", width=80, command=self._browse_pi).pack(side="left", padx=6)
        ctk.CTkLabel(n, text_color=MUTED, wraplength=760, justify="left", text=(
            "Настройки пишутся в профиль Dota 2 драйвера через Profile Inspector (бесплатный, open-source). "
            "Без него программа сохранит файл .nip — его можно импортировать вручную.")
        ).pack(anchor="w", padx=4)

        s = self.tabs.tab("Автозагрузка")
        top = ctk.CTkFrame(s, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text="Отметь, что НЕ нужно запускать вместе с Windows:", text_color=MUTED).pack(side="left")
        ctk.CTkButton(top, text="Обновить", width=90, command=self._load_startup).pack(side="right")
        self.startup_frame = ctk.CTkScrollableFrame(s, fg_color="transparent")
        self.startup_frame.pack(fill="both", expand=True, pady=(6, 0))
        self._load_startup()

    def _build_bottom(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=16)
        self.apply_btn = ctk.CTkButton(bar, text="Применить", height=38, fg_color="#2e8b57",
                                       hover_color="#256f46", command=self.on_apply)
        self.apply_btn.pack(side="left")
        self.restore_btn = ctk.CTkButton(bar, text="Откатить всё", height=38, fg_color="#a33",
                                         hover_color="#822", command=self.on_restore)
        self.restore_btn.pack(side="left", padx=10)
        ctk.CTkLabel(bar, text_color=MUTED, text="Снятая галочка не откатывает твик — для этого «Откатить всё».").pack(side="left", padx=8)
        self.logbox = ctk.CTkTextbox(self, height=170)
        self.logbox.pack(fill="both", padx=16, pady=(8, 14))
        self.logbox.configure(state="disabled")
        self.log("Выбери пресет или галочки и жми «Применить». Перед изменениями всё бэкапится.")

    # ---------- логика ----------

    def _default_fps(self):
        return min(max(self.hz, 60) * 2, 480)

    def _detect_gpu(self):
        name = gpu_name() or "не определена"
        self.after(0, lambda: self.status.configure(
            text=self.status.cget("text").replace("определяю…", name)))

    def _browse_pi(self):
        p = filedialog.askopenfilename(title="nvidiaProfileInspector.exe", filetypes=[("exe", "*.exe")])
        if p:
            self.pi_entry.delete(0, "end")
            self.pi_entry.insert(0, p)

    def _load_startup(self):
        for w in self.startup_frame.winfo_children():
            w.destroy()
        self.startup_vars = []
        items = wt.list_startup() if IS_WIN else []
        if not items:
            ctk.CTkLabel(self.startup_frame, text="Включённых программ в автозагрузке не найдено.").pack(anchor="w")
        for it in items:
            var = ctk.BooleanVar(value=False)
            hklm = it["hive"] == "HKLM"
            cb = ctk.CTkCheckBox(self.startup_frame, text=it["name"] + (" [админ]" if hklm else ""), variable=var)
            if hklm and not self.ctx.admin:
                cb.configure(state="disabled")
            cb.pack(anchor="w", pady=(4, 0))
            ctk.CTkLabel(self.startup_frame, text=it["cmd"][:120], text_color=MUTED).pack(anchor="w", padx=(28, 0))
            self.startup_vars.append((var, it))

    def on_preset(self, label):
        key = next(k for k, v in PRESETS.items() if v == label)
        chosen = ids_for(key)
        for tid, (var, enabled) in self.vars.items():
            var.set(enabled and tid in chosen)
        self.video.set(VIDEO_LEVELS[PRESET_VIDEO[key]])
        self.renderer.set(RENDERERS[PRESET_RENDERER[key]])

    def _selection(self):
        try:
            fps = int(self.fps_entry.get().strip() or 0)
            if fps < 0 or fps > 1000:
                raise ValueError
        except ValueError:
            raise ValueError("Лимит FPS — число от 0 до 1000")
        rev = lambda d, v: next(k for k, x in d.items() if x == v)
        return {
            "ids": {tid for tid, (var, en) in self.vars.items() if en and var.get()},
            "fps_max": fps,
            "video_level": rev(VIDEO_LEVELS, self.video.get()),
            "renderer": rev(RENDERERS, self.renderer.get()),
            "startup": [it for var, it in self.startup_vars if var.get()],
            "pi_path": self.pi_entry.get().strip() or None,
        }

    def _run(self, fn):
        if self.busy:
            return
        self.busy = True
        self.apply_btn.configure(state="disabled")
        self.restore_btn.configure(state="disabled")

        def worker():
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                self.log(f"✖ Неожиданная ошибка: {e}")
            finally:
                self.q.put(("done", None))
        threading.Thread(target=worker, daemon=True).start()

    def on_apply(self):
        try:
            sel = self._selection()
        except ValueError as e:
            self.log(f"✖ {e}")
            return
        reboot = [BY_ID[i].title for i in sel["ids"] if BY_ID[i].reboot]
        self.log("=== Применяю ===")

        def job():
            engine.apply(self.ctx, sel)
            if reboot:
                self.log("ℹ Для части твиков нужна перезагрузка: " + "; ".join(reboot))
            self.q.put(("reload_startup", None))
        self._run(job)

    def on_restore(self):
        self.log("=== Откат ===")

        def job():
            engine.restore(self.ctx)
            self.q.put(("reload_startup", None))
        self._run(job)

    def log(self, text):
        self.q.put(("log", text))

    def _pump(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "log":
                    self.logbox.configure(state="normal")
                    self.logbox.insert("end", val + "\n")
                    self.logbox.see("end")
                    self.logbox.configure(state="disabled")
                elif kind == "done":
                    self.busy = False
                    self.apply_btn.configure(state="normal")
                    self.restore_btn.configure(state="normal")
                elif kind == "reload_startup":
                    self._load_startup()
        except queue.Empty:
            pass
        self.after(100, self._pump)


def main():
    if IS_WIN and not is_admin() and "--no-elevate" not in sys.argv:
        try:
            if relaunch_as_admin():
                return
        except Exception:
            pass
    App().mainloop()


if __name__ == "__main__":
    main()
