# -*- coding: utf-8 -*-
r"""
Map_Showcase 光照氛围调整（UE 5.8）

目标：复刻参考图 —— 近黑天空 + 地平线蓝灰光带 + 暗蓝灰棋盘格地面，无后处理。

调整内容：
  1) 关闭 PostProcessVolume（暂时不用后处理）
  2) SkyLight：Source Type = Specified Cubemap，贴引擎自带 /Engine/EngineMaterials/DefaultCubemap
  3) DirectionalLight：极低强度 + 冷色 + 低角度
  4) ExponentialHeightFog：用 InscatteringLuminance 造天空光带（UE5.8 里 FogInscatteringColor 已废弃）

属性名均已对照引擎源码核实：
  SkyLightComponent:      SourceType / Cubemap / bRealTimeCapture / bLowerHemisphereIsBlack
  ExponentialHeightFog:   FogDensity / FogHeightFalloff / FogInscatteringLuminance /
                          DirectionalInscatteringLuminance / DirectionalInscatteringExponent /
                          DirectionalInscatteringStartDistance / FogMaxOpacity / bEnableVolumetricFog

用法：UnrealEditor.exe <uproject> /Game/Map_Showcase/Map_Showcase -ExecutePythonScript=<本文件>
"""

import time
import traceback

import unreal

# ============================================================ 参数（想微调只改这里）
LEVEL_PATH = "/Game/Map_Showcase/Map_Showcase"

DISABLE_POSTPROCESS = True

# DirectionalLight —— 极暗的冷色月光
DIR_INTENSITY = 0.9                  # lux
DIR_COLOR = (0.62, 0.76, 1.00)       # 冷蓝
DIR_PITCH = -8.0                     # 压低，贴近地平线
DIR_YAW = 200.0

# SkyLight —— 引擎自带默认立方体贴图（HDRI）
SKY_CUBEMAP = "/Engine/EngineMaterials/DefaultCubemap"
SKY_INTENSITY = 0.30
SKY_COLOR = (0.40, 0.55, 0.90)
SKY_LOWER_BLACK = False
SKY_LOWER_COLOR = (0.015, 0.020, 0.035)

# ExponentialHeightFog —— 天空渐变 + 地平线光带
FOG_DENSITY = 0.030
FOG_HEIGHT_FALLOFF = 0.10
FOG_INS_LUMINANCE = (0.050, 0.070, 0.105)     # 天空/远景基调
DIR_INS_LUMINANCE = (0.030, 0.045, 0.070)     # 朝光方向的地平线光带
DIR_INS_EXPONENT = 5.0
DIR_INS_START_DISTANCE = 300.0
FOG_MAX_OPACITY = 1.0
FOG_START_DISTANCE = 0.0
ENABLE_VOLUMETRIC_FOG = False

SAVE_LEVEL = False   # 由启动钩子调用时不自动存（188MB 存档会卡很久），你满意后自己 Ctrl+S
# ============================================================ 工具


def log(msg):
    unreal.log("[氛围] {}".format(msg))


def warn(msg):
    unreal.log_warning("[氛围] {}".format(msg))


def editor_world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def ensure_level():
    world = editor_world()
    level = world.get_path_name() if world else ""
    if level.startswith("/Game/Map_Showcase/"):
        return level
    log("当前世界 {}，加载目标关卡".format(level or "<unknown>"))
    try:
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(LEVEL_PATH)
    except Exception as exc:
        warn("load_level 异常: {}".format(exc))
    for _ in range(150):
        world = editor_world()
        level = world.get_path_name() if world else ""
        if level.startswith("/Game/Map_Showcase/"):
            return level
        time.sleep(0.2)
    raise RuntimeError("加载关卡失败，当前 {}".format(level))


def actors_of(cls):
    return [a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
            if isinstance(a, cls)]


def set_prop(obj, name, value, tag):
    """设置属性并记录失败原因（不中断整个流程）。"""
    try:
        obj.set_editor_property(name, value)
        return True
    except Exception as exc:
        warn("{} <- {} 设置失败: {}".format(tag, name, exc))
        return False


def to_color(rgb):
    """灯光 LightColor 是 FColor(0-255)，不是 FLinearColor。"""
    r, g, b = [max(0, min(255, int(round(v * 255.0)))) for v in rgb]
    return unreal.Color(r=r, g=g, b=b, a=255)


def read_back(obj, name):
    try:
        return obj.get_editor_property(name)
    except Exception:
        return "<读不出>"


# ============================================================ 各步


