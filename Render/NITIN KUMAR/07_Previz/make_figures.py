"""
make_figures.py - README figures generated from the real animation data (f21ga_anim.py)
  animation_curves.png : crank speed, piston motion, exploded-view stagger, light cues
  storyboard.png       : contact sheet of the previz stills
"""
import os
import sys
import glob

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(KIT, "03_Unreal_Scripts"))
import f21ga_anim as A  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True)

SURF, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
S1, S2, S3 = "#2a78d6", "#eb6834", "#1baf7a"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.facecolor": SURF, "figure.facecolor": SURF,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "lines.linewidth": 2.0, "lines.solid_capstyle": "round",
})

F = list(range(A.N_FRAMES))
T = [f / A.FPS for f in F]


def shot_bands(ax, label=True):
    for i, (name, s, e) in enumerate(A.SHOTS):
        if i % 2 == 0:
            ax.axvspan(s / 30, (e + 1) / 30, color="#f0efec", zorder=0, lw=0)
        if label:
            ax.text((s + e) / 60, 1.02, name.split("_", 2)[2], transform=ax.get_xaxis_transform(),
                    ha="center", va="bottom", fontsize=8, color=INK2)


def label_end(ax, x, y, text, color):
    ax.annotate(text, (x, y), xytext=(4, 0), textcoords="offset points", va="center", fontsize=8.5, color=INK,
                bbox=dict(boxstyle="round,pad=0.15", fc=SURF, ec=color, lw=1.0))


fig, axes = plt.subplots(4, 1, figsize=(11, 11.5), gridspec_kw=dict(hspace=0.55))

