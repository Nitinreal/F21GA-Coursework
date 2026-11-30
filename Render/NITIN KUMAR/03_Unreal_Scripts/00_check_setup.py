"""
00_check_setup.py  -  run this first (Output Log > Cmd:  py "C:/F21GA_Part2_Unreal_Kit/03_Unreal_Scripts/00_check_setup.py")
Checks the engine version, required plugins and the kit files. Changes nothing.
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


def main():
    ok = True
    U.log("=" * 70)
    U.log("Unreal Engine version: " + U.engine_version())
    U.log("Kit folder: " + U.KIT_DIR)
    checks = [
        ("LevelSequence", "Sequencer (built in)"),
        ("MovieSceneSequenceExtensions", "Sequencer Scripting"),
        ("EditorAssetLibrary", "Editor Scripting Utilities"),
        ("MaterialEditingLibrary", "Editor Scripting Utilities"),
        ("MoviePipelineQueueSubsystem", "Movie Render Queue"),
        ("CineCameraActor", "Cinematic Camera (built in)"),
    ]
    for cls, plugin in checks:
        if hasattr(unreal, cls):
            U.log(f"  OK   unreal.{cls}")
        else:
            ok = False
            U.err(f"  MISSING unreal.{cls}  ->  enable plugin '{plugin}' (Edit > Plugins), restart editor")
    for f in ("Engine_Assembly.fbx", "Studio_Set.fbx", "rig_manifest.json"):
        p = os.path.join(U.EXPORT_DIR, f)
        if os.path.exists(p):
            U.log(f"  OK   {f}  ({os.path.getsize(p) // 1024} KB)")
        else:
            ok = False
            U.err(f"  MISSING {p}")
    tex = os.listdir(U.TEX_SRC_DIR) if os.path.isdir(U.TEX_SRC_DIR) else []
    U.log(f"  textures found: {len(tex)}")
    try:
        on = unreal.SystemLibrary.get_console_variable_bool_value("Interchange.FeatureFlags.Import.FBX")
        U.log(f"  FBX import framework: {'Interchange (new)' if on else 'legacy FBX importer'}")
    except Exception:
        pass
    U.log(f"Animation: {f21ga_anim.N_FRAMES} frames @ {f21ga_anim.FPS} fps = {f21ga_anim.N_FRAMES / f21ga_anim.FPS:.1f} s")
    U.log("RESULT: " + ("ready - next run 02_build_level.py" if ok else "fix the items marked MISSING first"))
    U.log("=" * 70)


main()
