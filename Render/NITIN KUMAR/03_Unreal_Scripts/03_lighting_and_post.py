"""
03_lighting_and_post.py  -  Stage 3: studio lighting, atmosphere, post-processing
================================================================================
Replaces the temporary work light with a photographic studio rig:
  * Key  (large soft rect light, front-left, warm-white)
  * Fill (soft rect, right, cool, low)        -> controls contrast ratio
  * Top  (soft overhead rect)                  -> sheen on the cam cover
  * Rim Left / Rim Right (hard spots behind)   -> separates the silhouette from black
  * Floor Pool (spot from above)               -> grounds the engine with a shadow
  * Title spot (lighting channel 1 only)       -> reveals the title in the last shot
  * 4 Combustion lights (point lights inside each cylinder, attached to the engine)
Plus exponential height fog with volumetric fog (light beams) and an unbound
Post Process Volume: locked exposure (so animated lights never "pump"),
Lumen GI + reflections, bloom, vignette, subtle grain and chromatic aberration.
All intensities are physical units (candela) -> see LIGHTS in f21ga_anim.py.
"""
import os
import sys
import importlib

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = r"C:\F21GA_Part2_Unreal_Kit\03_Unreal_Scripts"
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import unreal
import f21ga_anim as A
import f21ga_ue as U
importlib.reload(A)
importlib.reload(U)


def setp(obj, prop, value, setter=None):
    if value is None:
        U.warn(f"{prop}: value not available in this engine version - skipped")
        return
    if setter and hasattr(obj, setter):
        try:
            getattr(obj, setter)(value)
            return
        except Exception:
            pass
    try:
        obj.set_editor_property(prop, value)
    except Exception as e:
        U.warn(f"{obj.get_name()}.{prop}: {e}")


def light_channels(comp, c0, c1):
    try:
        comp.set_lighting_channels(c0, c1, False)
    except Exception:
        try:
            ch = comp.get_editor_property("lighting_channels")
            ch.set_editor_property("channel0", c0)
            ch.set_editor_property("channel1", c1)
            comp.set_editor_property("lighting_channels", ch)
        except Exception as e:
            U.warn(f"light channels: {e}")


def make_light(name, spec):
    cls = {"rect": unreal.RectLight, "spot": unreal.SpotLight, "point": unreal.PointLight}[spec["type"]]
    pitch, yaw = A.look_at_rotator(spec["loc"], spec["aim"]) if "aim" in spec else (0, 0)
    a = U.spawn_class(cls, name, spec["loc"], (pitch, yaw, 0), "F21GA/Lights")
    U.set_movable(a)
    c = a.light_component
    setp(c, "intensity_units", U.enum("LightUnits.CANDELAS"))
    setp(c, "intensity", spec["cd"] * U.LIGHT_SCALE, "set_intensity")
    setp(c, "use_temperature", True, "set_use_temperature")
    setp(c, "temperature", float(spec["kelvin"]), "set_temperature")
    setp(c, "attenuation_radius", 2500.0, "set_attenuation_radius")
    setp(c, "cast_shadows", True, "set_cast_shadows")
    vol = {"LGT_Rim_Left": 1.6, "LGT_Rim_Right": 1.4, "LGT_FloorPool": 0.8}.get(name, 0.2)
    setp(c, "volumetric_scattering_intensity", vol, "set_volumetric_scattering_intensity")
    if spec["type"] == "rect":
        setp(c, "source_width", float(spec["size"][0]), "set_source_width")
        setp(c, "source_height", float(spec["size"][1]), "set_source_height")
        setp(c, "barn_door_angle", 45.0, "set_barn_door_angle")
        setp(c, "barn_door_length", 15.0, "set_barn_door_length")
    if spec["type"] == "spot":
        outer = spec["cone"] / 2.0
        setp(c, "outer_cone_angle", outer, "set_outer_cone_angle")
        setp(c, "inner_cone_angle", outer * 0.55, "set_inner_cone_angle")
        setp(c, "source_radius", 3.0, "set_source_radius")
    ch1 = spec.get("channel", 0) == 1
    light_channels(c, not ch1, ch1)
    return a


