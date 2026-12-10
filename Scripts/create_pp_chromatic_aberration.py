# -*- coding: utf-8 -*-
r"""
生成后处理材质 M_PP_ChromaticAberration（域 = Post Process）。

效果等价于 UE 原生 Chromatic Aberration 强度 1.8：
  源码 PostProcessTonemap.cpp:  Offset = 1.8*0.01 = 0.018
                                ScaleR = 0.007*(611.3-464.3) = 1.0290
                                ScaleG = 0.007*(549.1-464.3) = 0.5936
                                CAScaleR = 0.018522, CAScaleG = 0.0106848
  源码 PostProcessTonemap.usf:  CAUV = LensUV - LensUV*CAScale  (StartOffset=0, LensUV=UV*2-1)
                                R 用 CAUV.xy 采样，G 用 CAUV.zw，B 用原 UV

本材质在此基础上乘一张遮罩贴图 T_CA_Mask：
  遮罩 = 0 的地方无任何效果（屏幕中心到底部中间的竖条），
  遮罩 = 1 的地方满强度（两侧/四角），因为偏移量本身随 |UV-0.5| 增长。

配合 -nullrhi -ExecutePythonScript 运行。
"""

import traceback

import unreal

MAT_DIR = "/Game/Map_Showcase/PP"
MAT_NAME = "M_PP_ChromaticAberration"
MASK_TEX = "/Game/Map_Showcase/PP/T_CA_Mask"
MASK_PNG = r"D:\UE_BaseShowcaseMap\Scripts\T_CA_Mask.png"

# 强度 1.8 对应的每通道缩放（见文件头注释）
CAS_R = 0.018522
CAS_G = 0.0106848

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary

_in_cache = {}
_out_cache = {}


def log(m):
    unreal.log("[PP材质] " + m)


def ins(node):
    key = node.get_class().get_name()
    if key not in _in_cache:
        try:
            _in_cache[key] = list(MEL.get_material_expression_input_names(node))
        except Exception:
            _in_cache[key] = []
    return _in_cache[key]


def outs(node):
    key = node.get_class().get_name()
    if key not in _out_cache:
        try:
            _out_cache[key] = list(MEL.get_material_expression_output_names(node))
        except Exception:
            _out_cache[key] = []
    return _out_cache[key]


def pick(names, *cands):
    """按优先级挑一个引脚名（不区分大小写）。"""
    low = {n.lower(): n for n in names}
    for c in cands:
        if c.lower() in low:
            return low[c.lower()]
    for n in names:
        for c in cands:
            if c.lower() in n.lower():
                return n
    return None


def make(mat, cls, x, y, **props):
    node = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        try:
            node.set_editor_property(k, v)
        except Exception as exc:
            log("设属性失败 {}.{}: {}".format(cls.__name__, k, exc))
    return node


def link(src, src_out, dst, dst_in, tag):
    ok = MEL.connect_material_expressions(src, src_out, dst, dst_in)
    if not ok:
        log("连线失败: {}  (输出'{}' -> 输入'{}')".format(tag, src_out, dst_in))
    return ok


def import_mask():
    EAL.make_directory(MAT_DIR)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", MASK_PNG)
    task.set_editor_property("destination_path", MAT_DIR)
    task.set_editor_property("destination_name", "T_CA_Mask")
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = EAL.load_asset(MASK_TEX)
    if tex is None:
        raise RuntimeError("遮罩贴图导入失败: " + MASK_TEX)
    log("遮罩贴图 OK: {}".format(MASK_TEX))
    return tex


def num(mat, value, x, y):
    c = make(mat, unreal.MaterialExpressionConstant, x, y)
    c.set_editor_property("r", float(value))
    return c


def ensure_material():
    EAL.make_directory(MAT_DIR)
    path = "{}/{}".format(MAT_DIR, MAT_NAME)
    mat = EAL.load_asset(path)
    if mat is None:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            MAT_NAME, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
        if mat is None:
            raise RuntimeError("材质创建失败")
        log("已新建材质 {}".format(path))
    else:
        MEL.delete_all_material_expressions(mat)
        log("材质已存在，清空重建 {}".format(path))

    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
    mat.set_editor_property("blendable_location",
                            unreal.BlendableLocation.BL_SCENE_COLOR_AFTER_DOF)
    mat.set_editor_property("blendable_priority", 0)
    return mat


