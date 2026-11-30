"""
f21ga_ue.py  -  shared Unreal Engine helpers for the F21GA Part 2 scripts
=======================================================================
Written for Unreal Engine 5.8 (tested API names against the 5.8 Python docs),
with fallbacks for 5.3 - 5.7. Every optional step is wrapped so that one
renamed property only prints a warning instead of stopping the whole build.

You normally do NOT run this file. The numbered scripts import it.
"""
import json
import math
import os
import sys

import unreal

# =============================================================================
# CONFIG - edit here if needed
# =============================================================================
try:
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
except NameError:
    SCRIPT_DIR = r"C:\F21GA_Part2_Unreal_Kit\03_Unreal_Scripts"     # fallback - edit if needed
KIT_DIR = os.path.dirname(SCRIPT_DIR)
EXPORT_DIR = os.path.join(KIT_DIR, "02_Export")
TEX_SRC_DIR = os.path.join(EXPORT_DIR, "Textures")
RENDER_DIR = os.path.join(KIT_DIR, "08_Renders")

ROOT = "/Game/F21GA"
MESH_DIR = ROOT + "/Meshes"
TEX_DIR = ROOT + "/Textures"
MAT_DIR = ROOT + "/Materials"
MAP_PATH = ROOT + "/Maps/Engine_Showcase"
SEQ_DIR = ROOT + "/Cinematics"
SEQ_V1 = "LS_Engine_V1_Draft"
SEQ_V2 = "LS_Engine_V2_Final"

EXPOSURE_EV100 = 3.0      # lower = brighter image. Try 2.0 if too dark, 4.0 if too bright.
LIGHT_SCALE = 1.0         # multiplies every studio light
FOG_DENSITY = 0.12        # volumetric "god ray" haze. 0 = off.
EMISSIVE_BOOST = 25.0     # display-ring glow

TAG = "F21GA"


def log(msg):
    unreal.log("[F21GA] " + str(msg))


def warn(msg):
    unreal.log_warning("[F21GA] " + str(msg))


def err(msg):
    unreal.log_error("[F21GA] " + str(msg))


def try_do(desc, fn, *a, **k):
    """Run fn(*a) and turn any failure into a warning. Pass a lambda when even
    looking up the method might fail on another engine version."""
    try:
        return fn(*a, **k)
    except Exception as e:      # noqa
        warn(f"{desc} skipped: {e}")
        return None


def engine_version():
    try:
        return unreal.SystemLibrary.get_engine_version()
    except Exception:
        return "unknown"


# =============================================================================
# Manifest written by the Blender script
# =============================================================================
def load_manifest():
    path = os.path.join(EXPORT_DIR, "rig_manifest.json")
    if not os.path.exists(path):
        raise RuntimeError(f"rig_manifest.json not found at {path}. Is the kit folder intact?")
    with open(path, "r") as f:
        return json.load(f)


# =============================================================================
# Subsystems (5.x) with fallbacks
# =============================================================================
def actor_sub():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def level_sub():
    return unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def asset_tools():
    return unreal.AssetToolsHelpers.get_asset_tools()


EAL = getattr(unreal, "EditorAssetLibrary", None)      # needs the Editor Scripting Utilities plugin


def enum(path):
    """Safe enum lookup, e.g. enum("LightUnits.CANDELAS") -> value or None."""
    obj = unreal
    for part in path.split("."):
        obj = getattr(obj, part, None)
        if obj is None:
            return None
    return obj


def editor_world():
    try:
        return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    except Exception:
        return unreal.EditorLevelLibrary.get_editor_world()


def console(cmd):
    try:
        unreal.SystemLibrary.execute_console_command(editor_world(), cmd)
    except Exception as e:
        warn(f"console '{cmd}' failed: {e}")


def ensure_dir(path):
    if not EAL.does_directory_exist(path):
        EAL.make_directory(path)


def save_all():
    try:
        level_sub().save_current_level()
    except Exception as e:
        warn(f"save level: {e}")
    try:
        EAL.save_directory(ROOT, only_if_is_dirty=True, recursive=True)
    except Exception as e:
        warn(f"save assets: {e}")


