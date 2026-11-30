"""
02_build_level.py  -  Stage 2: level + pipeline fixes (materials, textures, pivots)
==================================================================================
  1. Finds the imported meshes (imports them if they are missing).
  2. Imports the textures and FIXES them for Unreal:
        - normal maps: sRGB off, Normalmap compression, FLIP GREEN CHANNEL
          (Blender = OpenGL normal maps, Unreal = DirectX)
        - roughness maps: sRGB off (they are data, not colour)
  3. Builds one master PBR material (M_F21GA_Master) and 19 material instances,
     then re-assigns every material slot (FBX only carried flat base colours).
  4. Creates the level Engine_Showcase and places every part exactly where it
     was in Blender. It measures each mesh's bounds to detect whether the
     importer kept the Blender pivots or baked them to the world origin, and
     compensates either way (see README: "pivot problem").
  5. Attaches all engine parts to ENGINE_ROOT (used for the engine-rock motion).
  6. Adds a TEMPORARY work light so you can screenshot the result (03 replaces it).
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
import f21ga_anim
import f21ga_ue as U
importlib.reload(f21ga_anim)
importlib.reload(U)


def set_channels(actor, c0, c1):
    comp = actor.get_component_by_class(unreal.StaticMeshComponent)
    if comp is None:
        return
    try:
        comp.set_lighting_channels(c0, c1, False)
    except Exception:
        try:
            ch = comp.get_editor_property("lighting_channels")
            ch.set_editor_property("channel0", c0)
            ch.set_editor_property("channel1", c1)
            comp.set_editor_property("lighting_channels", ch)
        except Exception as e:
            U.warn(f"lighting channels: {e}")


def main():
    U.log("Stage 2 - build level. Engine " + U.engine_version())
    man = U.load_manifest()

    missing = [n for n in man["parts"] if U.find_static_mesh(n) is None]
    if missing:
        U.log(f"{len(missing)} meshes not in the project yet -> importing FBX by script")
        U.import_fbx_files()

    tex = U.import_textures()
    master = U.build_master_material(tex)
    mis = U.build_material_instances(master, tex)

    U.open_or_create_level()
    labels = set(man["parts"]) | {"ENGINE_ROOT"}
    n = U.delete_actors(lambda l: l in labels or l.startswith("TEMP_"))
    if n:
        U.log(f"Removed {n} actors from a previous run")

    root = U.spawn_class(unreal.StaticMeshActor, "ENGINE_ROOT", folder="F21GA/Engine")
    U.set_movable(root)

    report = []
    for name, info in man["parts"].items():
        mesh = U.find_static_mesh(name)
        if mesh is None:
            U.err(f"Mesh {name} not found - check the import folder {U.MESH_DIR}")
            continue
        U.assign_materials(mesh, mis)
        pivot, scale = U.solve_placement(mesh, info)
        studio = info["set"] == "studio"
        a = U.spawn_mesh(mesh, name, pivot, scale, folder="F21GA/Studio" if studio else "F21GA/Engine")
        if studio:
            if name == "SM_Title":
                set_channels(a, False, True)          # only the title spotlight reaches it
            elif name == "SM_Studio_Floor":
                set_channels(a, True, True)
            elif name == "SM_Display_Ring":
                comp = a.get_component_by_class(unreal.StaticMeshComponent)
                U.try_do("ring shadow", lambda: comp.set_cast_shadow(False))
        else:
            U.attach(a, root)
        expected = info["origin_ue"]
        mode = "Blender pivot kept" if max(abs(pivot[i] - expected[i]) for i in range(3)) < 0.5 else \
            ("pivot at world origin" if max(abs(p) for p in pivot) < 0.5 else "pivot recovered from bounds")
        report.append((name, mode, pivot, scale))

    U.log("Placement report (pivot detection):")
    for name, mode, pivot, scale in report:
        U.log(f"   {name:22s} {mode:28s} at ({pivot[0]:7.2f},{pivot[1]:7.2f},{pivot[2]:7.2f}) scale {scale:.3f}")

    # temporary daylight so the imported, re-materialled engine can be screenshotted
    sun = U.spawn_class(unreal.DirectionalLight, "TEMP_WorkLight_Sun", (0, 0, 300), (-40, 35, 0), "F21GA/TEMP")
    U.try_do("sun", lambda: sun.light_component.set_intensity(6.0))
    U.try_do("sky atmosphere", lambda: U.spawn_class(unreal.SkyAtmosphere, "TEMP_WorkLight_Atmosphere",
                                                     (0, 0, 0), (0, 0, 0), "F21GA/TEMP"))
    sky = U.try_do("sky light", lambda: U.spawn_class(unreal.SkyLight, "TEMP_WorkLight_Sky", (0, 0, 200), (0, 0, 0), "F21GA/TEMP"))
    if sky:
        U.try_do("sky realtime", lambda: sky.light_component.set_editor_property("real_time_capture", True))

    U.save_all()
    U.log("Stage 2 complete. Screenshot the viewport + Content Browser (F21GA/Materials) now.")
    U.log("Next: 03_lighting_and_post.py")


main()
