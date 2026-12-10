# -*- coding: utf-8 -*-
r"""
把 Map_Showcase 的地形材质改成 /Engine/EngineMaterials/WorldGridMaterial 并保存关卡。

设计为配合 -nullrhi -ExecutePythonScript 使用：不渲染，只做资产/关卡操作，
避免 16,900 组件地形把显存打爆。
"""

import time
import traceback

import unreal

LEVEL_PATH = "/Game/Map_Showcase/Map_Showcase"
MATERIAL_PATH = "/Engine/EngineMaterials/WorldGridMaterial"


def log(m):
    unreal.log("[WorldGrid] " + m)


def world():
    try:
        return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    except Exception:
        return None


def ensure_level():
    w = world()
    path = w.get_path_name() if w else ""
    if path.startswith("/Game/Map_Showcase/"):
        return path
    log("当前世界 {}，加载目标关卡".format(path or "<unknown>"))
    try:
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(LEVEL_PATH)
    except Exception:
        log("load_level 异常:\n" + traceback.format_exc())
    for _ in range(200):
        w = world()
        path = w.get_path_name() if w else ""
        if path.startswith("/Game/Map_Showcase/"):
            return path
        time.sleep(0.2)
    raise RuntimeError("加载关卡失败，当前 {}".format(path))


def read(obj, name, default="<读不出>"):
    try:
        return obj.get_editor_property(name)
    except Exception:
        return default


def main():
    log("当前关卡: {}".format(ensure_level()))

    mat = unreal.EditorAssetLibrary.load_asset(MATERIAL_PATH)
    if mat is None:
        raise RuntimeError("加载失败: " + MATERIAL_PATH)
    log("材质 OK: {} ({})".format(MATERIAL_PATH, mat.get_class().get_name()))

    lans = [a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
            if isinstance(a, unreal.LandscapeProxy)]
    log("地形 Actor {} 个".format(len(lans)))
    for l in lans:
        label = l.get_actor_label()
        before = read(l, "landscape_material")
        log("{} 改前: {}".format(label, before.get_path_name() if before else "<空>"))
        try:
            l.editor_set_landscape_material(mat)
        except Exception:
            log("setter 失败，改用属性:\n" + traceback.format_exc())
            l.set_editor_property("landscape_material", mat)
        after = read(l, "landscape_material")
        log("{} 改后: {}".format(label, after.get_path_name() if after else "<空>"))

    ok = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("保存关卡: {}".format(ok))
    log("完成")


try:
    main()
except Exception:
    traceback.print_exc()
    unreal.log_error("[WorldGrid] 脚本异常，见上方堆栈")
