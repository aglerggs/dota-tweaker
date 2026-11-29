"""Каталог твиков и пресеты."""
from dataclasses import dataclass

PRESETS = {"safe": "Безопасный", "comp": "Соревновательный", "potato": "Картошка"}
ALL = ("safe", "comp", "potato")
FAST = ("comp", "potato")


@dataclass(frozen=True)
class Tweak:
    id: str
    group: str  # game | launch | windows | nvidia
    title: str
    desc: str
    presets: tuple = ()
    admin: bool = False
    reboot: bool = False


TWEAKS = [
    # --- игра (autoexec.cfg) ---
    Tweak("fps_cap", "game", "Лимит FPS (fps_max)",
          "Чуть выше частоты монитора — меньше задержка и ровнее кадры. 0 = без лимита.", ALL),
    Tweak("fps_ui", "game", "60 FPS в меню (fps_max_ui 60)",
          "Меню и дашборд не гоняют видеокарту на максимум.", ALL),
    Tweak("embers", "game", "Без частиц в главном меню (dota_embers 0)",
          "Меньше нагрузки, пока сидишь в меню и ищешь игру.", FAST),
    Tweak("showfps", "game", "Счётчик FPS (cl_showfps 1)",
          "Чтобы видеть результат твиков прямо в игре.", ()),
    # --- параметры запуска ---
    Tweak("novid", "launch", "Без заставки (-novid)", "Игра стартует быстрее.", ALL),
    Tweak("high", "launch", "Высокий приоритет (-high)",
          "Windows отдаёт Доте больше процессорного времени.", FAST),
    Tweak("map_dota", "launch", "Предзагрузка карты (-map dota)",
          "Матч грузится быстрее, но меню ест чуть больше оперативки.", FAST),
    Tweak("console", "launch", "Консоль (-console)", "Открывать консоль разработчика.", ()),
    # --- Windows ---
    Tweak("power", "windows", "Схема питания «Максимальная производительность»",
          "Процессор не сбрасывает частоты. На ноутбуке — больше нагрев и расход батареи.", FAST),
    Tweak("game_mode", "windows", "Игровой режим Windows",
          "Windows притормаживает фоновые обновления, пока ты играешь.", ALL),
    Tweak("dvr_off", "windows", "Выключить фоновую запись Xbox Game Bar",
          "Запись «последних 30 секунд» ест ресурсы видеокарты.", ALL),
    Tweak("gpu_pref", "windows", "Dota на мощной видеокарте",
          "Явно указывает Windows запускать dota2.exe на дискретной GPU.", ALL),
    Tweak("hags", "windows", "Аппаратное планирование GPU (HAGS)",
          "Снижает задержку на RTX/GTX 10xx+. Нужна перезагрузка.", FAST, admin=True, reboot=True),
    Tweak("priority", "windows", "Высокий приоритет dota2.exe навсегда",
          "Через Image File Execution Options — работает при любом способе запуска.", FAST, admin=True),
    Tweak("mouse", "windows", "Выключить ускорение мыши",
          "«Повышенная точность указателя» off — одинаковый отклик при любой скорости руки.", ("comp",)),
    Tweak("fso_off", "windows", "Отключить оптимизацию во весь экран для dota2.exe",
          "Иногда помогает от статтеров на DX11. На Vulkan почти не влияет.", ()),
    Tweak("nagle", "windows", "Выключить алгоритм Нейгла",
          "Честно: Дота ходит по UDP, эффект минимальный. Нужна перезагрузка.", (), admin=True, reboot=True),
    # --- NVIDIA ---
    Tweak("nv_power", "nvidia", "Макс. производительность GPU", "Видеокарта не сбрасывает частоты в игре.", FAST),
    Tweak("nv_latency", "nvidia", "Режим низкой задержки", "Меньше кадров в очереди — быстрее отклик.", FAST),
    Tweak("nv_vsync", "nvidia", "Вертикальная синхронизация выкл", "Убирает задержку от V-Sync.", FAST),
    Tweak("nv_threaded", "nvidia", "Потоковая оптимизация вкл", "Помогает на многоядерных CPU.", FAST),
    Tweak("nv_texture", "nvidia", "Фильтрация текстур: высокая производительность",
          "Чуть хуже текстуры вдали, чуть больше FPS.", ("potato",)),
]

BY_ID = {t.id: t for t in TWEAKS}

VIDEO_LEVELS = {"none": "Не трогать", "soft": "Мягко", "comp": "Соревновательно", "potato": "Картошка"}
RENDERERS = {"keep": "Не менять", "vulkan": "Vulkan", "dx11": "DirectX 11"}
PRESET_VIDEO = {"safe": "soft", "comp": "comp", "potato": "potato"}
PRESET_RENDERER = {"safe": "keep", "comp": "dx11", "potato": "dx11"}


def ids_for(preset):
    return {t.id for t in TWEAKS if preset in t.presets}
