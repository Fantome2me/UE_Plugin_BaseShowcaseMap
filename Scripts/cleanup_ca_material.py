# -*- coding: utf-8 -*-
r"""清理 M_PP_ChromaticAberration 里未接到输出上的孤立节点，并重新验证编译。"""

import traceback

import unreal

MAT_PATH = "/Game/Map_Showcase/PP/M_PP_ChromaticAberration"
MEL = unreal.MaterialEditingLibrary


def log(m):
    unreal.log("[清理] " + m)


def main():
    mat = unreal.EditorAssetLibrary.load_asset(MAT_PATH)
    if mat is None:
        raise RuntimeError("找不到 " + MAT_PATH)

    root = MEL.get_material_property_input_node(mat, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    if root is None:
        raise RuntimeError("Emissive Color 没有接节点，放弃清理（避免误删）")
    log("根节点: {}".format(root.get_class().get_name()))

    # 从根节点向上遍历所有上游节点
    reachable = set()
    stack = [root]
    all_exprs = list(MEL.get_material_expressions(mat))
    while stack:
        node = stack.pop()
        if node in reachable:
            continue
        reachable.add(node)
        for src in MEL.get_inputs_for_material_expression(mat, node):
            if src is not None:
                stack.append(src)
    log("可达节点 {} / 总节点 {}".format(len(reachable), len(all_exprs)))

    removed = 0
    for e in all_exprs:
        if e not in reachable:
            MEL.delete_material_expression(mat, e)
            removed += 1
            log("  删除孤立节点 {}".format(e.get_class().get_name()))
    log("删除数量: {}".format(removed))

    msgs = MEL.recompile_material(mat)
    for m in msgs:
        log("编译信息: {}".format(m))
    if not msgs:
        log("编译: 通过")
    MEL.layout_material_expressions(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat, True)
    log("清理后节点数: {}".format(MEL.get_num_material_expressions(mat)))
    log("已保存")


try:
    main()
except Exception:
    traceback.print_exc()
    unreal.log_error("[清理] 脚本异常")
