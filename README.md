# Dota Tweaker

Оптимизация Dota 2 и Windows с бэкапом и откатом одной кнопкой.

## Скачать
Установщик и portable-версия — во вкладке **Releases**.
Сборка идёт в GitHub Actions: каждый пуш в `main` собирает установщик и
выкладывает релиз `v<версия>` (версия берётся из `tweaker/__init__.py`).

## Локальная сборка
1. Нужен Python 3.10+ (галочка «Add to PATH»).
2. Запусти `build.bat` → получишь `dist\DotaTweaker.exe`.

Без сборки: `pip install customtkinter` и `python main.py`.

## Перед «Применить»
- **Закрой Dota 2** (иначе при выходе она перезапишет конфиги).
- **Закрой Steam полностью** (трей → Выход), если меняешь параметры запуска.
- Для NVIDIA положи `nvidiaProfileInspector.exe` рядом с программой
  (github.com/Orbmu2k/nvidiaProfileInspector) или укажи путь на вкладке NVIDIA.

## Что меняется
| Вкладка | Где |
|---|---|
| Игра | `game/dota/cfg/autoexec.cfg` (свой блок, твои бинды не трогает), `video.txt` |
| Запуск | `Steam/userdata/*/config/localconfig.vdf` → LaunchOptions для 570 |
| Windows | реестр (Game Mode, Game DVR, HAGS, приоритет, GPU, мышь, Нейгл), схема питания |
| Автозагрузка | отключение как в Диспетчере задач (StartupApproved), записи не удаляются |
| NVIDIA | профиль Dota 2 в драйвере через Profile Inspector |

Чего программа НЕ делает: не трогает файлы игры (.vpk), память процесса,
Defender, обновления и защиту процессора. VAC-безопасно — только официальные конфиги.

## Откат
«Откатить всё» возвращает исходные значения. Бэкап хранится в `%APPDATA%\DotaTweaker`.
Профиль NVIDIA откатывается в Панели NVIDIA → Программные настройки → Dota 2 → «Восстановить».
