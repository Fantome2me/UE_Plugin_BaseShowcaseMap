# -*- coding: utf-8 -*-
r"""
把 M_PP_ChromaticAberration 挂到 Map_Showcase 的 PostProcessVolume 的
Post Process Materials（WeightedBlendables）上，并把原生 CA 归零，然后保存。

配合 -nullrhi -ExecutePythonScript 使用。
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
    for v in vols:
        label = v.get_actor_label()

        # 1) 原生 CA 归零 + 打开 override
        try:
            s = v.get_editor_property("settings")
            s.set_editor_property("override_scene_fringe_intensity", True)
            s.set_editor_property("scene_fringe_intensity", 0.0)
            v.set_editor_property("settings", s)
            s2 = v.get_editor_property("settings")
            log("{} 原生 CA: override={} intensity={}".format(
                label, s2.get_editor_property("override_scene_fringe_intensity"),
                s2.get_editor_property("scene_fringe_intensity")))
        except Exception:
            log("{} 设原生 CA 失败:\n{}".format(label, traceback.format_exc()))

        # 2) 挂 blendable
        try:
            wb = v.get_editor_property("weighted_blendables")
            log("{} 已有 blendables: {}".format(label, wb))
        except Exception:
            log("读 weighted_blendables 失败:\n" + traceback.format_exc())
            wb = None

        if wb is not None:
            try:
                arr = list(wb.get_editor_property("array"))
                log("{} 原有 {} 个 blendable".format(label, len(arr)))
                entry = unreal.WeightedBlendable()
                entry.set_editor_property("weight", 1.0)
                entry.set_editor_property("object", mat)
                arr.append(entry)
                wb.set_editor_property("array", arr)
                v.set_editor_property("weighted_blendables", wb)
                wb2 = v.get_editor_property("weighted_blendables")
                arr2 = list(wb2.get_editor_property("array"))
                log("{} 现在 {} 个 blendable".format(label, len(arr2)))
                for e in arr2:
                    o = e.get_editor_property("object")
                    log("   - {} weight={}".format(
                        o.get_path_name() if o else "<空>", e.get_editor_property("weight")))
            except Exception:
                log("{} 挂 blendable 失败:\n{}".format(label, traceback.format_exc()))

    ok = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("保存关卡: {}".format(ok))
    log("完成")


try:
    main()
except Exception:
    traceback.print_exc()
    unreal.log_error("[接线] 脚本异常，见上方堆栈")
