# -*- coding: utf-8 -*-
r"""
Dump every render-relevant parameter of the default level, so the README can state what the
template actually ships instead of what some script once intended to set.

Run:
  UnrealEditor-Cmd.exe D:\UE_BaseShowcaseMap\UE_BaseShowcaseMap.uproject \
      -run=pythonscript -script="D:\UE_BaseShowcaseMap\Scripts\dump_showcase_params.py" \
      -unattended -nosplash -stdout -NoAnalytics

Writes Saved/showcase_params.json and logs the same object.
"""

import json
import os
import time
import traceback

import unreal

OUT = os.path.join(r"D:\UE_BaseShowcaseMap", "Saved", "showcase_params.json")

_result = {}
_log_lines = []


def log(msg):
    _log_lines.append(str(msg))
    unreal.log("[DUMP] " + str(msg))


def simple(v):
    """Whatever a property returns, turn it into something JSON can hold."""
    if isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, unreal.Vector):
        return [round(v.x, 6), round(v.y, 6), round(v.z, 6)]
    if isinstance(v, unreal.Rotator):
        return [round(v.pitch, 6), round(v.yaw, 6), round(v.roll, 6)]
    if isinstance(v, unreal.LinearColor):
        return [round(v.r, 6), round(v.g, 6), round(v.b, 6), round(v.a, 6)]
    if isinstance(v, unreal.Color):
        return [v.r, v.g, v.b, v.a]
    try:
        path = v.get_path_name()
        return path
    except Exception:
        pass
    s = str(v)
    return s if len(s) <= 120 else s[:117] + "..."


def read(obj, name):
    try:
        return simple(obj.get_editor_property(name))
    except Exception as exc:
        return "<err: {}>".format(exc)


def dump_struct(obj, skip_prefixes=("_",)):
    """Every readable property of a struct-like unreal object."""
    out = {}
    for name in dir(obj):
        if name.startswith("_"):
            continue
        if any(name.startswith(p) for p in skip_prefixes):
            continue
        try:
            v = obj.get_editor_property(name)
        except Exception:
            continue
        out[name] = simple(v)
    return out


def actors():
    return list(unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors())


LEVEL_PATH = "/Plugin_BaseShowcaseMap/Map_Showcase/Map_Showcase"


def ensure_level():
    """A -run=pythonscript commandlet boots into /Temp/Untitled, not the startup map."""
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    world = ues.get_editor_world()
    path = world.get_path_name() if world else ""
    log("initial world = {}".format(path or "<none>"))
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
    raise RuntimeError("level did not load, current world = {}".format(path))


