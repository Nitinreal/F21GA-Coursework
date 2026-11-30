"""
05_sequence_v2_final.py  -  Stage 5: the FINAL 55-second cinematic (LS_Engine_V2_Final)
=====================================================================================
Shot list (30 fps)                                   Main animation concepts
  01 Reveal      0-179    dark studio, lights strike   staging, slow-in/slow-out push-in, light cues
  02 Ignition  180-419    timing drive close-up        ANTICIPATION (crank kicks back), starter "chug",
                                                       ignition overshoot, camera shake, colour shift
  03 Inside    420-779    truck along the cutaway      crank-slider kinematics, firing order 1-3-4-2
                                                       flashes, SLOW-MOTION speed ramp (exaggeration)
  04 Exploded  780-1139   orbit around exploded view   OVERLAPPING ACTION (staggered parts), overshoot
                                                       + settle, floating bob (secondary), 360 spin
  05 FullPower 1140-1439  low-angle hero on flywheel   rev-up timing, engine leans under load,
                                                       motion blur, brighter flashes
  06 Hero     1440-1649   pull-back + crane            title revealed by light, fade to black

Everything is BAKED from f21ga_anim.py into normal Sequencer keyframes, so you
can open any track and edit keys by hand afterwards. Key counts are reduced
with the Ramer-Douglas-Peucker algorithm (linear keys, error < 0.1 mm / 0.02 deg).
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

N = A.N_FRAMES
FRAMES = list(range(N + 1))


def bake_part(seq, actor, name, info, pivot, scale):
    q = info["rot_axis_point_ue"]
    motion = [A.part_motion(name, f) for f in FRAMES]
    locs = [U.part_transform(pivot, q, r, d) for r, d in motion]
    rolls = [m[0] for m in motion]
    moving = any(max(l[i] for l in locs) - min(l[i] for l in locs) > 1e-4 for i in range(3)) or \
        (max(rolls) - min(rolls) > 1e-4)
    if not moving:
        return None
    b = seq.add_possessable(actor)
    ch = U.transform_channels(b)
    U.set_transform_defaults(ch, pivot, (0, 0, 0), scale)
    for axis, i in (("X", 0), ("Y", 1), ("Z", 2)):
        vals = [l[i] for l in locs]
        if max(vals) - min(vals) > 1e-4:
            U.bake(ch["Location." + axis], FRAMES, vals, 0.01)
    if max(rolls) - min(rolls) > 1e-4:
        U.bake(ch["Rotation.X"], FRAMES, rolls, 0.02)
    return b


def light_binding(seq, actor):
    ab = seq.add_possessable(actor)
    cb = U.component_binding(seq, ab, actor.light_component)
    return ab, cb


def main():
    U.log("Stage 5 - V2 final sequence. Engine " + U.engine_version())
    U.require("MovieSceneSequenceExtensions", "Sequencer Scripting")
    man = U.load_manifest()
    parts = U.engine_part_actors(man)
    plac = U.placements(man)
    U.KeyStats.keys = U.KeyStats.channels = 0

    seq = U.new_sequence(U.SEQ_V2, N)
    work = ["root"] + list(parts) + ["lights", "combustion"] + [s[0] for s in A.SHOTS] + ["fade"]
    with unreal.ScopedSlowTask(len(work), "F21GA: baking the engine animation...") as task:
        task.make_dialog(True)

        # ---- engine rock (whole engine on its mounts) -------------------------
        task.enter_progress_frame(1, "Engine root")
        root = U.find_actor("ENGINE_ROOT")
        engine_bindings = []
        if root:
            rb = seq.add_possessable(root)
            ch = U.transform_channels(rb)
            U.set_transform_defaults(ch, (0, 0, 0))
            rm = [A.root_motion(f) for f in FRAMES]
            U.bake(ch["Rotation.X"], FRAMES, [r[0] for r in rm], 0.005)
            U.bake(ch["Location.Z"], FRAMES, [r[1][2] for r in rm], 0.002)
            engine_bindings.append(rb)

        # ---- every part: kinematics + exploded view ---------------------------
        for name, actor in parts.items():
            task.enter_progress_frame(1, "Part " + name)
            if task.should_cancel():
                return
            info = man["parts"][name]
            if info["set"] != "engine" or name not in plac:
                continue
            b = bake_part(seq, actor, name, info, *plac[name])
            if b:
                engine_bindings.append(b)
        U.folder(seq, "Engine", engine_bindings)

        # ---- title rises out of the floor into its spotlight ------------------
        title = parts.get("SM_Title")
        if title is not None and "SM_Title" in plac:
            pivot, scale = plac["SM_Title"]
            tb = seq.add_possessable(title)
            ch = U.transform_channels(tb)
            U.set_transform_defaults(ch, pivot, (0, 0, 0), scale)
            U.bake(ch["Location.Z"], FRAMES, [pivot[2] + A.title_offset_z(f) for f in FRAMES], 0.01)
            U.folder(seq, "Title", [tb])

        # ---- studio light cues ------------------------------------------------
        task.enter_progress_frame(1, "Light cues")
        light_b = []
        for lname, spec in A.LIGHTS.items():
            actor = U.find_actor(lname)
            if actor is None:
                U.warn(f"{lname} missing - run 03_lighting_and_post.py first")
                continue
            ab, cb = light_binding(seq, actor)
            vals = [A.light_value(lname, f) for f in FRAMES]
            inten = [v[0] * spec["cd"] * U.LIGHT_SCALE for v in vals]
            kel = [v[1] for v in vals]
            U.bake(U.float_track(cb, "Intensity", "Intensity"), FRAMES, inten, spec["cd"] * 0.003)
            if max(kel) - min(kel) > 1:
                U.bake(U.float_track(cb, "Temperature", "Temperature"), FRAMES, kel, 5.0)
            light_b.append(ab)

        # ---- combustion flashes (firing order 1-3-4-2) ------------------------
        task.enter_progress_frame(1, "Combustion flashes")
        for c in range(4):
            actor = U.find_actor(f"LGT_Combustion_{c+1}")
            if actor is None:
                continue
            ab, cb = light_binding(seq, actor)
            vals = [A.combustion(c, f) * A.COMBUSTION_CD * U.LIGHT_SCALE for f in FRAMES]
            U.bake(U.float_track(cb, "Intensity", "Intensity"), FRAMES, vals, A.COMBUSTION_CD * 0.004)
            light_b.append(ab)
        U.folder(seq, "Lights", light_b)

        # ---- six cameras + camera cuts ----------------------------------------
        cut = U.seq_add_track(seq, unreal.MovieSceneCameraCutTrack)
        cams = []
        U.delete_actors(lambda l: l in [s[0] for s in A.SHOTS])
        for shot in A.SHOTS:
            name, s, e = shot
            task.enter_progress_frame(1, "Camera " + name)
            fr = list(range(max(0, s - 1), min(N, e + 2)))
            samples = [A.camera_sample(shot, f) for f in fr]
            p0, y0 = A.look_at_rotator(samples[0]["pos"], samples[0]["target"])
            cam = U.spawn_class(unreal.CineCameraActor, name, samples[0]["pos"], (p0, y0, 0), "F21GA/Cameras")
            U.setup_cine_camera(cam, samples[0]["focal"], samples[0]["fstop"],
                                A.dist(samples[0]["pos"], samples[0]["target"]))
            cb = U.camera_tracks(seq, cam, fr, samples, A.look_at_rotator)
            U.add_camera_cut(seq, cut, cb, s, e + 1)
            cams.append(cb)
        U.folder(seq, "Cameras", cams)

        # ---- fade in / out ----------------------------------------------------
        task.enter_progress_frame(1, "Fade")
        fade = U.seq_add_track(seq, unreal.MovieSceneFadeTrack)
        fsec = fade.add_section()
        U.infinite(fsec)
        U.bake(U.section_channels(fsec)[0], FRAMES, [A.fade(f) for f in FRAMES], 0.002)

    for f, label in ((0, "01 REVEAL"), (200, "anticipation"), (300, "IGNITION"), (420, "03 INSIDE"),
                     (530, "slow-mo"), (780, "04 EXPLODE"), (1020, "reassemble"), (1140, "05 FULL POWER"),
                     (1440, "06 HERO"), (1462, "title light")):
        U.marker(seq, f, label)

    unreal.EditorAssetLibrary.save_loaded_asset(seq)
    U.save_all()
    U.open_in_sequencer(seq)
    U.log(f"V2 final ready: {U.KeyStats.keys} keys on {U.KeyStats.channels} channels, {N} frames ({N / 30:.1f} s).")
    U.log("Preview with Space (lock the viewport to the camera cuts: camera icon in the Sequencer toolbar).")
    U.log("Next: 06_render_movie.py final")


main()
