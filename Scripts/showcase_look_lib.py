# -*- coding: utf-8 -*-
"""
Map_Showcase 氛围参数库（可被启动钩子批量调用）。

雾密度单位：UE 的 ExponentialHeightFog 用 exp2(-FogDensity * 距离cm)，
所以 km 级场景的合理值在 1e-5 ~ 1e-6 量级，不是 0.02。
"""

import unreal

SKY_CUBEMAP = "/Engine/EngineMaterials/DefaultCubemap"

DEFAULTS = {
    # 后处理
    "ppv_enable": False,
    # SkyLight
    "sky_intensity": 0.35,
    "sky_color": (0.40, 0.55, 0.90),
    "sky_lower_black": False,
    "sky_lower_color": (0.015, 0.020, 0.035),
    # DirectionalLight
    "dir_intensity": 0.9,
    "dir_color": (0.62, 0.76, 1.00),
    "dir_pitch": -6.0,
    "dir_yaw": 200.0,
    # ExponentialHeightFog
    "fog_density": 1.0e-5,
    "fog_falloff": 0.05,
    "fog_ins": (0.050, 0.070, 0.105),
    "dir_ins": (0.030, 0.045, 0.070),
    "dir_ins_exp": 5.0,
    "dir_ins_start": 0.0,
    "fog_max_opacity": 1.0,
    "volumetric": False,
}


def _log(msg):
    unreal.log("[氛围] " + msg)


def _warn(msg):
    unreal.log_warning("[氛围] " + msg)


def to_color(rgb):
    r, g, b = [max(0, min(255, int(round(v * 255.0)))) for v in rgb]
    return unreal.Color(r=r, g=g, b=b, a=255)


def _set(obj, name, value, tag):
    try:
        obj.set_editor_property(name, value)
        return True
    except Exception as exc:
        _warn("{} <- {} 失败: {}".format(tag, name, exc))
        return False


def _actors(cls):
    return [a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
            if isinstance(a, cls)]


def apply_look(params=None):
    p = dict(DEFAULTS)
    if params:
        p.update(params)

    # 1) 后处理
    for v in _actors(unreal.PostProcessVolume):
        _set(v, "enabled", bool(p["ppv_enable"]), "PPV")

    # 2) SkyLight
    cubemap = unreal.load_asset(SKY_CUBEMAP)
    for l in _actors(unreal.SkyLight):
        comp = l.get_editor_property("light_component")
        _set(comp, "real_time_capture", False, "SkyLight")
        _set(comp, "source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP, "SkyLight")
        if cubemap is not None:
            try:
                comp.set_cubemap(cubemap)
            except Exception:
                _set(comp, "cubemap", cubemap, "SkyLight")
        _set(comp, "intensity", float(p["sky_intensity"]), "SkyLight")
        _set(comp, "light_color", to_color(p["sky_color"]), "SkyLight")
        _set(comp, "lower_hemisphere_is_black", bool(p["sky_lower_black"]), "SkyLight")
        _set(comp, "lower_hemisphere_color",
             unreal.LinearColor(*p["sky_lower_color"], 1.0), "SkyLight")
        try:
            comp.recapture_sky()
        except Exception as exc:
            _warn("recapture_sky 失败: {}".format(exc))

    # 3) DirectionalLight
    for l in _actors(unreal.DirectionalLight):
        comp = l.get_editor_property("light_component")
        _set(comp, "intensity", float(p["dir_intensity"]), "DirLight")
        _set(comp, "light_color", to_color(p["dir_color"]), "DirLight")
        _set(comp, "atmosphere_sun_light", False, "DirLight")
        l.set_actor_rotation(unreal.Rotator(p["dir_pitch"], p["dir_yaw"], 0.0), False)

    # 4) ExponentialHeightFog
    for f in _actors(unreal.ExponentialHeightFog):
        comp = f.get_editor_property("component")
        _set(comp, "fog_density", float(p["fog_density"]), "Fog")
        _set(comp, "fog_height_falloff", float(p["fog_falloff"]), "Fog")
        _set(comp, "fog_inscattering_luminance",
             unreal.LinearColor(*p["fog_ins"], 1.0), "Fog")
        _set(comp, "directional_inscattering_luminance",
             unreal.LinearColor(*p["dir_ins"], 1.0), "Fog")
        _set(comp, "directional_inscattering_exponent", float(p["dir_ins_exp"]), "Fog")
        _set(comp, "directional_inscattering_start_distance", float(p["dir_ins_start"]), "Fog")
        _set(comp, "fog_max_opacity", float(p["fog_max_opacity"]), "Fog")
        _set(comp, "enable_volumetric_fog", bool(p["volumetric"]), "Fog")

    summary = ("fog_density={:.2e} fog_ins={} sky_i={} dir_i={}").format(
        p["fog_density"], p["fog_ins"], p["sky_intensity"], p["dir_intensity"])
    _log("已套用: " + summary)
    return summary