def main():
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    world_path = ensure_level()
    _result["world"] = world_path
    world = ues.get_editor_world()
    log("world = {}".format(world_path))
    _result["project_settings"] = {}

    # ---- actor inventory -------------------------------------------------
    all_actors = actors()
    counts = {}
    for a in all_actors:
        n = a.get_class().get_name()
        counts[n] = counts.get(n, 0) + 1
    _result["actor_counts"] = dict(sorted(counts.items(), key=lambda kv: -kv[1]))
    _result["actor_labels"] = []
    for a in all_actors:
        try:
            _result["actor_labels"].append([a.get_class().get_name(), a.get_actor_label(),
                                            simple(a.get_actor_location())])
        except Exception:
            pass
    log("actors = {}".format(len(all_actors)))

    # ---- world settings --------------------------------------------------
    try:
        ws = world.get_world_settings()
        _result["world_settings"] = {
            "kill_z": read(ws, "kill_z"),
            "global_gravity": read(ws, "global_gravity"),
            "default_game_mode": read(ws, "default_game_mode"),
            "world_to_meters": read(ws, "world_to_meters"),
            "enable_world_bounds_checks": read(ws, "enable_world_bounds_checks"),
        }
    except Exception:
        _result["world_settings"] = {"error": traceback.format_exc()}

    # ---- post process volumes -------------------------------------------
    _result["post_process_volumes"] = []
    for v in all_actors:
        if not isinstance(v, unreal.PostProcessVolume):
            continue
        entry = {
            "label": read(v, "actor_label"),
            "enabled": read(v, "enabled"),
            "unbound": read(v, "unbound"),
            "priority": read(v, "priority"),
            "blend_radius": read(v, "blend_radius"),
        }
        try:
            settings = v.get_editor_property("settings")
            entry["settings"] = dump_struct(settings)
        except Exception:
            entry["settings"] = {"error": traceback.format_exc()}
        _result["post_process_volumes"].append(entry)

    # ---- lights + fog ----------------------------------------------------
    _result["lights"] = []
    for a in all_actors:
        if isinstance(a, (unreal.SkyLight, unreal.DirectionalLight, unreal.PointLight,
                          unreal.SpotLight, unreal.RectLight)):
            lc = read(a, "light_component")
            entry = {"class": a.get_class().get_name(), "label": read(a, "actor_label"),
                     "location": read(a, "actor_location"), "rotation": read(a, "actor_rotation")}
            for prop in ("intensity", "light_color", "temperature", "use_temperature",
                         "mobility", "cast_shadows", "indirect_lighting_intensity"):
                try:
                    comp = a.get_editor_property("light_component")
                    entry[prop] = read(comp, prop)
                except Exception:
                    pass
            if isinstance(a, unreal.SkyLight):
                try:
                    comp = a.get_editor_property("light_component")
                    for prop in ("source_type", "cubemap", "real_time_capture", "intensity",
                                 "light_color", "lower_hemisphere_is_black",
                                 "lower_hemisphere_color", "atmosphere_sun_light",
                                 "affects_world", "mobility"):
                        entry[prop] = read(comp, prop)
                except Exception:
                    pass
            _result["lights"].append(entry)

    _result["fog"] = []
    for a in all_actors:
        if isinstance(a, unreal.ExponentialHeightFog):
            entry = {"label": read(a, "actor_label"), "location": read(a, "actor_location")}
            try:
                comp = a.get_editor_property("component")
                for prop in ("fog_density", "fog_height_falloff", "fog_inscattering_luminance",
                             "directional_inscattering_luminance",
                             "directional_inscattering_exponent",
                             "directional_inscattering_start_distance", "fog_max_opacity",
                             "start_distance", "enable_volumetric_fog", "fog_radial_inscattering",
                             "skylight_volumetric_scattering_intensity"):
                    entry[prop] = read(comp, prop)
            except Exception:
                entry["error"] = traceback.format_exc()
            _result["fog"].append(entry)

    # ---- landscape -------------------------------------------------------
    _result["landscapes"] = []
    for a in all_actors:
        if isinstance(a, unreal.Landscape) or isinstance(a, unreal.LandscapeStreamingProxy):
            entry = {"class": a.get_class().get_name(), "label": read(a, "actor_label"),
                     "scale": read(a, "actor_scale3d"), "location": read(a, "actor_location")}
            for prop in ("landscape_material", "landscape_hole_material", "component_size_quads",
                         "section_size_quads", "quads_per_section", "min_component_size_quads"):
                entry[prop] = read(a, prop)
            try:
                entry["spline_points"] = len(a.get_editor_property("spline_points"))
            except Exception:
                pass
            _result["landscapes"].append(entry)

    # ---- material instances in the level ---------------------------------
    _result["material_instances"] = {}
    candidates = set()
    for a in all_actors:
        for comp_class in (unreal.StaticMeshComponent,):
            try:
                comps = a.get_components_by_class(comp_class)
            except Exception:
                continue
            for c in comps:
                for i in range(8):
                    try:
                        m = c.get_material(i)
                    except Exception:
                        m = None
                    if m is not None:
                        candidates.add(m.get_path_name())
    mel = unreal.MaterialEditingLibrary
    for path in sorted(candidates):
        try:
            mi = unreal.EditorAssetLibrary.load_asset(path)
        except Exception:
            continue
        if mi is None:
            continue
        info = {"class": mi.get_class().get_name()}
        try:
            scalars = mel.get_scalar_parameter_names(mi)
            vectors = mel.get_vector_parameter_names(mi)
            textures = mel.get_texture_parameter_names(mi)
        except Exception:
            scalars, vectors, textures = [], [], []
        params = {}
        for name in scalars:
            try:
                params[name] = round(float(mel.get_material_instance_scalar_parameter_value(mi, name)), 6)
            except Exception:
                pass
        for name in vectors:
            try:
                v = mel.get_material_instance_vector_parameter_value(mi, name)
                params[name] = [round(v.r, 6), round(v.g, 6), round(v.b, 6), round(v.a, 6)]
            except Exception:
                pass
        for name in textures:
            try:
                t = mel.get_material_instance_texture_parameter_value(mi, name)
                params[name] = t.get_path_name() if t else None
            except Exception:
                pass
        info["parameters"] = params
        _result["material_instances"][path] = info

    # ---- the plugin's own content inventory ------------------------------
    try:
        reg = unreal.AssetRegistryHelpers.get_asset_registry()
        reg.search_all_assets(True)
        mine = []
        for d in reg.get_all_assets(True):
            pkg = str(d.package_name)
            if pkg.startswith("/Plugin_BaseShowcaseMap/"):
                mine.append([pkg, str(d.asset_class_path.asset_name)])
        _result["plugin_assets"] = sorted(mine)
    except Exception:
        _result["plugin_assets"] = ["<err: " + traceback.format_exc() + ">"]

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(_result, fh, indent=2, ensure_ascii=False)
    log("wrote " + OUT)
    log("---BEGIN JSON---")
    log(json.dumps(_result, ensure_ascii=False))
    log("---END JSON---")


try:
    main()
except Exception:
    log("FATAL\n" + traceback.format_exc())
