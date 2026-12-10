# -*- coding: utf-8 -*-
r"""
Second pass: the things pass 1 could not read (actor labels/rotations/scales go through methods,
not editor properties), plus the landscape's real material and every material instance's
parameters. Writes Saved/showcase_params2.json.
"""

import json
import os
import time
import traceback

import unreal

OUT = os.path.join(r"D:\UE_BaseShowcaseMap", "Saved", "showcase_params2.json")
LEVEL_PATH = "/Plugin_BaseShowcaseMap/Map_Showcase/Map_Showcase"
_res = {}


def log(m):
    unreal.log("[DUMP2] " + str(m))


def simple(v):
    if isinstance(v, (bool, int, float, str)):
        return v
    for cls, names in ((unreal.Vector, ("x", "y", "z")), (unreal.Vector2D, ("x", "y")),
                       (unreal.Rotator, ("pitch", "yaw", "roll")),
                       (unreal.LinearColor, ("r", "g", "b", "a"))):
        if isinstance(v, cls):
            return [round(getattr(v, n), 6) for n in names]
    if isinstance(v, unreal.Color):
        return [v.r, v.g, v.b, v.a]
    try:
        return v.get_path_name()
    except Exception:
        pass
    s = str(v)
    return s if len(s) <= 200 else s[:197] + "..."


def ensure_level():
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    world = ues.get_editor_world()
    path = world.get_path_name() if world else ""
    if path.startswith("/Plugin_BaseShowcaseMap/"):
        return path
    try:
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(LEVEL_PATH)
    except Exception:
        log("load_level raised:\n" + traceback.format_exc())
    for _ in range(600):
        world = ues.get_editor_world()
        path = world.get_path_name() if world else ""
        if path.startswith("/Plugin_BaseShowcaseMap/"):
            return path
        time.sleep(0.5)
    raise RuntimeError("level did not load")


