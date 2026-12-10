# -*- coding: utf-8 -*-
"""
棋盘格材质换贴图（可批量对比）。

重建 /Game/Map_Showcase/M_Showcase：
  TextureCoordinate(u_tiling=v_tiling=T) -> TextureSample -> BaseColor
  Roughness=1  Specular=0  Metallic=0

UV 引脚名不靠猜：用 get_material_expression_input_names 现场读取。
"""

import unreal

MAT_PATH = "/Game/Map_Showcase/M_Showcase"
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary


def _log(m):
    unreal.log("[棋盘格] " + m)


def to_color(rgb):
    r, g, b = [max(0, min(255, int(round(v * 255.0)))) for v in rgb]
    return unreal.Color(r=r, g=g, b=b, a=255)


def _const(mat, value, x, y, prop, tag):
    node = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, x, y)
    node.set_editor_property("r", float(value))
    ok = MEL.connect_material_property(node, "", prop)
    if not ok:
        _log("连线失败 {}".format(tag))
    return ok


def rebuild(texture_path, tiles=16.0):
    mat = EAL.load_asset(MAT_PATH)
    if mat is None:
        raise RuntimeError("找不到材质 " + MAT_PATH)
    tex = EAL.load_asset(texture_path)
    if tex is None:
        raise RuntimeError("找不到贴图 " + texture_path)

    MEL.delete_all_material_expressions(mat)

    tc = MEL.create_material_expression(
        mat, unreal.MaterialExpressionTextureCoordinate, -900, 0)
    tc.set_editor_property("u_tiling", float(tiles))
    tc.set_editor_property("v_tiling", float(tiles))

    sample = MEL.create_material_expression(
        mat, unreal.MaterialExpressionTextureSample, -600, 0)
    sample.set_editor_property("texture", tex)
    sample.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)

    names = list(MEL.get_material_expression_input_names(sample))
    _log("TextureSample 输入引脚: {}".format(names))
    uv_pin = None
    for n in names:
        low = n.lower()
        if "uv" in low or "coord" in low:
            uv_pin = n
            break
    if uv_pin is None:
        _log("没找到 UV 引脚，TextureSample 将用默认 UV0")
    else:
        ok = MEL.connect_material_expressions(tc, "", sample, uv_pin)
        _log("UV 连线 {} <- TextureCoordinate [{}]".format(uv_pin, "OK" if ok else "失败"))

    if MEL.connect_material_property(sample, "", unreal.MaterialProperty.MP_BASE_COLOR):
        _log("BaseColor <- {} OK".format(tex.get_name()))
    else:
        _log("BaseColor 连线失败")

    _const(mat, 1.0, -300, 240, unreal.MaterialProperty.MP_ROUGHNESS, "Roughness")
    _const(mat, 0.0, -300, 320, unreal.MaterialProperty.MP_SPECULAR, "Specular")
    _const(mat, 0.0, -300, 400, unreal.MaterialProperty.MP_METALLIC, "Metallic")

    errors = MEL.recompile_material(mat)
    for e in errors:
        _log("编译信息: {}".format(e))
    MEL.layout_material_expressions(mat)
    EAL.save_loaded_asset(mat, True)
    _log("重建完成: {}  tex={}  tiles={}".format(MAT_PATH, texture_path, tiles))
    return tex.get_name()
