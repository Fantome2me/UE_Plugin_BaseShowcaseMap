# -*- coding: utf-8 -*-
r"""逐个资产把 /Game/Map_Showcase 迁到 /Plugin_BaseShowcaseMap/Map_Showcase。"""

import traceback

import unreal

SRC = "/Game/Map_Showcase"
DST = "/Plugin_BaseShowcaseMap/Map_Showcase"
EAL = unreal.EditorAssetLibrary


def log(m):
    unreal.log("[逐个迁移] " + m)


def main():
    assets = list(EAL.list_assets(SRC, recursive=True, include_folder=False))
    log("共 {} 个资产".format(len(assets)))

    # 叶子优先：贴图 -> 材质实例 -> 材质 -> 关卡（.umap 最后）
    def rank(p):
        low = p.lower()
        if low.endswith(".umap"):
            return 9
        if "t_" in low.split("/")[-1].lower():
            return 0
        if "inst_" in low.split("/")[-1].lower():
            return 1
        if "m_" in low.split("/")[-1].lower() and "pp" not in low.split("/")[-2].lower():
            return 2
        return 3

    ok_cnt = 0
    for a in sorted(assets, key=rank):
        name = a.split("/")[-1].split(".")[0]
        sub = a[len(SRC):].rsplit("/", 1)[0].lstrip("/") if "/" in a[len(SRC)+1:] else ""
        dest_dir = DST + ("/" + sub if sub else "")
        dest = "{}/{}".format(dest_dir, name)
        if EAL.does_asset_exist(dest):
            log("目标已存在，跳过: " + dest)
            ok_cnt += 1
            continue
        try:
            r = EAL.rename_asset(a, dest)
        except Exception as exc:
            log("rename 异常 {}: {}".format(a, exc))
            r = False
        log("{}  ->  {}  [{}]".format(a, dest, "OK" if r else "失败"))
        if r:
            ok_cnt += 1

    log("成功 {}/{}".format(ok_cnt, len(assets)))

    left = list(EAL.list_assets(SRC, recursive=True, include_folder=False))
    log("{} 剩余 {} 个".format(SRC, len(left)))
    moved = list(EAL.list_assets(DST, recursive=True, include_folder=False))
    log("{} 现有 {} 个:".format(DST, len(moved)))
    for m in moved:
        log("   " + m)
        try:
            EAL.save_asset(m, only_if_is_dirty=True)
        except Exception:
            pass
    log("完成")


try:
    main()
except Exception:
    traceback.print_exc()
    unreal.log_error("[逐个迁移] 脚本异常")