def step_postprocess():
    volumes = actors_of(unreal.PostProcessVolume)
    log("找到 PostProcessVolume {} 个".format(len(volumes)))
    for v in volumes:
        label = v.get_actor_label()
        if DISABLE_POSTPROCESS:
            ok = set_prop(v, "enabled", False, label)
            log("{} -> enabled={} ({})".format(label, read_back(v, "enabled"), "OK" if ok else "失败"))
        else:
            log("{} 保持启用".format(label))


def step_skylight():
    lights = actors_of(unreal.SkyLight)
    log("找到 SkyLight {} 个".format(len(lights)))
    cubemap = unreal.load_asset(SKY_CUBEMAP)
    if cubemap is None:
        warn("加载 {} 失败".format(SKY_CUBEMAP))
    for l in lights:
        label = l.get_actor_label()
        comp = l.get_editor_property("light_component")   # ASkyLight::LightComponent
        set_prop(comp, "real_time_capture", False, label)
        set_prop(comp, "source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP, label)
        if cubemap is not None:
            try:
                comp.set_cubemap(cubemap)                 # UFUNCTION SetCubemap
            except Exception as exc:
                warn("{} set_cubemap 失败: {}".format(label, exc))
                set_prop(comp, "cubemap", cubemap, label)
        set_prop(comp, "intensity", SKY_INTENSITY, label)
        set_prop(comp, "light_color", to_color(SKY_COLOR), label)
        set_prop(comp, "lower_hemisphere_is_black", SKY_LOWER_BLACK, label)
        set_prop(comp, "lower_hemisphere_color",
                 unreal.LinearColor(*SKY_LOWER_COLOR, 1.0), label)
        try:
            comp.recapture_sky()
            log("{} recapture_sky() OK".format(label))
        except Exception as exc:
            warn("{} recapture_sky 失败: {}".format(label, exc))
        log("{} -> source_type={} cubemap={} intensity={}".format(
            label, read_back(comp, "source_type"),
            getattr(read_back(comp, "cubemap"), "get_name", lambda: read_back(comp, "cubemap"))(),
            read_back(comp, "intensity")))


def step_directional():
    lights = actors_of(unreal.DirectionalLight)
    log("找到 DirectionalLight {} 个".format(len(lights)))
    for l in lights:
        label = l.get_actor_label()
        comp = l.get_editor_property("light_component")   # ALight::LightComponent
        set_prop(comp, "intensity", DIR_INTENSITY, label)
        set_prop(comp, "light_color", to_color(DIR_COLOR), label)
        set_prop(comp, "atmosphere_sun_light", False, label)
        loc = l.get_actor_location()
        l.set_actor_rotation(unreal.Rotator(DIR_PITCH, DIR_YAW, 0.0), False)
        log("{} -> intensity={} color={} rot=({},{})".format(
            label, read_back(comp, "intensity"),
            read_back(comp, "light_color"), DIR_PITCH, DIR_YAW))


def step_fog():
    fogs = actors_of(unreal.ExponentialHeightFog)
    log("找到 ExponentialHeightFog {} 个".format(len(fogs)))
    if not fogs:
        warn("关卡里没有高度雾")
        return
    for f in fogs:
        label = f.get_actor_label()
        comp = f.get_editor_property("component")         # AExponentialHeightFog::Component
        set_prop(comp, "fog_density", FOG_DENSITY, label)
        set_prop(comp, "fog_height_falloff", FOG_HEIGHT_FALLOFF, label)
        set_prop(comp, "fog_inscattering_luminance",
                 unreal.LinearColor(*FOG_INS_LUMINANCE, 1.0), label)
        set_prop(comp, "directional_inscattering_luminance",
                 unreal.LinearColor(*DIR_INS_LUMINANCE, 1.0), label)
        set_prop(comp, "directional_inscattering_exponent", DIR_INS_EXPONENT, label)
        set_prop(comp, "directional_inscattering_start_distance", DIR_INS_START_DISTANCE, label)
        set_prop(comp, "fog_max_opacity", FOG_MAX_OPACITY, label)
        set_prop(comp, "start_distance", FOG_START_DISTANCE, label)
        set_prop(comp, "enable_volumetric_fog", ENABLE_VOLUMETRIC_FOG, label)
        log("{} -> density={} falloff={} inscattering={}".format(
            label, read_back(comp, "fog_density"),
            read_back(comp, "fog_height_falloff"),
            read_back(comp, "fog_inscattering_luminance")))


def main():
    log("当前关卡: {}".format(ensure_level()))

    step_postprocess()
    step_skylight()
    step_directional()
    step_fog()

    if SAVE_LEVEL:
        ok = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
        log("保存关卡: {}".format(ok))
    log("完成")


try:
    main()
except Exception:
    traceback.print_exc()
    unreal.log_error("[氛围] 脚本异常，见上方堆栈")