def main():
    tex = import_mask()
    mat = ensure_material()

    # ---- 屏幕 UV ----
    sp = make(mat, unreal.MaterialExpressionScreenPosition, -1400, 0)
    sp_names = outs(sp)
    log("ScreenPosition 输出: {}".format(sp_names))
    uv_out = pick(sp_names, "ViewportUV", "ScreenPosition", "")
    log("使用 ScreenPosition 输出: '{}'".format(uv_out))

    # ---- p = uv*2-1  (lens 空间，中心 0，边缘 ±1) ----
    uv = sp
    uv_out_used = uv_out

    p_x2 = make(mat, unreal.MaterialExpressionMultiply, -1150, 0)
    p_x2.set_editor_property("const_b", 2.0)
    link(uv, uv_out_used, p_x2, pick(ins(p_x2), "A"), "uv*2")

    p = make(mat, unreal.MaterialExpressionAdd, -950, 0)
    p.set_editor_property("const_b", -1.0)
    link(p_x2, pick(outs(p_x2), "RGB", ""), p, pick(ins(p), "A"), "(uv*2)-1")
    p_out = pick(outs(p), "RGB", "")

    # ---- 遮罩 ----
    ts = make(mat, unreal.MaterialExpressionTextureSample, -1150, 320)
    ts.set_editor_property("texture", tex)
    ts.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    link(uv, uv_out_used, ts, pick(ins(ts), "UVs"), "mask UV")
    m_out = pick(outs(ts), "R", "RGB", "")
    log("遮罩取样输出: '{}'".format(m_out))

    # ---- 每通道: uvC = (0.5 - mask*0.5*CAS)*p + 0.5 ----
    uv_channels = {}
    for idx, (chan, cas) in enumerate((("R", CAS_R), ("G", CAS_G))):
        y = idx * 420
        t = make(mat, unreal.MaterialExpressionMultiply, -750, y)
        t.set_editor_property("const_b", 0.5 * cas)
        link(ts, m_out, t, pick(ins(t), "A"), chan + " mask*0.5*CAS")

        sub = make(mat, unreal.MaterialExpressionSubtract, -560, y)
        sub.set_editor_property("const_a", 0.5)
        link(t, pick(outs(t), "RGB", ""), sub, pick(ins(sub), "B"), chan + " 0.5 - t")

        mul = make(mat, unreal.MaterialExpressionMultiply, -380, y)
        link(p, p_out, mul, pick(ins(mul), "A"), chan + " p*a")
        link(sub, pick(outs(sub), "RGB", ""), mul, pick(ins(mul), "B"), chan + " p*a 的 B")

        add = make(mat, unreal.MaterialExpressionAdd, -200, y)
        add.set_editor_property("const_b", 0.5)
        link(mul, pick(outs(mul), "RGB", ""), add, pick(ins(add), "A"), chan + " +0.5")
        uv_channels[chan] = (add, pick(outs(add), "RGB", ""))

    # ---- 三次 SceneTexture 取样 ----
    def scene_sample(uv_node, uv_pin, x, y, tag):
        s = make(mat, unreal.MaterialExpressionSceneTexture, x, y)
        s.set_editor_property("scene_texture_id",
                              unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
        pin = pick(ins(s), "Coordinates", "UVs")
        log("{} SceneTexture 输入引脚: {} -> 用 '{}'".format(tag, ins(s), pin))
        if pin:
            link(uv_node, uv_pin, s, pin, tag + " UV")
        return s

    s_r = scene_sample(uv_channels["R"][0], uv_channels["R"][1], 0, 0, "R")
    s_g = scene_sample(uv_channels["G"][0], uv_channels["G"][1], 0, 260, "G")
    s_b = scene_sample(uv, uv_out_used, 0, 520, "B")
    log("SceneTexture 输出: {}".format(outs(s_r)))

    # ---- 取通道 + Append ----
    def channel(node, which, x, y):
        mask = make(mat, unreal.MaterialExpressionComponentMask, x, y)
        mask.set_editor_property("r", which == "R")
        mask.set_editor_property("g", which == "G")
        mask.set_editor_property("b", which == "B")
        mask.set_editor_property("a", False)
        color_out = pick(outs(node), "Color", "RGB", "")
        link(node, color_out, mask, pick(ins(mask), "Input", ""), "mask " + which)
        return mask

    m_r = channel(s_r, "R", 260, 0)
    m_g = channel(s_g, "G", 260, 260)
    m_b = channel(s_b, "B", 260, 520)

    rg = make(mat, unreal.MaterialExpressionAppendVector, 460, 100)
    link(m_r, pick(outs(m_r), "RGB", ""), rg, pick(ins(rg), "A"), "append R->A")
    link(m_g, pick(outs(m_g), "RGB", ""), rg, pick(ins(rg), "B"), "append G->B")

    rgb = make(mat, unreal.MaterialExpressionAppendVector, 640, 200)
    link(rg, pick(outs(rg), "RG", "RGB", ""), rgb, pick(ins(rgb), "A"), "append RG->A")
    link(m_b, pick(outs(m_b), "RGB", ""), rgb, pick(ins(rgb), "B"), "append B->B")

    ok = MEL.connect_material_property(rgb, pick(outs(rgb), "RGB", ""),
                                      unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    log("Emissive Color 连线: {}".format("OK" if ok else "失败"))

    errors = MEL.recompile_material(mat)
    for e in errors:
        log("编译信息: {}".format(e))
    MEL.layout_material_expressions(mat)
    EAL.save_loaded_asset(mat, True)

    n = MEL.get_num_material_expressions(mat)
    log("完成 {}  域={}  混合位置={}  节点数={}".format(
        "{}/{}".format(MAT_DIR, MAT_NAME),
        mat.get_editor_property("material_domain"),
        mat.get_editor_property("blendable_location"), n))


try:
    main()
except Exception:
    traceback.print_exc()
    unreal.log_error("[PP材质] 脚本异常，见上方堆栈")
