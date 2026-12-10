# -*- coding: utf-8 -*-
r"""
把 M_PP_ChromaticAberration 通过 APostProcessVolume::AddOrUpdateBlendable() 挂到 PPV 上，
并确认原生 CA 为 0，然后保存。配合 -nullrhi -ExecutePythonScript 使用。
"""

import time
import traceback

import unreal

LEVEL_PATH = "/Game/Map_Showcase/Map_Showcase"
MAT_PATH = "/Game/Map_Showcase/PP/M_PP_ChromaticAberration"


def log(m):
    unreal.log("[接线] " + m)


def world():
    try:
        return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    except Exception:
        return None


def ensure_level():
    w = world()
    p = w.get_path_name() if w else ""
    if p.startswith("/Game/Map_Showcase/"):
        return p
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(LEVEL_PATH)
    for _ in range(250):
        w = world()
        p = w.get_path_name() if w else ""
        if p.startswith("/Game/Map_Showcase/"):
            return p
        time.sleep(0.2)
    raise RuntimeError("加载关卡失败: " + p)


def main():
    log("当前关卡: {}".format(ensure_level()))
    mat = unreal.EditorAssetLibrary.load_asset(MAT_PATH)
    if mat is None:
        raise RuntimeError("找不到材质 " + MAT_PATH)

    vols = [a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
            if isinstance(a, unreal.PostProcessVolume)]
    log("PostProcessVolume {} 个".format(len(vols)))
    for v in vols:
        label = v.get_actor_label()
        try:
            v.add_or_update_blendable(mat, 1.0)
            log("{} add_or_update_blendable OK".format(label))
        except Exception:
            log("{} 挂载失败:\n{}".format(label, traceback.format_exc()))

        # 读回校验
        try:
            s = v.get_editor_property("settings")
            log("{} 原生 CA: override={} intensity={}".format(
                label, s.get_editor_property("override_scene_fringe_intensity"),
                s.get_editor_property("scene_fringe_intensity")))
        except Exception:
            log("读 settings 失败:\n" + traceback.format_exc())

        try:
            v2 = v.get_editor_property("settings")
            wb = v2.get_editor_property("weighted_blendables")
            arr = list(wb.get_editor_property("array"))
            log("{} Settings 里 blendable 数: {}".format(label, len(arr)))
            for e in arr:
                w = e.get_editor_property("weight")
                log("   - weight={}  (struct={})".format(w, e))
        except Exception:
            log("读 Settings.WeightedBlendables 失败:\n" + traceback.format_exc())

    ok = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("保存关卡: {}".format(ok))
    log("完成")


try:
    main()
except Exception:
    traceback.print_exc()
    unreal.log_error("[接线] 脚本异常，见上方堆栈")
