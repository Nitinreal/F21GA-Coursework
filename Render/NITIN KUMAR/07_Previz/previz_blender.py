"""
previz_blender.py  -  F21GA Part 2: Blender PREVIZ / animatic (planning only)
===========================================================================
Drives the Blender model with exactly the same numbers as the Unreal sequence
(f21ga_anim.py) to check the mechanism, exploded view and camera framing
BEFORE building it in Unreal. Frames are stamped "PREVIZ" - this is planning
evidence, NOT the submission video (the submission must come from Unreal).

    python previz_blender.py --stills            # storyboard frames
    python previz_blender.py --anim 0 1649 2     # animatic frames (start end step)
"""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(KIT, "03_Unreal_Scripts"))
import f21ga_anim as A  # noqa: E402

OUT = os.path.join(HERE, "frames")
BLEND = os.path.join(KIT, "01_Blender", "Engine_V04_Final.blend")


def ue_to_bl(p):
    return Vector((p[0] / 100.0, -p[1] / 100.0, p[2] / 100.0))


def kelvin_rgb(k):
    """Approximate blackbody colour (Tanner Helland fit), 0..1."""
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    return tuple(max(0, min(255, c)) / 255.0 for c in (r, g, b))


def setup():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    sc = bpy.context.scene
    for o in list(sc.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o)
    eng = bpy.data.collections["Engine"]
    stu = bpy.data.collections["Studio"]
    root = bpy.data.objects.new("ENGINE_ROOT", None)
    sc.collection.objects.link(root)
    rest = {}
    for o in eng.objects:
        rest[o.name] = o.location.copy()
        o.parent = root
    cam_data = bpy.data.cameras.new("PrevizCam")
    cam_data.sensor_fit = "HORIZONTAL"
    cam_data.sensor_width = 23.76
    cam_data.clip_start = 0.02
    cam = bpy.data.objects.new("PrevizCam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam

    lights = {}
    for name, spec in A.LIGHTS.items():
        typ = {"rect": "AREA", "spot": "SPOT", "point": "POINT"}[spec["type"]]
        L = bpy.data.lights.new(name, typ)
        if typ == "AREA":
            L.shape = "RECTANGLE"
            L.size, L.size_y = spec["size"][0] / 100.0, spec["size"][1] / 100.0
        if typ == "SPOT":
            L.spot_size = math.radians(spec["cone"])
            L.spot_blend = 0.45
            L.shadow_soft_size = 0.03
        o = bpy.data.objects.new(name, L)
        sc.collection.objects.link(o)
        o.location = ue_to_bl(spec["loc"])
        o.rotation_euler = (ue_to_bl(spec["aim"]) - o.location).to_track_quat("-Z", "Y").to_euler()
        lights[name] = o
    comb = []
    for c in range(4):
        L = bpy.data.lights.new(f"Comb{c}", "POINT")
        L.color = A.COMBUSTION_RGB
        L.shadow_soft_size = 0.012
        o = bpy.data.objects.new(f"Comb{c}", L)
        sc.collection.objects.link(o)
        o.location = ue_to_bl((A.CYL_X[c], 0, 22.1))
        o.parent = root
        comb.append(o)
    # title only lit by its own spot (mirrors Unreal lighting channel 1)
    try:
        title = stu.objects["SM_Title"]
        floor = stu.objects["SM_Studio_Floor"]
        inc = bpy.data.collections.new("TitleLightReceivers")
        inc.objects.link(title)
        inc.objects.link(floor)
        lights["LGT_Title"].light_linking.receiver_collection = inc
        exc = bpy.data.collections.new("NoTitle")
        exc.objects.link(title)
        for n, o in lights.items():
            if n != "LGT_Title":
                o.light_linking.receiver_collection = exc
        for co in exc.collection_objects:
            co.light_linking.link_state = "EXCLUDE"
    except Exception as e:
        print("light linking skipped:", e)

    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.view_settings.view_transform = "AgX"
    w = sc.world.node_tree.nodes.get("Background")
    if w:
        w.inputs[0].default_value = (0.002, 0.002, 0.0025, 1)
    return sc, root, rest, cam, lights, comb


W_PER_CD = {"rect": 2.6, "spot": 1.6, "point": 1.0}


def update(sc, root, rest, cam, lights, comb, f):
    rr, rd = A.root_motion(f)
    root.rotation_euler = (math.radians(rr), 0, 0)
    root.location = ue_to_bl(rd)
    for name, base in rest.items():
        roll, d = A.part_motion(name, f)
        o = bpy.data.objects[name]
        o.location = base + Vector((d[0] / 100.0, -d[1] / 100.0, d[2] / 100.0))
        o.rotation_euler = (math.radians(roll), 0, 0)
    t = bpy.data.objects.get("SM_Title")
    if t is not None:
        if "rest_z" not in t:
            t["rest_z"] = t.location.z
        t.location.z = t["rest_z"] + A.title_offset_z(f) / 100.0
    shot = next(s for s in A.SHOTS if s[1] <= f <= s[2])
    cs = A.camera_sample(shot, f)
    P, T = ue_to_bl(cs["pos"]), ue_to_bl(cs["target"])
    cam.location = P
    cam.rotation_euler = (T - P).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = cs["focal"]
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = (T - P).length
    cam.data.dof.aperture_fstop = cs["fstop"]
    for name, o in lights.items():
        m, k = A.light_value(name, f)
        spec = A.LIGHTS[name]
        o.data.energy = spec["cd"] * W_PER_CD[spec["type"]] * m
        o.data.color = kelvin_rgb(k)
    for c, o in enumerate(comb):
        o.data.energy = 9.0 * A.combustion(c, f)
    fd = A.fade(f)
    sc.view_settings.exposure = max(-10.0, math.log2(max(1e-4, 1.0 - fd)))
    return shot[0]


def stamp(path, text):
    try:
        from PIL import Image, ImageDraw
        im = Image.open(path).convert("RGB")
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, im.width, 22], fill=(0, 0, 0))
        d.text((8, 5), text, fill=(255, 210, 60))
        im.save(path)
    except Exception as e:
        print("stamp failed", e)


def main():
    os.makedirs(OUT, exist_ok=True)
    sc, root, rest, cam, lights, comb = setup()
    if "--stills" in sys.argv:
        sc.render.resolution_x, sc.render.resolution_y = 960, 540
        sc.cycles.samples = 28
        picks = [60, 140, 250, 330, 470, 600, 840, 960, 1080, 1260, 1340, 1500, 1590]
        k = sys.argv.index("--stills")
        if k + 1 < len(sys.argv) and sys.argv[k + 1][0].isdigit():
            picks = [int(x) for x in sys.argv[k + 1].split(",")]
        for f in picks:
            shot = update(sc, root, rest, cam, lights, comb, f)
            p = os.path.join(OUT, f"still_{f:04d}.png")
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            stamp(p, f"PREVIZ (Blender, planning only)  |  {shot}  |  frame {f}  ({f / 30:.1f}s)")
        return
    i = sys.argv.index("--anim")
    a, b, step = int(sys.argv[i + 1]), int(sys.argv[i + 2]), int(sys.argv[i + 3])
    sc.render.resolution_x, sc.render.resolution_y = 480, 270
    sc.cycles.samples = 6
    for f in range(a, b + 1, step):
        p = os.path.join(OUT, f"anim_{f:04d}.png")
        if os.path.exists(p):
            continue
        shot = update(sc, root, rest, cam, lights, comb, f)
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        stamp(p, f"PREVIZ  {shot}  f{f}")


if __name__ == "__main__":
    main()