# =============================================================================
# Level
# =============================================================================
def open_or_create_level():
    ls = level_sub()
    ensure_dir(ROOT + "/Maps")
    if EAL.does_asset_exist(MAP_PATH):
        ls.load_level(MAP_PATH)
        log(f"Loaded level {MAP_PATH}")
    else:
        ls.new_level(MAP_PATH)
        log(f"Created empty level {MAP_PATH}")


def all_actors():
    return actor_sub().get_all_level_actors()


def find_actor(label):
    for a in all_actors():
        try:
            if a.get_actor_label() == label:
                return a
        except Exception:
            pass
    return None


def delete_actors(predicate):
    n = 0
    for a in list(all_actors()):
        try:
            if predicate(a.get_actor_label()):
                actor_sub().destroy_actor(a)
                n += 1
        except Exception:
            pass
    return n


def set_movable(actor):
    try:
        actor.root_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    except Exception as e:
        warn(f"mobility {actor.get_actor_label()}: {e}")


def spawn_class(cls, label, loc=(0, 0, 0), rot=(0, 0, 0), folder="F21GA"):
    """rot = (pitch, yaw, roll) in degrees."""
    a = actor_sub().spawn_actor_from_class(cls, unreal.Vector(*loc),
                                          unreal.Rotator(roll=rot[2], pitch=rot[0], yaw=rot[1]))
    a.set_actor_label(label)
    try_do("folder", lambda: a.set_folder_path(folder))
    try:
        a.tags = [TAG]
    except Exception:
        pass
    return a


def spawn_mesh(mesh, label, loc, scale=1.0, folder="F21GA/Engine"):
    a = actor_sub().spawn_actor_from_object(mesh, unreal.Vector(*loc), unreal.Rotator(roll=0, pitch=0, yaw=0))
    a.set_actor_label(label)
    try_do("folder", lambda: a.set_folder_path(folder))
    if abs(scale - 1.0) > 1e-6:
        a.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    set_movable(a)
    try:
        a.tags = [TAG]
    except Exception:
        pass
    return a


def attach(child, parent):
    rule = unreal.AttachmentRule.KEEP_WORLD
    child.attach_to_actor(parent, "", rule, rule, rule, False)


# =============================================================================
# Asset lookup (works with legacy FBX importer AND Interchange names)
# =============================================================================
def norm_name(n):
    n = str(n).split(".")[-1].split("/")[-1]
    low = n.lower()
    for pre in ("sm_", "mi_", "m_"):
        while low.startswith(pre):
            low = low[len(pre):]
    return low


def list_assets(folder):
    if not EAL.does_directory_exist(folder):
        return []
    return EAL.list_assets(folder, recursive=True, include_folder=False)


def find_static_mesh(name, folders=(MESH_DIR, "/Game")):
    key = norm_name(name)
    for folder in folders:
        for p in list_assets(folder):
            if norm_name(p) == key:
                a = EAL.load_asset(p)
                if isinstance(a, unreal.StaticMesh):
                    return a
    return None


# =============================================================================
# Import helpers
# =============================================================================
def import_tasks(files, dest, options=None):
    tasks = []
    for f in files:
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", f)
        t.set_editor_property("destination_path", dest)
        t.set_editor_property("automated", True)
        t.set_editor_property("save", True)
        t.set_editor_property("replace_existing", True)
        if options is not None:
            t.set_editor_property("options", options)
        tasks.append(t)
    asset_tools().import_asset_tasks(tasks)
    out = []
    for t in tasks:
        try:
            out += list(t.get_editor_property("imported_object_paths"))
        except Exception:
            pass
    return out


def legacy_fbx_options():
    """FBX options that keep Blender pivots and imported normals."""
    o = unreal.FbxImportUI()
    for k, v in (("import_mesh", True), ("import_as_skeletal", False), ("import_materials", True),
                 ("import_textures", False), ("import_animations", False),
                 ("automated_import_should_detect_type", False)):
        try_do(k, o.set_editor_property, k, v)
    try_do("mesh_type", lambda: o.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH))
    sm = o.get_editor_property("static_mesh_import_data")
    for k, v in (("combine_meshes", False), ("transform_vertex_to_absolute", False), ("bake_pivot_in_vertex", False),
                 ("generate_lightmap_u_vs", True), ("auto_generate_collision", False), ("convert_scene", True),
                 ("force_front_x_axis", False), ("convert_scene_unit", False), ("import_uniform_scale", 1.0),
                 ("build_nanite", False), ("remove_degenerates", True)):
        try_do(k, sm.set_editor_property, k, v)
    try_do("normals", lambda: sm.set_editor_property("normal_import_method",
                                                    unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS))
    o.set_editor_property("static_mesh_import_data", sm)
    return o


