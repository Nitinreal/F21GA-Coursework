"""
run_all.py  -  convenience: runs stages 02 -> 05 one after another.
(Recommended the FIRST time: run the stages one by one and take screenshots in
between - that is your incremental evidence. Use run_all.py to rebuild quickly.)
"""
import os
import runpy

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = r"C:\F21GA_Part2_Unreal_Kit\03_Unreal_Scripts"

for script in ("02_build_level.py", "03_lighting_and_post.py", "04_sequence_v1_draft.py", "05_sequence_v2_final.py"):
    print(f"[F21GA] ===== running {script} =====")
    runpy.run_path(os.path.join(HERE, script), run_name="__main__")
print("[F21GA] all stages done")
