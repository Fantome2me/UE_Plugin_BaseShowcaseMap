# -*- coding: utf-8 -*-
r"""
修复 Map_Showcase 关卡（UE 5.8）

背景（有据可查）：
  * 关卡当前的地形有约 16,900 个 LandscapeComponent（≈130x130 个 64 段组件，
    约 8 km 见方），umap 因此涨到 188 MB；
  * 保存时一次性触发 16,836 条组件包围盒重算，日志末尾 15013 行里有 14849 行
    都是 LogLandscape 的组件刷屏 —— 游戏线程被地形占满，所以：
      新增的 灯光/雾/后处理"点了没反应"、Details 面板改了不生效 = 编辑器卡死，
      不是 Actor 被锁定，也不是只读包（日志里无 locked / read-only 报错）。

本脚本做的事：
  1) 删掉所有 LandscapeProxy（损坏的超大地形）
  2) 按需删掉"同类型 + 几乎同位置"的重复 Actor（多次点击产生的多余灯光等）
  3) 打印删完后关卡里剩下的全部 Actor 清单
  4) 保存关卡

用法：
  A. 编辑器内 Python 控制台：
     exec(open(r"D:\UE_BaseShowcaseMap\Scripts\fix_showcase_level.py", encoding="utf-8").read())
  B. 启动时自动执行（编辑器需先关掉）：
     UnrealEditor.exe <uproject> -ExecutePythonScript="D:\UE_BaseShowcaseMap\Scripts\fix_showcase_level.py"
"""

import time
import traceback

import unreal

# ----------------------------------------------------------------------------- 配置
LEVEL_PATH = "/Game/Map_Showcase/Map_Showcase"
EXPECTED_LEVEL_PREFIX = "/Game/Map_Showcase/"
DELETE_LANDSCAPE = True          # 删掉超大地形（要重建一个正常尺寸的平面）
DEDUPE_SAME_CLASS = True         # 删掉"同类且几乎重叠"的重复 Actor
COLLOCATE_TOLERANCE_CM = 50.0    # 判定"重叠"的距离阈值（厘米）
SAVE_LEVEL = True
DRY_RUN = False                  # True = 只报告不删


def log(msg):
    unreal.log("[修复] {}".format(msg))


def warn(msg):
    unreal.log_warning("[修复] {}".format(msg))


def editor_world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def all_actors():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()


def describe(actor):
    try:
        label = actor.get_actor_label()
    except Exception:
        label = actor.get_name()
    try:
        loc = actor.get_actor_location()
        loc_s = "({:.0f},{:.0f},{:.0f})".format(loc.x, loc.y, loc.z)
    except Exception:
        loc_s = "(?)"
    return "{} [{}] {}".format(label, actor.get_class().get_name(), loc_s)


def component_count(landscape):
    try:
        return len(list(landscape.get_editor_property("landscape_components")))
    except Exception:
        return -1


def ensure_level():
    """确保当前世界就是 Map_Showcase —— 启动期编辑器可能还停在引擎模板关卡。"""
    world = editor_world()
    level = world.get_path_name() if world else ""
    if level.startswith(EXPECTED_LEVEL_PREFIX):
        return level

    log("当前世界不是目标关卡（{}），主动加载 {}".format(level or "<unknown>", LEVEL_PATH))
    try:
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(LEVEL_PATH)
    except Exception as exc:
        warn("load_level 异常: {}".format(exc))

    for _ in range(100):
        world = editor_world()
        level = world.get_path_name() if world else ""
        if level.startswith(EXPECTED_LEVEL_PREFIX):
            return level
        time.sleep(0.2)

    raise RuntimeError("加载 {} 失败，当前世界 {}".format(LEVEL_PATH, level))


def main():
    level = ensure_level()
    log("当前关卡: {}".format(level))
    if not level.startswith(EXPECTED_LEVEL_PREFIX):
        raise RuntimeError("关卡不是 {}，已中止（避免误改其它关卡）".format(EXPECTED_LEVEL_PREFIX))

    subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actors = list(all_actors())
    log("当前 Actor 总数: {}".format(len(actors)))

    landscapes = [a for a in actors if isinstance(a, unreal.LandscapeProxy)]
    log("地形 Actor 数量: {}".format(len(landscapes)))
    for l in landscapes:
        log("  地形 {}  组件数={}".format(describe(l), component_count(l)))

    # ---- 1. 删地形 ----
    if DELETE_LANDSCAPE:
        for l in landscapes:
            if DRY_RUN:
                log("[DRY_RUN] 将删除地形 {}".format(describe(l)))
            else:
                subsystem.destroy_actor(l)
                log("已删除地形 {}".format(describe(l)))
        actors = list(all_actors())
        log("删地形后 Actor 总数: {}".format(len(actors)))
    else:
        warn("DELETE_LANDSCAPE=False，保留地形（编辑器可能仍然很卡）")

    # ---- 2. 去重：同类 + 几乎同位置 ----
    if DEDUPE_SAME_CLASS:
        by_class = {}
        for a in actors:
            by_class.setdefault(a.get_class().get_name(), []).append(a)

        removed = 0
        for cls, group in sorted(by_class.items()):
            if cls == "Landscape" or len(group) < 2:
                continue
            kept = []
            for a in group:
                loc = a.get_actor_location()
                dup_of = None
                for k in kept:
                    d = (loc - k.get_actor_location()).size()
                    if d <= COLLOCATE_TOLERANCE_CM:
                        dup_of = k
                        break
                if dup_of is None:
                    kept.append(a)
                else:
                    if DRY_RUN:
                        log("[DRY_RUN] 重复: {} （与 {} 重叠）".format(describe(a), describe(dup_of)))
                    else:
                        subsystem.destroy_actor(a)
                        log("已删除重复 {} （与 {} 重叠）".format(describe(a), describe(dup_of)))
                    removed += 1
        log("重叠重复项删除数量: {}".format(removed))
    else:
        log("DEDUPE_SAME_CLASS=False，跳过去重")

    # ---- 3. 剩余清单 ----
    remaining = list(all_actors())
    log("---- 剩余 Actor 清单（{}） ----".format(len(remaining)))
    for a in sorted(remaining, key=lambda x: x.get_class().get_name()):
        log("  " + describe(a))

    # ---- 4. 保存 ----
    if SAVE_LEVEL and not DRY_RUN:
        ok = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
        log("保存关卡: {}".format(ok))
    else:
        log("未保存（DRY_RUN 或 SAVE_LEVEL=False）")

    log("完成。下一步：地形模式 -> 新建 -> Material 已预填 M_Showcase -> 点 Create")


try:
    main()
except Exception:
    traceback.print_exc()
    unreal.log_error("[修复] 脚本异常，见上方堆栈")
