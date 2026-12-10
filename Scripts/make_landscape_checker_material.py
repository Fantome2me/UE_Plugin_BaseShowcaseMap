# -*- coding: utf-8 -*-
r"""
棋盘格地形材质 —— 生成 + 赋值（Unreal Engine 5.8）

做什么：
  1) 导入棋盘格贴图   -> /Game/Map_Showcase/T_Checkerboard      (1024x1024, 32x32 格)
  2) 新建材质         -> /Game/Map_Showcase/M_Showcase
        Base Color <- 棋盘格贴图
        Roughness  = 1.0   (粗糙度 1)
        Specular   = 0.0   (高光度 0)
        Metallic   = 0.0
  3) 若当前关卡里已有 Landscape，则把该材质赋给它的地形材质槽 (LandscapeMaterial)
  4) 读回材质引脚与地形材质槽，打印核对结果

用法（二选一）：
  A. 菜单 Tools -> Execute Python Script...  选中本文件
  B. Output Log 底部把下拉框切到 Python，输入：
     exec(open(r"D:\UE_BaseShowcaseMap\Scripts\make_landscape_checker_material.py", encoding="utf-8").read())

说明：
  * 脚本可重复执行（幂等）：贴图 replace_existing 重导，材质清空节点后重建。
  * 地形（Landscape）本身无法用脚本创建 —— 创建入口只存在于"地形"模式的 Slate 面板里，
    没有暴露给 Python/蓝图。请在"地形"模式 -> 新建地形 -> Material 槽选本材质 -> Create；
    若已建但材质槽是空的，再跑一次本脚本即可自动赋上。
"""

import os
import traceback

import unreal

# ----------------------------------------------------------------------------- 配置
TEXTURE_SOURCE = r"D:\UE_BaseShowcaseMap\Scripts\T_Checkerboard_1024.png"
ASSET_ROOT = "/Game/Map_Showcase"
TEXTURE_NAME = "T_Checkerboard"
MATERIAL_NAME = "M_Showcase"

ROUGHNESS_VALUE = 1.0   # 粗糙度 1
SPECULAR_VALUE = 0.0    # 高光度 0
METALLIC_VALUE = 0.0

SAVE_LEVEL = False      # 赋完材质是否顺手保存关卡（默认否，留给你自己 Ctrl+S）

TEXTURE_PATH = "{}/{}".format(ASSET_ROOT, TEXTURE_NAME)
MATERIAL_PATH = "{}/{}".format(ASSET_ROOT, MATERIAL_NAME)

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary


def log(msg):
    unreal.log("[棋盘格] {}".format(msg))


def warn(msg):
    unreal.log_warning("[棋盘格] {}".format(msg))


# ----------------------------------------------------------------------------- 0. 环境
def report_environment():
    try:
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        log("当前关卡: {}".format(world.get_path_name() if world else "<unknown>"))
    except Exception:
        warn("取不到当前关卡名（不影响后续步骤）")


# ----------------------------------------------------------------------------- 1. 贴图
def _tex_size(texture):
    try:
        return "{}x{}".format(texture.blueprint_get_size_x(), texture.blueprint_get_size_y())
    except Exception:
        return "尺寸未知"


def ensure_texture():
    if not os.path.isfile(TEXTURE_SOURCE):
        raise RuntimeError("找不到棋盘格 PNG: {}".format(TEXTURE_SOURCE))

    EAL.make_directory(ASSET_ROOT)

    task = unreal.AssetImportTask()
    task.set_editor_property("filename", TEXTURE_SOURCE)
    task.set_editor_property("destination_path", ASSET_ROOT)
    task.set_editor_property("destination_name", TEXTURE_NAME)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    texture = EAL.load_asset(TEXTURE_PATH)
    if texture is None:
        raise RuntimeError("棋盘格贴图导入失败: {}".format(TEXTURE_PATH))

    log("贴图 OK: {}  ({})".format(TEXTURE_PATH, _tex_size(texture)))
    return texture


# ----------------------------------------------------------------------------- 2. 材质
def ensure_material(texture):
    material = EAL.load_asset(MATERIAL_PATH) if EAL.does_asset_exist(MATERIAL_PATH) else None

    if material is not None and not isinstance(material, unreal.Material):
        raise RuntimeError("{} 已存在但不是 Material，请先处理该资产".format(MATERIAL_PATH))

    if material is None:
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            MATERIAL_NAME, ASSET_ROOT, unreal.Material, unreal.MaterialFactoryNew())
        if material is None:
            raise RuntimeError("材质创建失败: {}".format(MATERIAL_PATH))
        log("已新建材质: {}".format(MATERIAL_PATH))
    else:
        MEL.delete_all_material_expressions(material)
        log("材质已存在，清空节点后重建: {}".format(MATERIAL_PATH))

    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    # Base Color <- 棋盘格贴图（UV0 铺满整块地形，格子数已烘进贴图，无需再乘 Tiling）
    sample = MEL.create_material_expression(
        material, unreal.MaterialExpressionTextureSample, -600, 0)
    sample.set_editor_property("texture", texture)
    sample.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    _connect(material, sample, "", unreal.MaterialProperty.MP_BASE_COLOR, "Base Color")

    # 粗糙度 / 高光度 / 金属度
    _constant_into(material, ROUGHNESS_VALUE, -300, 220,
                   unreal.MaterialProperty.MP_ROUGHNESS, "Roughness")
    _constant_into(material, SPECULAR_VALUE, -300, 300,
                   unreal.MaterialProperty.MP_SPECULAR, "Specular")
    _constant_into(material, METALLIC_VALUE, -300, 380,
                   unreal.MaterialProperty.MP_METALLIC, "Metallic")

    errors = MEL.recompile_material(material)
    if errors:
        for err in errors:
            warn("材质编译信息: {}".format(err))
    MEL.layout_material_expressions(material)
    EAL.save_loaded_asset(material, True)
    log("材质 OK: {}".format(MATERIAL_PATH))
    return material


