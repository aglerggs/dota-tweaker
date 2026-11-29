"""Конфиги самой игры: autoexec.cfg и video.txt."""
import re

from . import vdf

MARK_BEGIN = "// >>> DotaTweaker (блок управляется программой)"
MARK_END = "// <<< DotaTweaker"
_BLOCK_RE = re.compile(r"\n*// >>> DotaTweaker.*?// <<< DotaTweaker[^\n]*\n?", re.S)


def merge_autoexec(text, lines):
    """Заменить наш блок в autoexec.cfg, не трогая бинды пользователя."""
    text = _BLOCK_RE.sub("\n", text or "").rstrip()
    block = MARK_BEGIN + "\n" + "\n".join(lines) + "\n" + MARK_END + "\n"
    return (text + "\n\n" + block) if text else block


# Ключи video.txt. Меняем только те, что уже есть в файле — неизвестные игнорируем,
# так новая версия Доты с другими ключами ничего не сломает.
_OFF_EYECANDY = {
    "setting.mat_vsync": "0",
    "setting.r_dashboard_render_quality": "0",
    "setting.dota_ambient_creatures": "0",
    "setting.dota_portrait_animate": "0",
}
VIDEO_PRESETS = {
    "soft": dict(_OFF_EYECANDY),
    "comp": {
        **_OFF_EYECANDY,
        "setting.dota_ambient_cloth": "0",
        "setting.r_dota_allow_wind_on_trees": "0",
        "setting.r_deferred_height_fog": "0",
        "setting.r_ssao": "0",
        "setting.r_grass_quality": "0",
        "setting.r_dota_allow_parallax_mapping": "0",
        "setting.r_deferred_additive_pass": "0",
        "setting.cl_globallight_shadow_mapres": "1024",
        "setting.r_dota_cheap_water": "1",
    },
    "potato": {
        **_OFF_EYECANDY,
        "setting.dota_ambient_cloth": "0",
        "setting.r_dota_allow_wind_on_trees": "0",
        "setting.r_deferred_height_fog": "0",
        "setting.r_ssao": "0",
        "setting.r_grass_quality": "0",
        "setting.r_dota_allow_parallax_mapping": "0",
        "setting.r_deferred_additive_pass": "0",
        "setting.cl_globallight_shadow_mapres": "0",
        "setting.r_dota_cheap_water": "1",
        "setting.r_dota_normal_maps": "0",
        "setting.r_dota_specular": "0",
        "setting.r_dota_fxaa": "0",
        "setting.r_texture_stream_mip_bias": "1",
    },
}


def tune_video(text, values):
    root = vdf.loads(text)
    cfg = vdf.get(root, "config")
    if not isinstance(cfg, list):
        raise ValueError("неожиданный формат video.txt")
    changed = []
    for k, v in values.items():
        cur = vdf.get(cfg, k)
        if isinstance(cur, str) and cur != v:
            vdf.set(cfg, k, v)
            changed.append(k)
    return vdf.dumps(root), changed
