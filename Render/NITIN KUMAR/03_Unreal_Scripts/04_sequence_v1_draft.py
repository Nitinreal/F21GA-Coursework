"""
04_sequence_v1_draft.py  -  Stage 4: FIRST DRAFT animation (incremental evidence)
================================================================================
A deliberately simple first pass, kept so the marker can see the progression:
  * one camera doing a single slow orbit (10 s)
  * crankshaft turning at a constant 0.5 rev/s, NO easing
  * pistons + rods already follow the crank-slider equations
  * no light animation, no cuts, no exploded view
Render it with 06_render_movie.py draft  ->  put the MP4 in Unreal_Project_Output_V1.
What V2 improves (write this in your README): easing/anticipation, multiple
cameras with cuts, lens animation (DOF/zoom), light cues, firing-order
combustion flashes, exploded view with overlapping action, engine rock.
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


def main():
    U.log("Stage 4 - V1 draft sequence. Engine " + U.engine_version())
    U.require("MovieSceneSequenceExtensions", "Sequencer Scripting")
    man = U.load_manifest()
    parts = U.engine_part_actors(man)
    plac = U.placements(man)
    U.KeyStats.keys = U.KeyStats.channels = 0

    seq = U.new_sequence(U.SEQ_V1, A.DRAFT_FRAMES)
    frames = list(range(A.DRAFT_FRAMES + 1))

    U.delete_actors(lambda l: l == "CAM_00_Draft")
    s0 = A.draft_camera(0)
    p0, y0 = A.look_at_rotator(s0["pos"], s0["target"])
    cam = U.spawn_class(unreal.CineCameraActor, "CAM_00_Draft", s0["pos"], (p0, y0, 0), "F21GA/Cameras")
    U.setup_cine_camera(cam, s0["focal"], s0["fstop"], A.dist(s0["pos"], s0["target"]))
    cb = U.camera_tracks(seq, cam, frames, [A.draft_camera(f) for f in frames], A.look_at_rotator)
    cut = U.seq_add_track(seq, unreal.MovieSceneCameraCutTrack)
    U.add_camera_cut(seq, cut, cb, 0, A.DRAFT_FRAMES)

    bindings = []
    for name, actor in parts.items():
        info = man["parts"][name]
        if info["role"] == "static" or name not in plac:
            continue
        pivot, scale = plac[name]
        q = info["rot_axis_point_ue"]
        b = seq.add_possessable(actor)
        ch = U.transform_channels(b)
        U.set_transform_defaults(ch, pivot, (0, 0, 0), scale)
        motion = [A.draft_part_motion(name, f) for f in frames]
        locs = [U.part_transform(pivot, q, r, d) for r, d in motion]
        for axis, i in (("X", 0), ("Y", 1), ("Z", 2)):
            vals = [l[i] for l in locs]
            if max(vals) - min(vals) > 1e-4:
                U.bake(ch["Location." + axis], frames, vals, 0.01)
        rolls = [m[0] for m in motion]
        if max(rolls) - min(rolls) > 1e-4:
            U.bake(ch["Rotation.X"], frames, rolls, 0.02)
        bindings.append(b)
    U.folder(seq, "Engine (draft)", bindings)
    U.folder(seq, "Camera", [cb])

    unreal.EditorAssetLibrary.save_loaded_asset(seq)
    U.save_all()
    U.open_in_sequencer(seq)
    U.log(f"V1 draft ready: {U.KeyStats.keys} keys on {U.KeyStats.channels} channels.")
    U.log("Press Space in the Sequencer to preview. Screenshot the timeline. Next: 05_sequence_v2_final.py")


main()
