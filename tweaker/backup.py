"""Хранилище бэкапа: запоминает ИСХОДНОЕ состояние всего, что программа меняла.

Значение по ключу записывается только один раз (самое первое), поэтому
повторное применение твиков не затирает оригинал.
"""
import json
import os
import shutil
import time


def default_dir():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "DotaTweaker")


class Backup:
    def __init__(self, directory=None):
        self.dir = directory or default_dir()
        os.makedirs(self.dir, exist_ok=True)
        self.path = os.path.join(self.dir, "backup.json")
        self.files_dir = os.path.join(self.dir, "files")
        self.data = {}
        if os.path.exists(self.path):
            try:
                with open(self.path, encoding="utf-8") as f:
                    self.data = json.load(f)
            except (OSError, ValueError):
                shutil.copy2(self.path, self.path + f".broken_{int(time.time())}")
                self.data = {}

    def __contains__(self, key):
        return key in self.data

    def get(self, key, default=None):
        return self.data.get(key, default)

    def remember(self, key, value):
        if key in self.data:
            return False
        self.data[key] = value
        self.save()
        return True

    def set(self, key, value):
        self.data[key] = value
        self.save()

    def forget(self, key):
        if self.data.pop(key, None) is not None:
            self.save()

    def keys(self):
        return list(self.data.keys())

    def is_empty(self):
        return not self.data

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def backup_file(self, file_path):
        key = "file|" + os.path.normcase(os.path.abspath(file_path))
        if key in self.data:
            return
        copy = None
        if os.path.exists(file_path):
            os.makedirs(self.files_dir, exist_ok=True)
            copy = os.path.join(self.files_dir, f"{int(time.time() * 1000)}_{os.path.basename(file_path)}")
            shutil.copy2(file_path, copy)
        self.remember(key, {"path": file_path, "copy": copy})

    def safety_copy(self, file_path, tag):
        """Просто страховочная копия (в откат не входит)."""
        os.makedirs(self.files_dir, exist_ok=True)
        dst = os.path.join(self.files_dir, f"safety_{tag}_{int(time.time())}_{os.path.basename(file_path)}")
        shutil.copy2(file_path, dst)
        return dst

    def cleanup_if_empty(self):
        if not self.data:
            shutil.rmtree(self.files_dir, ignore_errors=True)
