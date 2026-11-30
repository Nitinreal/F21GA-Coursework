"""
06_render_movie.py  -  Stage 6: render with Movie Render Queue
===============================================================
Usage (Output Log, Cmd):
    py "C:/F21GA_Part2_Unreal_Kit/03_Unreal_Scripts/06_render_movie.py" draft     <- V1, 1280x720, fast
    py "C:/F21GA_Part2_Unreal_Kit/03_Unreal_Scripts/06_render_movie.py" preview   <- V2, 1280x720, fast check
    py "C:/F21GA_Part2_Unreal_Kit/03_Unreal_Scripts/06_render_movie.py" final     <- V2, 1920x1080, 8 temporal samples

Output: JPEG frames in <kit>/08_Renders/<sequence>/ . Then double-click
04_Render_Tools/make_mp4.bat to turn them into Video.mp4 (H.264, < 25 MB).

Why image frames instead of a video file? Movie Render Queue writes lossless
per-frame images reliably on every machine; a crash mid-render keeps the frames
already done, and the MP4 is then encoded with full control over size/quality.

Settings explained (for the README / video):
  * Deferred rendering pass, 1920x1080, 30 fps, frames 0-1649 (55 s)
  * Anti-aliasing: 8 temporal samples (accumulates sub-frames -> clean edges and
    real motion blur), spatial 1, engine AA off (samples do the AA)
  * Warm-up frames so Lumen GI and auto-exposure history are settled on frame 0
  * Game overrides: cinematic quality, textures fully streamed in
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
import f21ga_ue as U
importlib.reload(U)

MODE = "final"
for arg in sys.argv[1:]:
    if arg.lower() in ("draft", "preview", "final"):
        MODE = arg.lower()

PRESETS = {
    "draft":   dict(seq=U.SEQ_V1, res=(1280, 720), temporal=1, spatial=1, warm=8),
    "preview": dict(seq=U.SEQ_V2, res=(1280, 720), temporal=2, spatial=1, warm=16),
    "final":   dict(seq=U.SEQ_V2, res=(1920, 1080), temporal=8, spatial=1, warm=32),
}


def setting(config, cls):
    return config.find_or_add_setting_by_class(cls)


def main():
    U.require("MoviePipelineQueueSubsystem", "Movie Render Queue")
    p = PRESETS[MODE]
    seq_path = f"{U.SEQ_DIR}/{p['seq']}"
    if not unreal.EditorAssetLibrary.does_asset_exist(seq_path):
        raise RuntimeError(f"{seq_path} does not exist - run the sequence script first")
    U.save_all()

    subsystem = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    queue = subsystem.get_queue()
    for j in list(queue.get_jobs()):
        queue.delete_job(j)
    job = queue.allocate_new_job(unreal.MoviePipelineExecutorJob)
    job.set_editor_property("job_name", f"F21GA_{p['seq']}_{MODE}")
    job.sequence = unreal.SoftObjectPath(f"{seq_path}.{p['seq']}")
    map_name = U.MAP_PATH.split("/")[-1]
    job.map = unreal.SoftObjectPath(f"{U.MAP_PATH}.{map_name}")
    try:
        job.set_editor_property("author", "F21GA Part 2")
    except Exception:
        pass

    config = job.get_configuration()
    setting(config, unreal.MoviePipelineDeferredPassBase)
    setting(config, unreal.MoviePipelineImageSequenceOutput_JPG)

    out = setting(config, unreal.MoviePipelineOutputSetting)
    out_dir = os.path.join(U.RENDER_DIR, p["seq"] + ("_preview" if MODE == "preview" else ""))
    os.makedirs(out_dir, exist_ok=True)
    out.set_editor_property("output_directory", unreal.DirectoryPath(out_dir.replace("\\", "/")))
    out.set_editor_property("output_resolution", unreal.IntPoint(*p["res"]))
    out.set_editor_property("file_name_format", "frame.{frame_number}")
    for prop, val in (("override_existing_output", True), ("zero_pad_frame_numbers", 4),
                      ("use_custom_frame_rate", True), ("output_frame_rate", unreal.FrameRate(30, 1))):
        U.try_do(prop, out.set_editor_property, prop, val)

    aa = setting(config, unreal.MoviePipelineAntiAliasingSetting)
    for prop, val in (("spatial_sample_count", p["spatial"]), ("temporal_sample_count", p["temporal"]),
                      ("override_anti_aliasing", p["temporal"] > 1),
                      ("anti_aliasing_method", U.enum("AntiAliasingMethod.AAM_NONE") if p["temporal"] > 1
                       else U.enum("AntiAliasingMethod.AAM_TSR")),
                      ("engine_warm_up_count", p["warm"]), ("render_warm_up_count", p["warm"]),
                      ("use_camera_cut_for_warm_up", False)):
        if val is not None:
            U.try_do(prop, aa.set_editor_property, prop, val)

    game = U.try_do("game overrides", lambda: setting(config, unreal.MoviePipelineGameOverrideSetting))
    if game:
        U.try_do("cinematic quality", lambda: game.set_editor_property("cinematic_quality_settings", True))
        stream = U.enum("MoviePipelineTextureStreamingMethod.FULLY_LOAD")
        if stream is not None:
            U.try_do("texture streaming", lambda: game.set_editor_property("texture_streaming", stream))

    cvars = U.try_do("console variables", lambda: setting(config, unreal.MoviePipelineConsoleVariableSetting))
    if cvars:
        for k, v in (("r.MotionBlurQuality", 4), ("r.DepthOfFieldQuality", 4), ("r.VolumetricFog.GridPixelSize", 4)):
            U.try_do(k, lambda k=k, v=v: cvars.add_or_update_console_variable(k, v))

    U.log(f"Rendering {p['seq']} ({MODE}) at {p['res'][0]}x{p['res'][1]}, temporal samples {p['temporal']}")
    U.log(f"Frames will be written to {out_dir}")
    U.log("A render window opens. Do not close the editor. When it finishes run 04_Render_Tools/make_mp4.bat")
    subsystem.render_queue_with_executor(unreal.MoviePipelinePIEExecutor)


main()