# 1 - crank speed -------------------------------------------------------------
ax = axes[0]
shot_bands(ax)
rps = [A.crank_rps(f) for f in F]
ax.plot(T, rps, color=S1)
ax.set_title("Crank speed - designed with eased keys (timing & spacing)", loc="left", fontsize=10.5, color=INK, pad=18)
ax.set_ylabel("rev / s")
ax.set_xlim(0, 55)
ax.annotate("anticipation\n(-25 deg kick back)", xy=(6.95, -0.04), xytext=(3.4, 0.55), fontsize=8, color=INK2, ha="center",
            arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
for t, y, txt in ((10.3, 1.52, "ignition flare\n(overshoot)"),
                  (19.5, 0.32, "slow motion\n(exaggeration)"), (30.5, 0.12, "stopped:\nexploded view"),
                  (41.0, 2.3, "rev-up"), (50.5, 0.9, "idle")):
    ax.annotate(txt, (t, y), fontsize=8, color=INK2, ha="center", va="bottom")
ax.set_ylim(-0.1, 2.75)

# 2 - pistons (zoom) ----------------------------------------------------------
ax = axes[1]
z0, z1 = 360, 450
fz = list(range(z0, z1))
for c, col in ((0, S1), (1, S2)):
    y = [A.piston_pin_z(c, A.crank_angle(f)) for f in fz]
    ax.plot([f / 30 for f in fz], y, color=col)
    label_end(ax, fz[-1] / 30, y[-1], f"Piston {c+1}", col)
cv = [A.combustion(0, f) for f in fz]
fl = [fz[i] for i in range(1, len(fz) - 1) if cv[i] > 0.3 and cv[i] >= cv[i - 1] and cv[i] > cv[i + 1]]
ax.scatter([f / 30 for f in fl], [A.piston_pin_z(0, A.crank_angle(f)) for f in fl], s=70, marker="*",
           color=S3, zorder=5, edgecolors=SURF, linewidths=1.0)
if fl:
    ax.annotate("cylinder 1 fires at TDC\n(combustion flash key)", xy=(fl[0] / 30, A.piston_pin_z(0, A.crank_angle(fl[0]))),
                xytext=(fl[0] / 30 + 0.35, 15.2), fontsize=8.5, color=INK,
                arrowprops=dict(arrowstyle="-", color=S3, lw=1.0),
                bbox=dict(boxstyle="round,pad=0.15", fc=SURF, ec=S3, lw=1.0))
ax.set_title("Crank-slider kinematics: x = r cos(theta) + sqrt(l^2 - r^2 sin^2(theta))  (r = 4 cm, l = 14 cm)",
             loc="left", fontsize=10.5, color=INK)
ax.set_ylabel("wrist-pin height (cm)")
ax.set_xlabel("time (s)  - 3 s window, pistons 1 and 2 are 180 deg apart")
ax.set_xlim(z0 / 30, z1 / 30 + 0.42)

# 3 - exploded view -----------------------------------------------------------
ax = axes[2]
w0, w1 = 790, 1130
fw = list(range(w0, w1))
for name, label, col in (("SM_Cam_Cover", "Cam cover", S1), ("SM_Cylinder_Head", "Cylinder head", S2),
                         ("SM_Crankshaft", "Crankshaft", S3)):
    y = [A.explode_amount(name, f) + A.bob(name, f) / max(1.0, abs(A.EXPLODE[name][0][2])) for f in fw]
    ax.plot([f / 30 for f in fw], y, color=col, label=label)
ax.legend(loc="center", bbox_to_anchor=(0.5, 0.42), frameon=False, ncol=3, fontsize=9, labelcolor=INK)
ax.axhline(1.0, color=INK2, lw=0.8, ls=(0, (3, 3)))
ax.text(w0 / 30 + 0.1, 1.02, "full offset", fontsize=8, color=INK2, va="bottom")
ax.set_title("Exploded view - staggered starts (overlapping action), ease-out-back overshoot, floating bob",
             loc="left", fontsize=10.5, color=INK)
ax.set_ylabel("fraction of offset")
ax.set_xlabel("time (s)")
ax.set_xlim(w0 / 30, w1 / 30)
ax.set_ylim(-0.15, 1.35)

# 4 - lights ------------------------------------------------------------------
ax = axes[3]
shot_bands(ax, label=False)
for name, label, col in (("LGT_Key", "Key light", S1), ("LGT_Rim_Left", "Rim lights", S2), ("LGT_Title", "Title spot", S3)):
    y = [A.light_value(name, f)[0] for f in F]
    ax.plot(T, y, color=col)
    k = {"LGT_Key": 620, "LGT_Rim_Left": 1250, "LGT_Title": 1560}[name]
    label_end(ax, T[k], y[k] + (0.13 if name == "LGT_Key" else 0.08), label, col)
ax.fill_between(T, 0, [A.fade(f) * 1.45 for f in F], color="#d6d5d1", lw=0, zorder=1)
ax.text(0.4, 1.2, "fade", fontsize=8, color=INK2)
ax.set_title("Light cues - studio lights strike, key dims for the inside shot (staging), title revealed by light",
             loc="left", fontsize=10.5, color=INK)
ax.set_ylabel("intensity x base")
ax.set_xlabel("time (s)")
ax.set_xlim(0, 55)
ax.set_ylim(0, 1.5)

fig.savefig(os.path.join(OUT, "animation_curves.png"), dpi=150, bbox_inches="tight")
print("wrote", os.path.join(OUT, "animation_curves.png"))

# storyboard contact sheet ----------------------------------------------------
stills = sorted(glob.glob(os.path.join(HERE, "frames", "still_*.png")))
if stills:
    cols = 4
    tw, th = 480, 270
    rows = (len(stills) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 8, rows * (th + 26) + 8 + 40), (18, 18, 20))
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 15)
        big = ImageFont.truetype("DejaVuSans-Bold.ttf", 20)
    except Exception:
        font = big = ImageFont.load_default()
    d.text((10, 10), "IGNITION - storyboard / previz (Blender, planning only)  -  same shot data as the Unreal sequence",
           fill=(240, 240, 235), font=big)
    for i, p in enumerate(stills):
        f = int(os.path.basename(p)[6:10])
        shot = next(s[0] for s in A.SHOTS if s[1] <= f <= s[2])
        im = Image.open(p).convert("RGB").resize((tw, th))
        x = 8 + (i % cols) * (tw + 8)
        y = 48 + (i // cols) * (th + 26)
        sheet.paste(im, (x, y))
        d.text((x, y + th + 4), f"{shot.replace('CAM_', '')}   {f / 30:4.1f}s", fill=(220, 220, 215), font=font)
    sheet.save(os.path.join(OUT, "storyboard.png"), optimize=True)
    print("wrote", os.path.join(OUT, "storyboard.png"))
