"""
01_import_fbx.py  -  OPTIONAL scripted import
=============================================
You can import the two FBX files by hand (recommended once, so you can take
screenshots of the import dialog for your evidence) OR run this script.
02_build_level.py also calls this automatically if it cannot find the meshes.

What it does differently from a default drag-and-drop import:
  * Combine Meshes OFF            -> every part stays a separate mesh (needed to animate parts)
  * Transform Vertex to Absolute OFF -> keeps the pivots set in Blender
                                       (default ON would put every pivot at the world origin)
  * Import Normals                -> keeps the smoothing authored in Blender
  * Forces the classic FBX importer for this import (Interchange ignores these options)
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


def main():
    U.log("Importing FBX files into " + U.MESH_DIR)
    paths = U.import_fbx_files()
    for p in sorted(paths):
        U.log("   " + p)
    man = U.load_manifest()
    missing = [n for n in man["parts"] if U.find_static_mesh(n) is None]
    if missing:
        U.err(f"Still missing after import: {missing}")
    else:
        U.log(f"All {len(man['parts'])} meshes present. Next: 02_build_level.py")


main()