def main():
    _res["world"] = ensure_level()
    all_actors = list(unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors())
    _res["actors"] = []
    for a in all_actors:
        e = {"class": a.get_class().get_name()}
        for tag, fn in (("label", lambda: a.get_actor_label()),
                        ("location", lambda: a.get_actor_location()),
                        ("rotation", lambda: a.get_actor_rotation()),
                        ("scale", lambda: a.get_actor_scale3d()),
                        ("folder", lambda: a.get_folder_path())):
            try:
                e[tag] = simple(fn())
            except Exception as exc:
                e[tag] = "<err: {}>".format(exc)
        # lights: the component properties that decide the look
        try:
            comp = a.get_editor_property("light_component")
            e["light"] = {p: simple(comp.get_editor_property(p)) for p in
                          ("intensity", "light_color", "use_temperature", "temperature",
                           "source_type", "cubemap", "real_time_capture",
                           "lower_hemisphere_is_black", "lower_hemisphere_color",
                           "atmosphere_sun_light", "mobility", "cast_shadows",
                           "indirect_lighting_intensity", "specular_scale", "affects_world")
                          if _has(comp, p)}
        except Exception:
            pass
        try:
            comp = a.get_editor_property("component")
            e["fog"] = {p: simple(comp.get_editor_property(p)) for p in
                        ("fog_density", "fog_height_falloff", "fog_inscattering_luminance",
                         "directional_inscattering_luminance", "directional_inscattering_exponent",
                         "directional_inscattering_start_distance", "fog_max_opacity",
                         "start_distance", "enable_volumetric_fog", "fog_cutoff_distance")
                        if _has(comp, p)}
        except Exception:
            pass
        if isinstance(a, unreal.Landscape):
            for p in ("landscape_material", "landscape_hole_material",
                      "landscape_material_layers"):
                if _has(a, p):
                    e["landscape_" + p] = simple(a.get_editor_property(p))
            try:
                comps = a.get_components_by_class(unreal.LandscapeComponent)
                e["landscape_components"] = len(comps)
                if comps:
                    c = comps[0]
                    e["component_info"] = {p: simple(c.get_editor_property(p)) for p in
                                           ("section_size", "component_size_quads",
                                            "num_sub_sections", "sub_section_size_quads",
                                            "quads_per_section", "mobility")
                                           if _has(c, p)}
                    mats = {}
                    for i in range(4):
                        try:
                            m = c.get_material(i)
                        except Exception:
                            m = None
                        if m is not None:
                            mats["slot%d" % i] = m.get_path_name()
                    e["component_materials"] = mats
                lc = a.get_editor_property("landscape_material")
                if lc is not None:
                    e["landscape_material_class"] = lc.get_class().get_name()
            except Exception:
                e["landscape_components_err"] = traceback.format_exc()
        if isinstance(a, unreal.PostProcessVolume):
            try:
                wb = a.get_editor_property("settings").get_editor_property("weighted_blendables")
                items = []
                for entry in wb.get_editor_property("array"):
                    items.append(simple(entry.get_editor_property("object")))
                e["pp_blendables"] = items
            except Exception:
                e["pp_blendables_err"] = traceback.format_exc()
            try:
                e["enabled"] = a.get_editor_property("enabled")
                e["unbound"] = a.get_editor_property("unbound")
                e["priority"] = a.get_editor_property("priority")
                e["blend_radius"] = a.get_editor_property("blend_radius")
            except Exception:
                pass
        _res["actors"].append(e)

    # ---- every material instance under the plugin -------------------------
    mel = unreal.MaterialEditingLibrary
    eal = unreal.EditorAssetLibrary
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    reg.search_all_assets(True)
    _res["material_instances"] = {}
    for d in reg.get_all_assets(True):
        pkg = str(d.package_name)
        if not pkg.startswith("/Plugin_BaseShowcaseMap/"):
            continue
        cls = str(d.asset_class_path.asset_name)
        if cls not in ("MaterialInstanceConstant", "MaterialInstance"):
            continue
        mi = eal.load_asset(pkg)
        if mi is None:
            continue
        params = {}
        try:
            for name in mel.get_scalar_parameter_names(mi):
                try:
                    params[name] = round(float(
                        mel.get_material_instance_scalar_parameter_value(mi, name)), 6)
                except Exception:
                    pass
            for name in mel.get_vector_parameter_names(mi):
                try:
                    params[name] = simple(
                        mel.get_material_instance_vector_parameter_value(mi, name))
                except Exception:
                    pass
            for name in mel.get_texture_parameter_names(mi):
                try:
                    params[name] = simple(
                        mel.get_material_instance_texture_parameter_value(mi, name))
                except Exception:
                    pass
        except Exception:
            params = {"error": traceback.format_exc()}
        _res["material_instances"][pkg] = {"class": cls, "parameters": params,
                                           "parent": simple(mi.get_editor_property("parent"))
                                           if _has(mi, "parent") else None}

    # ---- material parameter names of the two master materials ------------
    _res["master_materials"] = {}
    for pkg in ("/Plugin_BaseShowcaseMap/Map_Showcase/Mat_Land/M_Showcase",
                "/Plugin_BaseShowcaseMap/Map_Showcase/PP/M_PP_ChromaticAberration"):
        mat = eal.load_asset(pkg)
        if mat is None:
            continue
        try:
            _res["master_materials"][pkg] = {
                "scalars": list(mel.get_scalar_parameter_names(mat)),
                "vectors": list(mel.get_vector_parameter_names(mat)),
                "textures": [simple(t) for t in mel.get_texture_parameter_names(mat)],
                "blend_mode": simple(mat.get_editor_property("blend_mode")),
                "shading_model": simple(mat.get_editor_property("shading_model")),
                "two_sided": simple(mat.get_editor_property("two_sided")),
            }
        except Exception:
            _res["master_materials"][pkg] = {"error": traceback.format_exc()}

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(_res, fh, indent=2, ensure_ascii=False)
    log("wrote " + OUT)
    log(json.dumps(_res, ensure_ascii=False))


def _has(obj, name):
    try:
        obj.get_editor_property(name)
        return True
    except Exception:
        return False


try:
    main()
except Exception:
    log("FATAL\n" + traceback.format_exc())
