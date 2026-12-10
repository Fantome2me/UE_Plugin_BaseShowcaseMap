# -*- coding: utf-8 -*-
r"""带真实 RHI 验证 M_PP_ChromaticAberration 能否编译通过。"""
import collections
import traceback

import unreal

MAT_PATH = "/Game/Map_Showcase/PP/M_PP_ChromaticAberration"


def log(m):
    unreal.log("[验证] " + m)


def main():
    mat = unreal.EditorAssetLibrary.load_asset(MAT_PATH)
    if mat is None:
        raise RuntimeError("找不到 " + MAT_PATH)
    log("域={} 混合位置={}".format(mat.get_editor_property("material_domain"),
                                mat.get_editor_property("blendable_location")))

    mel = unreal.MaterialEditingLibrary
    exprs = list(mel.get_material_expressions(mat))
    log("节点数={}".format(len(exprs)))
    for name, n in collections.Counter(e.get_class().get_name() for e in exprs).most_common():
        log("   {} x{}".format(name, n))

    # 哪些节点没接到输出
    connected = set()
    for e in exprs:
        ids = mel.get_inputs_for_material_expression(mat, e)
        for src in ids:
            if src:
                connected.add(src.get_name())
    orphan = [e for e in exprs if e.get_name() not in connected]
    log("未被上游引用的节点 {} 个: {}".format(
        len(orphan), [e.get_class().get_name() for e in orphan][:12]))

    msgs = mel.recompile_material(mat)
    if msgs:
        for m in msgs:
            log("编译信息: {}".format(m))
    else:
        log("recompile_material: 无任何编译信息（通过）")


try:
    main()
except Exception:
    traceback.print_exc()
    unreal.log_error("[验证] 脚本异常")
