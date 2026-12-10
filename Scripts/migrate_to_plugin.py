# -*- coding: utf-8 -*-
r"""
把 Map_Showcase 内容迁进插件挂载点，并导入模板封面。

1) 导入封面 -> /Plugin_BaseShowcaseMap/UI/T_TemplateThumbnail
2) 目录迁移 /Game/Map_Showcase -> /Plugin_BaseShowcaseMap/Map_Showcase（UE 自动修引用）
3) 保存

配合 -nullrhi 运行，避免大涨落渲染 OOM。
"""

import traceback

import unreal

SRC_DIR = "/Game/Map_Showcase"
DST_DIR = "/Plugin_BaseShowcaseMap/Map_Showcase"
UI_DIR = "/Plugin_BaseShowcaseMap/UI"
COVER_PNG = r"D:\UE_BaseShowcaseMap\Plugins\Plugin_BaseShowcaseMap\Content\UI\T_TemplateThumbnail.png"
COVER_ASSET = UI_DIR + "/T_TemplateThumbnail"

EAL = unreal.EditorAssetLibrary


def log(m):
    unreal.log("[迁移] " + m)


def import_cover():
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", COVER_PNG)
    task.set_editor_property("destination_path", UI_DIR)
    task.set_editor_property("destination_name", "T_TemplateThumbnail")
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = EAL.load_asset(COVER_ASSET)
    if tex is None:
        raise RuntimeError("封面导入失败: " + COVER_ASSET)
    log("封面 OK: {} ({}x{})".format(COVER_ASSET,
        tex.blueprint_get_size_x(), tex.blueprint_get_size_y()))


def list_dir(path):
    try:
        return list(EAL.list_assets(path, recursive=True, include_folder=False))
    except Exception:
        return []


def main():
    import_cover()

    before = list_dir(SRC_DIR)
    log("迁移前 {} 里资产 {} 个:".format(SRC_DIR, len(before)))
    for a in before:
        log("   " + a)

    if not before:
        log("源目录为空或不存在，检查是否已经迁移过")
    else:
        ok = EAL.rename_directory(SRC_DIR, DST_DIR)
        log("rename_directory {} -> {} : {}".format(SRC_DIR, DST_DIR, ok))

    after = list_dir(DST_DIR)
    log("迁移后 {} 里资产 {} 个:".format(DST_DIR, len(after)))
    for a in after:
        log("   " + a)

    left = list_dir(SRC_DIR)
    log("{} 剩余资产 {} 个".format(SRC_DIR, len(left)))
    for a in left:
        log("   残留: " + a)

    # 保存插件内容
    saved = 0
    for a in after:
        try:
            if EAL.save_asset(a, only_if_is_dirty=True):
                saved += 1
        except Exception:
            log("保存失败: " + a)
    log("已保存 {} 个资产".format(saved))
    log("完成")


try:
    main()
except Exception:
    traceback.print_exc()
    unreal.log_error("[迁移] 脚本异常，见上方堆栈")