def main():
    U.log("Stage 3 - lighting & post. Engine " + U.engine_version())
    man = U.load_manifest()
    owned = set(A.LIGHTS) | {f"LGT_Combustion_{i+1}" for i in range(4)} | {"FOG_F21GA", "PPV_F21GA"}
    n = U.delete_actors(lambda l: l in owned or l.startswith("TEMP_"))
    U.log(f"Removed {n} old/temporary lights")

    for name, spec in A.LIGHTS.items():
        make_light(name, spec)
        U.log(f"   + {name} ({spec['type']}, {spec['cd']} cd, {spec['kelvin']} K)")

    root = U.find_actor("ENGINE_ROOT")
    for i, loc in enumerate(man["combustion_light_ue"]):
        a = U.spawn_class(unreal.PointLight, f"LGT_Combustion_{i+1}", loc, (0, 0, 0), "F21GA/Lights")
        U.set_movable(a)
        c = a.light_component
        setp(c, "intensity_units", U.enum("LightUnits.CANDELAS"))
        setp(c, "intensity", 0.0, "set_intensity")             # animated by the sequence
        setp(c, "use_temperature", False, "set_use_temperature")
        r, g, b = A.COMBUSTION_RGB
        setp(c, "light_color", unreal.Color(r=int(255 * r), g=int(255 * g), b=int(255 * b), a=255), "set_light_color")
        setp(c, "attenuation_radius", 32.0, "set_attenuation_radius")
        setp(c, "source_radius", 1.2, "set_source_radius")
        setp(c, "volumetric_scattering_intensity", 0.0, "set_volumetric_scattering_intensity")
        light_channels(c, True, False)
        if root:
            U.attach(a, root)

    # ---- atmosphere ---------------------------------------------------------
    if U.FOG_DENSITY > 0:
        fog = U.spawn_class(unreal.ExponentialHeightFog, "FOG_F21GA", (0, 0, -75), (0, 0, 0), "F21GA/Atmosphere")
        fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
        for prop, val in (("fog_density", U.FOG_DENSITY), ("fog_height_falloff", 0.02), ("fog_max_opacity", 1.0),
                          ("start_distance", 0.0), ("volumetric_fog", True),
                          ("volumetric_fog_scattering_distribution", 0.55),
                          ("volumetric_fog_extinction_scale", 1.0), ("volumetric_fog_distance", 2500.0)):
            setp(fc, prop, val)
        for prop in ("fog_inscattering_luminance", "fog_inscattering_color"):
            try:
                fc.set_editor_property(prop, unreal.LinearColor(0.0015, 0.0016, 0.002, 1.0))
                break
            except Exception:
                pass
        try:
            fc.set_editor_property("volumetric_fog_albedo", unreal.Color(r=230, g=230, b=230, a=255))
        except Exception:
            pass

    # ---- post process -------------------------------------------------------
    ppv = U.spawn_class(unreal.PostProcessVolume, "PPV_F21GA", (0, 0, 0), (0, 0, 0), "F21GA/Atmosphere")
    setp(ppv, "unbound", True)
    s = ppv.get_editor_property("settings")
    extended = True
    try:
        extended = unreal.SystemLibrary.get_console_variable_bool_value(
            "r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange")
    except Exception:
        pass
    ev = U.EXPOSURE_EV100
    lum = ev if extended else (2.0 ** ev) * 0.125     # EV100 units if the extended range is on
    wanted = [
        ("auto_exposure_method", U.enum("AutoExposureMethod.AEM_HISTOGRAM")),
        ("auto_exposure_min_brightness", lum), ("auto_exposure_max_brightness", lum),
        ("auto_exposure_bias", 0.0),
        ("bloom_intensity", 0.55), ("vignette_intensity", 0.45),
        ("film_grain_intensity", 0.06), ("scene_fringe_intensity", 0.25),
        ("motion_blur_amount", 0.45), ("motion_blur_max", 3.0),
        ("dynamic_global_illumination_method", U.enum("DynamicGlobalIlluminationMethod.LUMEN")),
        ("reflection_method", U.enum("ReflectionMethod.LUMEN")),
        ("lumen_final_gather_quality", 2.0), ("lumen_reflection_quality", 2.0),
        ("color_saturation", unreal.Vector4(1.06, 1.06, 1.06, 1.0)),
        ("color_contrast", unreal.Vector4(1.08, 1.08, 1.08, 1.0)),
        ("ambient_occlusion_intensity", 0.6),
    ]
    for prop, val in wanted:
        if val is None:
            U.warn(f"post process {prop}: not available in this engine version - skipped")
            continue
        try:
            s.set_editor_property("override_" + prop, True)
            s.set_editor_property(prop, val)
        except Exception as e:
            U.warn(f"post process {prop}: {e}")
    ppv.set_editor_property("settings", s)
    U.log(f"Exposure locked at EV100 {ev} (edit EXPOSURE_EV100 in f21ga_ue.py and re-run to change)")

    U.save_all()
    U.log("Stage 3 complete. Screenshot the lit engine (this is your 'lighting fixed' evidence).")
    U.log("Next: 04_sequence_v1_draft.py")


main()