def _connect(material, node, output_name, prop, label):
    try:
        ok = MEL.connect_material_property(node, output_name, prop)
    except Exception as exc:
        warn("连线异常 {}: {}".format(label, exc))
        return False
    if ok:
        log("连线 OK: {} <- {}".format(label, node.get_class().get_name()))
    else:
        warn("连线失败: {}".format(label))
    return bool(ok)


def _constant_into(material, value, x, y, prop, label):
    node = MEL.create_material_expression(
        material, unreal.MaterialExpressionConstant, x, y)
    node.set_editor_property("r", float(value))
    _connect(material, node, "", prop, label)


# ----------------------------------------------------------------------------- 3. 地形
def find_landscapes():
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    return [a for a in actors if isinstance(a, unreal.LandscapeProxy)]


def current_level_path():
    try:
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        return world.get_path_name() if world else ""
    except Exception:
        return ""


def assign_to_landscapes(material):
    level = current_level_path()
    if not level.startswith("/Game/"):
        # 启动时编辑器可能还停在引擎模板关卡（/Engine/Maps/Templates/OpenWorld），
        # 那种世界里的 Landscape 不是你的地形，绝不能改。
        warn("当前世界不是工程内关卡（{}），跳过地形赋值，避免误改引擎模板。".format(level or "<unknown>"))
        return False

    landscapes = find_landscapes()
    if not landscapes:
        warn("当前关卡 {} 里还没有 Landscape —— 材质已备好，等你建地形。".format(level))
        print("""
[棋盘格] 下一步：工具栏切到"地形/Landscape"模式 -> 新建(New Landscape)
         -> ① Material 槽里选 {} 
         -> ② 设尺寸/位置 -> 点 Create 创建
         （创建时选了材质，地形一落地就带着棋盘格；若忘了选，建完再跑一次本脚本也会自动赋上）
""".format(MATERIAL_PATH))
        return False

    all_ok = True
    for actor in landscapes:
        name = actor.get_actor_label()
        try:
            actor.editor_set_landscape_material(material)   # BlueprintSetter
        except Exception:
            actor.set_editor_property("landscape_material", material)
        actor.modify()
        current = actor.get_editor_property("landscape_material")
        ok = current is not None and current.get_path_name().split(".")[0] == MATERIAL_PATH
        all_ok = all_ok and ok
        log("地形 '{}' 材质槽 -> {}  [{}]".format(
            name, current.get_path_name() if current else "<空>", "OK" if ok else "失败"))

    if SAVE_LEVEL:
        saved = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
        log("关卡已保存: {}".format(saved))
    else:
        log("关卡未自动保存 —— 请按 Ctrl+S 保存关卡，否则材质赋值不会持久化。")
    return all_ok


# ----------------------------------------------------------------------------- 4. 核对
def verify(material):
    log("---- 核对 ----")
    checks = [
        ("Base Color", unreal.MaterialProperty.MP_BASE_COLOR, None),
        ("Roughness", unreal.MaterialProperty.MP_ROUGHNESS, ROUGHNESS_VALUE),
        ("Specular", unreal.MaterialProperty.MP_SPECULAR, SPECULAR_VALUE),
        ("Metallic", unreal.MaterialProperty.MP_METALLIC, METALLIC_VALUE),
    ]
    all_ok = True
    for label, prop, expected in checks:
        node = MEL.get_material_property_input_node(material, prop)
        if node is None:
            warn("{:10s}: 引脚为空 ✗".format(label))
            all_ok = False
            continue
        if expected is None:
            try:
                texture = node.get_editor_property("texture")
            except Exception:
                texture = None
            ok = texture is not None and texture.get_path_name().split(".")[0] == TEXTURE_PATH
            log("{:10s}: {}  [{}]".format(
                label, texture.get_name() if texture else "<无贴图>", "OK" if ok else "失败"))
            all_ok = all_ok and ok
        else:
            value = node.get_editor_property("r")
            ok = abs(float(value) - float(expected)) < 1e-4
            log("{:10s}: {}  [{}]".format(label, value, "OK" if ok else "失败"))
            all_ok = all_ok and ok

    try:
        num = MEL.get_num_material_expressions(material)
        log("材质节点数: {}".format(num))
    except Exception:
        pass
    return all_ok


# ----------------------------------------------------------------------------- main
def main():
    report_environment()
    texture = ensure_texture()
    material = ensure_material(texture)
    material_ok = verify(material)
    landscape_ok = assign_to_landscapes(material)

    print("""
[棋盘格] ================== 结果 ==================
  材质 : {}
  贴图 : {}
  粗糙度 1 / 高光度 0 / 金属度 0 : {}
  地形材质赋值                   : {}
================================================
""".format(MATERIAL_PATH, TEXTURE_PATH,
           "OK" if material_ok else "见上面警告",
           "OK" if landscape_ok else "待建地形"))


if True:  # 直接执行：两种运行方式（Execute Python Script / exec(...)）都会走到这里
    try:
        main()
    except Exception:
        traceback.print_exc()
        unreal.log_error("[棋盘格] 脚本异常，见上方堆栈")
