# -*- coding: utf-8 -*-
r"""
把 Map_Showcase 的 PostProcessVolume 重新启用（enabled = True），并保存关卡。

背景：APostProcessVolume::CanEditChange() 里 `if (!bEnabled) return false;`
——Enabled 关闭时，细节面板里其它所有后处理数值都会被锁成不可编辑。

配合 -nullrhi -ExecutePythonScript 使用。
"""

import time
import traceback

import unreal

LEVEL_PATH = "/Game/Map_Showcase/Map_Showcase"


def log(m):
    unreal.log("[启用PPV] " + m)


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
    log("加载目标关卡")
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
    raise RuntimeError("加载关卡失败: {}".format(path))


def read(obj, name, default="<读不出>"):
    try:
        return obj.get_editor_property(name)
    except Exception:
        return default


def main():
    log("当前关卡: {}".format(ensure_level()))

    vols = [a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
            if isinstance(a, unreal.PostProcessVolume)]
    log("找到 PostProcessVolume {} 个".format(len(vols)))
    for v in vols:
        label = v.get_actor_label()
        log("{} 改前: enabled={} unbound={} blend_radius={} blend_weight={} priority={}".format(
            label, read(v, "enabled"), read(v, "unbound"),
            read(v, "blend_radius"), read(v, "blend_weight"), read(v, "priority")))
        v.set_editor_property("enabled", True)
        log("{} 改后: enabled={} unbound={}".format(
            label, read(v, "enabled"), read(v, "unbound")))

    ok = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("保存关卡: {}".format(ok))
    log("完成 —— 现在细节面板里的后处理数值应该可以编辑了")


try:
    main()
except Exception:
    traceback.print_exc()
    unreal.log_error("[启用PPV] 脚本异常，见上方堆栈")