def import_fbx_files():
    """Scripted import (used automatically if the meshes are not found)."""
    ensure_dir(MESH_DIR)
    cvar = "Interchange.FeatureFlags.Import.FBX"
    was_on = None
    try:
        was_on = unreal.SystemLibrary.get_console_variable_bool_value(cvar)
    except Exception:
        pass
    console(f"{cvar} 0")        # use the classic FBX importer so the options below apply
    files = [os.path.join(EXPORT_DIR, "Engine_Assembly.fbx"), os.path.join(EXPORT_DIR, "Studio_Set.fbx")]
    paths = import_tasks(files, MESH_DIR, legacy_fbx_options())
    if was_on:
        console(f"{cvar} 1")
    log(f"Imported {len(paths)} assets from FBX")
    return paths


def import_textures():
    ensure_dir(TEX_DIR)
    files = [os.path.join(TEX_SRC_DIR, f) for f in sorted(os.listdir(TEX_SRC_DIR)) if f.lower().endswith(".png")]
    import_tasks(files, TEX_DIR)
    tex = {}
    for f in files:
        name = os.path.splitext(os.path.basename(f))[0]
        t = EAL.load_asset(f"{TEX_DIR}/{name}")
        if t is None:
            warn(f"texture {name} missing after import")
            continue
        try_do("srgb", t.set_editor_property, "srgb", False)
        if name.endswith("_N"):
            try_do("normal compression", lambda: t.set_editor_property(
                "compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP))
            # Blender normal maps are OpenGL (+Y), Unreal expects DirectX (-Y)
            try_do("flip green", t.set_editor_property, "flip_green_channel", True)
        EAL.save_loaded_asset(t)
        tex[name] = t
    log(f"Textures ready: {sorted(tex)}")
    return tex


# =============================================================================
# Materials
# =============================================================================
# name: base (linear), metallic, roughness, rough variation, normal tex, normal strength, rough tex, emissive
MATS = {
    "CastIron":      ((0.105, 0.105, 0.11), 0.85, 0.58, 0.25, "T_CastIron_N", 0.8, "T_Noise_Rough", 0.0),
    "BoreLiner":     ((0.62, 0.62, 0.64), 1.0, 0.16, 0.08, "T_Brushed_N", 0.3, "T_Brushed_Rough", 0.0),
    "SectionRed":    ((0.50, 0.022, 0.018), 0.0, 0.38, 0.06, None, 0.0, "T_Noise_Rough", 0.0),
    "AluCast":       ((0.58, 0.58, 0.60), 1.0, 0.42, 0.22, "T_CastIron_N", 0.45, "T_Noise_Rough", 0.0),
    "AluPolished":   ((0.86, 0.86, 0.88), 1.0, 0.10, 0.05, "T_Brushed_N", 0.35, "T_Brushed_Rough", 0.0),
    "SteelPolished": ((0.72, 0.72, 0.74), 1.0, 0.08, 0.04, "T_Brushed_N", 0.25, "T_Brushed_Rough", 0.0),
    "SteelForged":   ((0.33, 0.33, 0.35), 1.0, 0.34, 0.20, "T_CastIron_N", 0.35, "T_Noise_Rough", 0.0),
    "PistonAlu":     ((0.70, 0.70, 0.72), 1.0, 0.26, 0.14, "T_Brushed_N", 0.4, "T_Noise_Rough", 0.0),
    "RingSteel":     ((0.18, 0.18, 0.19), 1.0, 0.22, 0.06, None, 0.0, "T_Noise_Rough", 0.0),
    "Bearing":       ((0.80, 0.55, 0.28), 1.0, 0.20, 0.08, None, 0.0, "T_Noise_Rough", 0.0),
    "RedPaint":      ((0.30, 0.010, 0.010), 0.0, 0.24, 0.10, None, 0.0, "T_Noise_Rough", 0.0),
    "Gold":          ((0.85, 0.62, 0.22), 1.0, 0.22, 0.10, "T_Brushed_N", 0.3, "T_Noise_Rough", 0.0),
    "BlackPlastic":  ((0.025, 0.025, 0.028), 0.0, 0.45, 0.15, None, 0.0, "T_Noise_Rough", 0.0),
    "Rubber":        ((0.03, 0.03, 0.032), 0.0, 0.75, 0.10, "T_Fabric_N", 0.6, "T_Noise_Rough", 0.0),
    "HeatSteel":     ((0.45, 0.36, 0.34), 1.0, 0.30, 0.25, "T_Brushed_N", 0.3, "T_Noise_Rough", 0.0),
    "Oil":           ((0.20, 0.10, 0.015), 0.0, 0.04, 0.0, None, 0.0, "T_Noise_Rough", 0.0),
    "FloorDark":     ((0.018, 0.018, 0.02), 0.0, 0.20, 0.30, None, 0.0, "T_Floor_Rough", 0.0),
    "RingGlow":      ((1.0, 0.55, 0.20), 0.0, 0.5, 0.0, None, 0.0, "T_Noise_Rough", 1.0),
    "TitleWhite":    ((0.80, 0.80, 0.80), 0.0, 0.45, 0.05, None, 0.0, "T_Noise_Rough", 0.0),
}


def build_master_material(textures):
    """M_F21GA_Master: BaseColor x grime, Metallic, Roughness +/- texture variation,
    normal map with strength control, emissive. All values are parameters."""
    ensure_dir(MAT_DIR)
    path = f"{MAT_DIR}/M_F21GA_Master"
    MEL = unreal.MaterialEditingLibrary
    if EAL.does_asset_exist(path):
        mat = EAL.load_asset(path)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = asset_tools().create_asset("M_F21GA_Master", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())

    def E(cls, x, y):
        return MEL.create_material_expression(mat, cls, x, y)

    def scalar(name, val, x, y):
        e = E(unreal.MaterialExpressionScalarParameter, x, y)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("default_value", val)
        return e

    def vector(name, rgb, x, y):
        e = E(unreal.MaterialExpressionVectorParameter, x, y)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("default_value", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        return e

    base = vector("BaseColor", (0.5, 0.5, 0.5), -1100, -500)
    metal = scalar("Metallic", 1.0, -400, -300)
    rough = scalar("Roughness", 0.4, -1100, -150)
    rvar = scalar("RoughnessVariation", 0.2, -1100, -60)
    dirt = scalar("DirtAmount", 0.35, -1100, -380)
    tiling = scalar("Tiling", 1.0, -1700, 100)
    nstr = scalar("NormalStrength", 0.5, -1100, 380)
    ecol = vector("EmissiveColor", (0, 0, 0), -700, 600)
    estr = scalar("EmissiveStrength", 0.0, -700, 760)

    uv = E(unreal.MaterialExpressionTextureCoordinate, -1700, 0)
    uvm = E(unreal.MaterialExpressionMultiply, -1500, 0)
    MEL.connect_material_expressions(uv, "", uvm, "A")
    MEL.connect_material_expressions(tiling, "", uvm, "B")

    rtex = E(unreal.MaterialExpressionTextureSampleParameter2D, -1300, -250)
    rtex.set_editor_property("parameter_name", "RoughnessMap")
    if "T_Noise_Rough" in textures:
        rtex.set_editor_property("texture", textures["T_Noise_Rough"])
    try_do("sampler", lambda: rtex.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR))
    MEL.connect_material_expressions(uvm, "", rtex, "UVs")

    # roughness = saturate(Roughness + (tex - 0.5) * RoughnessVariation)
    sub = E(unreal.MaterialExpressionSubtract, -900, -200)
    sub.set_editor_property("const_b", 0.5)
    MEL.connect_material_expressions(rtex, "R", sub, "A")
    mul = E(unreal.MaterialExpressionMultiply, -750, -200)
    MEL.connect_material_expressions(sub, "", mul, "A")
    MEL.connect_material_expressions(rvar, "", mul, "B")
    add = E(unreal.MaterialExpressionAdd, -600, -200)
    MEL.connect_material_expressions(mul, "", add, "A")
    MEL.connect_material_expressions(rough, "", add, "B")
    sat = E(unreal.MaterialExpressionSaturate, -450, -200)
    MEL.connect_material_expressions(add, "", sat, "")

    # base colour x lerp(1, tex*1.3, DirtAmount)  (subtle grime / variation)
    gm = E(unreal.MaterialExpressionMultiply, -900, -420)
    gm.set_editor_property("const_b", 1.3)
    MEL.connect_material_expressions(rtex, "R", gm, "A")
    glerp = E(unreal.MaterialExpressionLinearInterpolate, -750, -420)
    glerp.set_editor_property("const_a", 1.0)
    MEL.connect_material_expressions(gm, "", glerp, "B")
    MEL.connect_material_expressions(dirt, "", glerp, "Alpha")
    bmul = E(unreal.MaterialExpressionMultiply, -500, -480)
    MEL.connect_material_expressions(base, "", bmul, "A")
    MEL.connect_material_expressions(glerp, "", bmul, "B")

    # normal = lerp(flat, map, NormalStrength)
    ntex = E(unreal.MaterialExpressionTextureSampleParameter2D, -1300, 250)
    ntex.set_editor_property("parameter_name", "NormalMap")
    if "T_CastIron_N" in textures:
        ntex.set_editor_property("texture", textures["T_CastIron_N"])
    try_do("sampler", lambda: ntex.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL))
    MEL.connect_material_expressions(uvm, "", ntex, "UVs")
    flat = E(unreal.MaterialExpressionConstant3Vector, -1100, 200)
    flat.set_editor_property("constant", unreal.LinearColor(0, 0, 1, 1))
    nl = E(unreal.MaterialExpressionLinearInterpolate, -800, 250)
    MEL.connect_material_expressions(flat, "", nl, "A")
    MEL.connect_material_expressions(ntex, "RGB", nl, "B")
    MEL.connect_material_expressions(nstr, "", nl, "Alpha")

    em = E(unreal.MaterialExpressionMultiply, -450, 650)
    MEL.connect_material_expressions(ecol, "", em, "A")
    MEL.connect_material_expressions(estr, "", em, "B")

    MEL.connect_material_property(bmul, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(sat, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(nl, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    log("Master material built: " + path)
    return mat


def build_material_instances(master, textures):
    MEL = unreal.MaterialEditingLibrary
    out = {}
    for name, (base, metal, rough, var, ntex, nstr, rtex, emis) in MATS.items():
        path = f"{MAT_DIR}/MI_{name}"
        if EAL.does_asset_exist(path):
            mi = EAL.load_asset(path)
        else:
            mi = asset_tools().create_asset(f"MI_{name}", MAT_DIR, unreal.MaterialInstanceConstant,
                                            unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, master)
        MEL.set_material_instance_vector_parameter_value(mi, "BaseColor", unreal.LinearColor(base[0], base[1], base[2], 1))
        MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", metal)
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", rough)
        MEL.set_material_instance_scalar_parameter_value(mi, "RoughnessVariation", var)
        MEL.set_material_instance_scalar_parameter_value(mi, "DirtAmount", 0.35 if metal > 0.5 else 0.15)
        MEL.set_material_instance_scalar_parameter_value(mi, "NormalStrength", nstr if ntex else 0.0)
        MEL.set_material_instance_scalar_parameter_value(mi, "Tiling", 1.0)
        if ntex and ntex in textures:
            MEL.set_material_instance_texture_parameter_value(mi, "NormalMap", textures[ntex])
        if rtex and rtex in textures:
            MEL.set_material_instance_texture_parameter_value(mi, "RoughnessMap", textures[rtex])
        if emis > 0:
            MEL.set_material_instance_vector_parameter_value(mi, "EmissiveColor", unreal.LinearColor(1.0, 0.45, 0.12, 1))
            MEL.set_material_instance_scalar_parameter_value(mi, "EmissiveStrength", EMISSIVE_BOOST * emis)
        try_do("update MI", MEL.update_material_instance, mi)
        EAL.save_loaded_asset(mi)
        out[name.lower()] = mi
    log(f"{len(out)} material instances ready")
    return out


def assign_materials(mesh, instances):
    """Match each material slot (named after the Blender material) to an MI."""
    slots = mesh.get_editor_property("static_materials")
    for i, slot in enumerate(slots):
        cands = [str(slot.get_editor_property("material_slot_name"))]
        try:
            mi0 = slot.get_editor_property("material_interface")
            if mi0:
                cands.append(mi0.get_name())
        except Exception:
            pass
        hit = None
        for c in cands:
            key = norm_name(c).split("_00")[0]          # "castiron_001" -> "castiron"
            if key in instances:
                hit = instances[key]
                break
            for k in instances:              # fuzzy (e.g. "castiron_mat")
                if k in key:
                    hit = instances[k]
                    break
            if hit:
                break
        if hit:
            mesh.set_material(i, hit)
        else:
            warn(f"{mesh.get_name()}: no material match for slot {cands}")
    EAL.save_loaded_asset(mesh)


# =============================================================================
# Pivot detection  (the key pipeline fix)
# =============================================================================
def mesh_bounds(mesh):
    b = mesh.get_bounding_box()
    mn, mx = b.get_editor_property("min"), b.get_editor_property("max")
    c = ((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, (mn.z + mx.z) / 2)
    s = (mx.x - mn.x, mx.y - mn.y, mx.z - mn.z)
    return c, s


def solve_placement(mesh, info):
    """Work out where the mesh's pivot must go so the part sits where it was in
    Blender, whatever pivot convention the importer used:
       pivot = expected_world_centre - scale * mesh_local_centre
    Returns (pivot_world_ue, scale)."""
    c_m, s_m = mesh_bounds(mesh)
    c_w = info["bounds_center_ue"]
    s_w = info["bounds_size_ue"]
    big_m, big_w = max(s_m), max(s_w)
    scale = big_w / big_m if big_m > 1e-6 else 1.0
    if abs(scale - 1.0) < 0.05:
        scale = 1.0
    else:
        warn(f"{mesh.get_name()}: imported size differs by x{scale:.3f} - compensating with actor scale")
    # axis sanity check (catches a rotated import)
    ratio = [(s_w[i] + 0.5) / (s_m[i] * scale + 0.5) for i in range(3)]
    if max(ratio) > 1.25 or min(ratio) < 0.8:
        warn(f"{mesh.get_name()}: axis sizes {s_m} vs expected {s_w} - check FBX axis settings")
    pivot = tuple(c_w[i] - scale * c_m[i] for i in range(3))
    return pivot, scale


def rot_x(v, deg):
    """Unreal roll (rotation about +X) applied to vector v (Unreal convention)."""
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (v[0], v[1] * c + v[2] * s, -v[1] * s + v[2] * c)


def part_transform(pivot, axis_pt, roll, d):
    """Relative actor location for a part rotated by `roll` about an X-parallel
    axis through axis_pt and moved by d:  L = R(pivot - Q) + Q + d."""
    off = (pivot[0] - axis_pt[0], pivot[1] - axis_pt[1], pivot[2] - axis_pt[2])
    r = rot_x(off, roll)
    return (r[0] + axis_pt[0] + d[0], r[1] + axis_pt[1] + d[1], r[2] + axis_pt[2] + d[2])


# =============================================================================
# Sequencer helpers (5.2+ names first, older names as fallback)
# =============================================================================
TIME_UNIT = getattr(unreal, "MovieSceneTimeUnit", None) or getattr(unreal, "SequenceTimeUnit")
LINEAR = unreal.MovieSceneKeyInterpolation.LINEAR


def seq_add_track(seq, cls):
    if hasattr(seq, "add_track"):
        return seq.add_track(cls)
    return seq.add_master_track(cls)


def section_channels(section):
    for fn in ("get_all_channels", "get_channels"):
        if hasattr(section, fn):
            return list(getattr(section, fn)())
    return list(unreal.MovieSceneSectionExtensions.get_all_channels(section))


def infinite(section):
    """Section with no start/end so values hold before the first / after the last key."""
    for fn in ("set_start_frame_bounded", "set_end_frame_bounded"):
        try:
            getattr(section, fn)(False)
        except Exception:
            try_do(fn, lambda: getattr(unreal.MovieSceneSectionExtensions, fn)(section, False))


def binding_id(seq, binding):
    try:
        return seq.get_binding_id(binding)
    except Exception:
        pass
    try:
        return unreal.MovieSceneSequenceExtensions.get_portable_binding_id(seq, seq, binding)
    except Exception:
        pass
    bid = unreal.MovieSceneObjectBindingID()
    bid.set_editor_property("guid", binding.get_id())
    return bid


def rdp(vals, tol):
    """Ramer-Douglas-Peucker on a 1D curve sampled every frame -> indices to key.
    Linear interpolation between the kept keys stays within `tol`."""
    n = len(vals)
    if n <= 2:
        return list(range(n))
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        va, vb = vals[a], vals[b]
        best, bi = -1.0, -1
        span = float(b - a)
        for i in range(a + 1, b):
            d = abs(vals[i] - (va + (vb - va) * (i - a) / span))
            if d > best:
                best, bi = d, i
        if best > tol:
            keep[bi] = True
            stack.append((a, bi))
            stack.append((bi, b))
    return [i for i in range(n) if keep[i]]


class KeyStats:
    keys = 0
    channels = 0


def bake(channel, frames, values, tol):
    idx = rdp(values, tol)
    for i in idx:
        channel.add_key(unreal.FrameNumber(int(frames[i])), float(values[i]), 0.0, TIME_UNIT.DISPLAY_RATE, LINEAR)
    KeyStats.keys += len(idx)
    KeyStats.channels += 1
    return len(idx)


def transform_channels(binding):
    """Add a 3D transform track + infinite section; return dict name->channel."""
    track = binding.add_track(unreal.MovieScene3DTransformTrack)
    sec = track.add_section()
    infinite(sec)
    chans = section_channels(sec)
    names = ["Location.X", "Location.Y", "Location.Z", "Rotation.X", "Rotation.Y", "Rotation.Z",
             "Scale.X", "Scale.Y", "Scale.Z"]
    out = {}
    for i, ch in enumerate(chans):
        try:
            nm = str(ch.get_editor_property("channel_name"))
        except Exception:
            nm = names[i] if i < len(names) else f"ch{i}"
        out[nm] = ch
    for i, nm in enumerate(names):          # fall back to index order if names differ
        if nm not in out and i < len(chans):
            out[nm] = chans[i]
    return out


def set_transform_defaults(ch, loc, rot=(0, 0, 0), scale=1.0):
    """rot = (roll, pitch, yaw)."""
    vals = {"Location.X": loc[0], "Location.Y": loc[1], "Location.Z": loc[2],
            "Rotation.X": rot[0], "Rotation.Y": rot[1], "Rotation.Z": rot[2],
            "Scale.X": scale, "Scale.Y": scale, "Scale.Z": scale}
    for k, v in vals.items():
        if k in ch:
            try_do("default " + k, ch[k].set_default, float(v))


def float_track(binding, prop_name, prop_path):
    track = binding.add_track(unreal.MovieSceneFloatTrack)
    track.set_property_name_and_path(prop_name, prop_path)
    sec = track.add_section()
    infinite(sec)
    return section_channels(sec)[0]


def component_binding(seq, actor_binding, component):
    b = seq.add_possessable(component)
    try_do("set_parent", lambda: b.set_parent(actor_binding))
    return b


def unwrap(angles):
    out = []
    prev = None
    for a in angles:
        if prev is not None:
            while a - prev > 180:
                a -= 360
            while a - prev < -180:
                a += 360
        out.append(a)
        prev = a
    return out


def new_sequence(name, n_frames):
    ensure_dir(SEQ_DIR)
    path = f"{SEQ_DIR}/{name}"
    try:
        unreal.LevelSequenceEditorBlueprintLibrary.close_level_sequence()
    except Exception:
        pass
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    seq = asset_tools().create_asset(name, SEQ_DIR, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    seq.set_display_rate(unreal.FrameRate(30, 1))
    seq.set_playback_start(0)
    seq.set_playback_end(n_frames)
    try_do("view range", lambda: seq.set_view_range_start(-0.5))
    try_do("view range", lambda: seq.set_view_range_end(n_frames / 30.0 + 0.5))
    try_do("work range", lambda: seq.set_work_range_start(0.0))
    try_do("work range", lambda: seq.set_work_range_end(n_frames / 30.0))
    return seq


def open_in_sequencer(seq):
    try:
        unreal.LevelSequenceEditorBlueprintLibrary.open_level_sequence(seq)
    except Exception as e:
        warn(f"Could not open Sequencer automatically ({e}). Double-click the sequence in the Content Browser.")


# =============================================================================
# Engine actors (spawned by 02, looked up by 04/05)
# =============================================================================
def engine_part_actors(manifest):
    out = {}
    for name, info in manifest["parts"].items():
        a = find_actor(name)
        if a is None:
            warn(f"actor {name} not found in level - run 02_build_level.py first")
            continue
        out[name] = a
    return out


def placements(manifest):
    """Recompute pivot/scale for every part from the mesh assets (deterministic)."""
    res = {}
    for name, info in manifest["parts"].items():
        mesh = find_static_mesh(name)
        if mesh is None:
            continue
        res[name] = solve_placement(mesh, info)
    return res


def setup_cine_camera(cam, focal, fstop, focus_cm):
    comp = cam.get_cine_camera_component()
    try:
        fb = comp.get_editor_property("filmback")
        fb.set_editor_property("sensor_width", 23.76)          # 16:9 digital film (Super 35)
        fb.set_editor_property("sensor_height", 13.365)
        comp.set_editor_property("filmback", fb)
    except Exception as e:
        warn(f"filmback: {e}")
    try:
        fs = comp.get_editor_property("focus_settings")
        fs.set_editor_property("focus_method", unreal.CameraFocusMethod.MANUAL)
        fs.set_editor_property("manual_focus_distance", float(focus_cm))
        comp.set_editor_property("focus_settings", fs)
    except Exception as e:
        warn(f"focus settings: {e}")
    try_do("focal", comp.set_editor_property, "current_focal_length", float(focal))
    try_do("aperture", comp.set_editor_property, "current_aperture", float(fstop))
    set_movable(cam)
    return comp


def camera_tracks(seq, cam, frames, samples, look_at, tol_loc=0.02, tol_rot=0.01):
    """Bind a cine camera and bake transform + lens animation. Returns binding."""
    import f21ga_anim as A
    cb = seq.add_possessable(cam)
    ch = transform_channels(cb)
    P = [s["pos"] for s in samples]
    rots = [look_at(s["pos"], s["target"]) for s in samples]
    pitch = [r[0] for r in rots]
    yaw = unwrap([r[1] for r in rots])
    set_transform_defaults(ch, P[0], (0, pitch[0], yaw[0]), 1.0)
    for axis, i in (("X", 0), ("Y", 1), ("Z", 2)):
        bake(ch["Location." + axis], frames, [p[i] for p in P], tol_loc)
    bake(ch["Rotation.Y"], frames, pitch, tol_rot)
    bake(ch["Rotation.Z"], frames, yaw, tol_rot)
    comp = cam.get_cine_camera_component()
    kb = component_binding(seq, cb, comp)
    focal = [s["focal"] for s in samples]
    fstop = [s["fstop"] for s in samples]
    focus = [A.dist(s["pos"], s["target"]) for s in samples]
    bake(float_track(kb, "CurrentFocalLength", "CurrentFocalLength"), frames, focal, 0.02)
    bake(float_track(kb, "CurrentAperture", "CurrentAperture"), frames, fstop, 0.01)
    bake(float_track(kb, "ManualFocusDistance", "FocusSettings.ManualFocusDistance"), frames, focus, 0.2)
    return cb


def add_camera_cut(seq, cut_track, cam_binding, start, end_exclusive):
    sec = cut_track.add_section()
    sec.set_range(int(start), int(end_exclusive))
    sec.set_camera_binding_id(binding_id(seq, cam_binding))
    return sec


def folder(seq, name, bindings):
    try:
        f = seq.add_root_folder_to_sequence(name)
        for b in bindings:
            f.add_child_object_binding(b)
    except Exception as e:
        warn(f"sequencer folder {name}: {e}")


def marker(seq, frame, label):
    try:
        mf = unreal.MovieSceneMarkedFrame()
        mf.set_editor_property("label", label)
        mf.set_editor_property("frame_number", unreal.FrameNumber(int(frame)))
        try:
            seq.add_marked_frame_to_sequence(mf, TIME_UNIT.DISPLAY_RATE)
        except Exception:
            seq.add_marked_frame(mf)
    except Exception as e:
        warn(f"marker {label}: {e}")


def require(cls_name, plugin):
    if not hasattr(unreal, cls_name):
        raise RuntimeError(f"unreal.{cls_name} not available - enable the '{plugin}' plugin "
                           f"(Edit > Plugins), restart the editor, and run the script again.")
