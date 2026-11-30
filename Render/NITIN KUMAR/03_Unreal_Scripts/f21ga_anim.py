"""
f21ga_anim.py  -  F21GA Part 2: the animation "score" (single source of truth)
==============================================================================
Pure Python (no Unreal / Blender imports). Both the Unreal Sequencer builder
and the Blender previz read their numbers from here, so the shot list, the
mechanism and the lighting cues are identical everywhere.

Units: Unreal centimetres, degrees, frames at 30 fps.
Axes : Unreal (X forward, Y right, Z up). Engine crank axis = X axis.
       +Y = cutaway / intake side (towards most cameras), -X = timing-belt end.

ANIMATION CONCEPTS USED (referenced in the README / explanation video)
  * Keyframes + interpolation  - every curve below is baked to Sequencer keys.
  * Timing & spacing           - crank speed profile (slow-in / slow-out ramps).
  * Anticipation               - crank kicks BACKWARDS before the starter turns it.
  * Overshoot / follow-through - engine speed flares on ignition, parts overshoot
                                 when the exploded view opens and settle on return.
  * Overlapping action         - exploded parts leave and return in a stagger.
  * Secondary action           - cams at half speed, idler pulley, engine rocking
                                 on its mounts, floating "bob" in the exploded view.
  * Exaggeration               - slow-motion section inside the cylinders.
  * Staging                    - light cues + depth of field direct the eye.
  * Procedural / kinematic     - pistons and rods follow the real crank-slider
                                 equations, combustion flashes follow firing order.
"""
import math

FPS = 30
N_FRAMES = 1650                     # 55.0 s  (brief: max 60 s)

# ---- engine geometry (must match build_engine_model.py) ---------------------
R = 4.0                             # crank throw (cm)
L = 14.0                            # rod length (cm)
CYL_X = [-13.5, -4.5, 4.5, 13.5]
CYL_PHASE = [0.0, 180.0, 180.0, 0.0]
PIN_REST_Z = [R * math.cos(math.radians(a)) + L for a in CYL_PHASE]   # 18 / 10
FIRE_ANGLE = [0.0, 540.0, 180.0, 360.0]   # firing TDC per cylinder (order 1-3-4-2)
TENSIONER_RATIO = 2.55 / 1.75            # crank sprocket tip radius / idler radius
CAM_RATIO = 0.5

# ---- shot list ---------------------------------------------------------------
SHOTS = [  # name, first frame, last frame (inclusive)
    ("CAM_01_Reveal",      0,   179),
    ("CAM_02_Ignition",  180,   419),
    ("CAM_03_Inside",    420,   779),
    ("CAM_04_Exploded",  780,  1139),
    ("CAM_05_FullPower", 1140, 1439),
    ("CAM_06_Hero",      1440, 1649),
]

RUN_WINDOWS = [(300, 745), (1150, N_FRAMES)]    # ignition on (combustion flashes)


# =============================================================================
# Easing helpers
# =============================================================================
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / float(e1 - e0)) if e1 != e0 else (1.0 if x >= e1 else 0.0)
    return t * t * (3 - 2 * t)


def smootherstep(e0, e1, x):
    t = clamp((x - e0) / float(e1 - e0)) if e1 != e0 else (1.0 if x >= e1 else 0.0)
    return t * t * t * (t * (6 * t - 15) + 10)


def ease_out_back(u, s=1.4):
    u = clamp(u)
    return 1 + (s + 1) * (u - 1) ** 3 + s * (u - 1) ** 2


def lerp(a, b, t):
    return a + (b - a) * t


def lerp3(a, b, t):
    return (lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t))


def keyed(points, f, ease=smoothstep):
    """Piecewise eased interpolation through [(frame, value), ...]."""
    if f <= points[0][0]:
        return points[0][1]
    for (f0, v0), (f1, v1) in zip(points, points[1:]):
        if f <= f1:
            return lerp(v0, v1, ease(f0, f1, f))
    return points[-1][1]


# =============================================================================
# 1) Crank angle: integrate a designed speed profile (rev/s)
# =============================================================================
SPEED_KEYS = [  # (frame, rev/s) eased between keys
    (0, 0.0), (228, 0.0), (250, 0.35), (300, 0.35),          # starter cranking
    (308, 1.35), (318, 1.40), (360, 0.90),                   # catch + rev flare (overshoot)
    (470, 0.90), (530, 0.22), (640, 0.22), (700, 0.90),      # slow-motion section
    (735, 0.90), (805, 0.0),                                 # ignition off, spin down
    (1150, 0.0), (1172, 1.0), (1215, 1.0), (1300, 2.2),      # restart, rev up
    (1380, 2.2), (1440, 0.75), (N_FRAMES, 0.75),             # throttle off, idle
]
ANTICIPATION = (200, 216, 228, -25.0)       # kick back to -25 deg, hold until 228
STOP_FRAME = 805
RESTART_FRAME = 1150


def _omega(f, theta):
    """deg / frame at (fractional) frame f."""
    rps = keyed(SPEED_KEYS, f)
    if 228 <= f < 300:                       # compression "chug" while cranking
        rps *= 1.0 + 0.35 * math.sin(2.0 * math.radians(theta))
    if f >= 1440:                            # slightly uneven idle
        rps *= 1.0 + 0.03 * math.sin(f * 0.21)
    return rps * 360.0 / FPS


def _build_crank_table():
    sub = 10
    th = [0.0] * (N_FRAMES + 2)
    theta = 0.0
    a0, a1, a2, back = ANTICIPATION
    for f in range(N_FRAMES + 1):
        if f <= a2:
            theta = back * smoothstep(a0, a1, f)
        elif STOP_FRAME <= f < RESTART_FRAME:
            pass
        else:
            for k in range(sub):
                ff = f - 1 + (k + 0.5) / sub
                theta += _omega(ff, theta) / sub
        th[f] = theta
    th[N_FRAMES + 1] = th[N_FRAMES]
    # land the engine exactly on a multiple of 720 deg when it stops, so the
    # exploded view starts from the rest pose (pistons 1&4 at TDC).
    raw = th[STOP_FRAME]
    target = 720.0 * math.ceil(raw / 720.0)
    k = (target - back) / (raw - back)
    for f in range(a2, STOP_FRAME + 1):
        th[f] = back + (th[f] - back) * k
    offset = target - raw
    for f in range(STOP_FRAME + 1, N_FRAMES + 2):
        th[f] = th[f] + offset if f >= RESTART_FRAME else target
    return th


CRANK = _build_crank_table()


def crank_angle(f):
    f0 = int(math.floor(f))
    f0 = max(0, min(N_FRAMES, f0))
    t = f - f0
    return CRANK[f0] + (CRANK[min(f0 + 1, N_FRAMES + 1)] - CRANK[f0]) * t


def crank_rps(f):
    return (crank_angle(f + 0.5) - crank_angle(f - 0.5)) * FPS / 360.0


def is_running(f):
    return any(a <= f < b for a, b in RUN_WINDOWS)


# =============================================================================
# 2) Crank-slider kinematics
# =============================================================================
def piston_pin_z(cyl, theta):
    phi = math.radians(theta + CYL_PHASE[cyl])
    return R * math.cos(phi) + math.sqrt(L * L - (R * math.sin(phi)) ** 2)


def rod_roll(cyl, theta):
    phi = math.radians(theta + CYL_PHASE[cyl])
    return -math.degrees(math.asin(R * math.sin(phi) / L))


# =============================================================================
# 3) Exploded view
# =============================================================================
#            part name               offset (cm)          out   back
EXPLODE = {
    "SM_Coil_Packs":       ((0.0, 0.0, 55.0),      812, 1074),
    "SM_Cam_Cover":        ((0.0, 0.0, 40.0),      816, 1068),
    "SM_Camshaft_In":      ((0.0, 9.0, 28.0),      826, 1062),
    "SM_CamPulley_In":     ((-22.0, 9.0, 28.0),    826, 1062),
    "SM_Camshaft_Ex":      ((0.0, -9.0, 28.0),     828, 1062),
    "SM_CamPulley_Ex":     ((-22.0, -9.0, 28.0),   828, 1062),
    "SM_Cylinder_Head":    ((0.0, 0.0, 15.0),      836, 1056),
    "SM_Intake_Manifold":  ((0.0, 48.0, 22.0),     840, 1050),
    "SM_Exhaust_Manifold": ((0.0, -50.0, 8.0),     842, 1050),
    "SM_Timing_Belt":      ((-46.0, 0.0, 8.0),     846, 1046),
    "SM_Tensioner":        ((-46.0, 0.0, 8.0),     846, 1046),
    "SM_Oil_Pan":          ((0.0, 0.0, -32.0),     860, 1030),
    "SM_Crankshaft":       ((0.0, 0.0, -21.0),     864, 1026),
    "SM_Flywheel":         ((34.0, 0.0, -21.0),    868, 1020),
    "SM_Crank_Pulley":     ((-34.0, 0.0, -21.0),   868, 1020),
}
for _i in range(4):
    EXPLODE[f"SM_Piston_{_i+1}"] = ((0.0, 30.0, 18.0), 850 + 4 * _i, 1036 + 2 * _i)
    EXPLODE[f"SM_ConRod_{_i+1}"] = ((0.0, 30.0, 6.0), 853 + 4 * _i, 1034 + 2 * _i)
OUT_DUR, BACK_DUR = 42, 34
HOLD = (900, 1020)


def explode_amount(name, f):
    if name not in EXPLODE:
        return 0.0
    _, t_out, t_back = EXPLODE[name]
    if f < t_out:
        return 0.0
    if f < t_back:
        return ease_out_back((f - t_out) / OUT_DUR, 1.25)
    u = (f - t_back) / BACK_DUR
    return 1.0 - ease_out_back(u, 0.9)          # lands with a small "clunk" past 0


def bob(name, f):
    if name not in EXPLODE:
        return 0.0
    env = smoothstep(HOLD[0], HOLD[0] + 18, f) * (1 - smoothstep(HOLD[1] - 18, HOLD[1], f))
    phase = (sum(ord(c) for c in name) % 17) * 0.37
    return 0.9 * math.sin(2 * math.pi * (f - HOLD[0]) / 75.0 + phase) * env


def showcase_spin(f):
    """Extra 360 deg spin of the crank assembly while it floats (returns to rest)."""
    return 360.0 * smootherstep(908, 1012, f)


# =============================================================================
# 4) Per-part motion (what the Unreal script keys)
# =============================================================================
CRANK_GROUP = ("SM_Crankshaft", "SM_Flywheel", "SM_Crank_Pulley")
CAM_GROUP = ("SM_Camshaft_In", "SM_Camshaft_Ex", "SM_CamPulley_In", "SM_CamPulley_Ex")


def part_motion(name, f):
    """Return (roll_deg, (dx, dy, dz)) for the part's rotation-axis point,
    relative to its rest pose, in ENGINE (root) space, Unreal cm."""
    th = crank_angle(f)
    roll = 0.0
    dx = dy = dz = 0.0
    if name in CRANK_GROUP:
        roll = th + showcase_spin(f)
    elif name in CAM_GROUP:
        roll = (th + showcase_spin(f)) * CAM_RATIO
    elif name == "SM_Tensioner":
        roll = (th + showcase_spin(f)) * TENSIONER_RATIO
    elif name.startswith("SM_Piston_") or name.startswith("SM_ConRod_"):
        c = int(name[-1]) - 1
        dz = piston_pin_z(c, th) - PIN_REST_Z[c]
        if name.startswith("SM_ConRod_"):
            roll = rod_roll(c, th)
    if name in EXPLODE:
        off, _, _ = EXPLODE[name]
        a = explode_amount(name, f)
        dx += off[0] * a
        dy += off[1] * a
        dz += off[2] * a + bob(name, f)
    return roll, (dx, dy, dz)


def root_motion(f):
    """Whole-engine rock on its mounts (torque reaction) - secondary action."""
    th = crank_angle(f)
    roll = 0.0
    dz = 0.0
    if is_running(f):
        rps = crank_rps(f)
        amp = 0.10 + 0.05 * min(rps, 2.2)
        roll += amp * math.sin(2 * math.radians(th) + 0.6)
        dz += 0.035 * math.sin(2 * math.radians(th))
    if 300 <= f < 345:                              # ignition kick, damped
        t = f - 300
        roll += 1.3 * math.exp(-t / 9.0) * math.sin(2 * math.pi * t / 8.0)
    roll += 0.55 * smoothstep(1215, 1300, f) * (1 - smoothstep(1380, 1395, f))   # lean under load
    if 1380 <= f < 1440:                            # spring back on throttle-off
        t = f - 1380
        roll += -0.35 * math.exp(-t / 10.0) * math.sin(2 * math.pi * t / 14.0)
    return roll, (0.0, 0.0, dz)


# =============================================================================
# 5) Cameras
# =============================================================================
def _noise3(f, amp, seed):
    return (amp * (math.sin(f * 1.7 + seed) * 0.6 + math.sin(f * 3.1 + seed * 2) * 0.4),
            amp * (math.sin(f * 2.3 + seed * 3) * 0.6 + math.sin(f * 4.3 + seed) * 0.4),
            amp * (math.sin(f * 1.9 + seed * 5) * 0.6 + math.sin(f * 3.7 + seed * 4) * 0.4))


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def camera_sample(shot, f):
    """Return dict(pos, target, focal, fstop) for a shot at frame f (Unreal cm)."""
    name, s, e = shot
    u = smootherstep(s, e, f)
    lin = clamp((f - s) / float(e - s))
    if name == "CAM_01_Reveal":
        P = lerp3((-260, 215, 70), (-175, 150, 48), u)
        T = lerp3((0, 0, 10), (0, 0, 8), u)
        return dict(pos=P, target=T, focal=lerp(38, 42, u), fstop=4.0)
    if name == "CAM_02_Ignition":
        # face-on to the timing drive: crank pulley close-up, then reveal belt + gold cam pulleys
        a = smootherstep(180, 300, f)
        b = smootherstep(300, 419, f)
        P = lerp3(lerp3((-100, 26, 0), (-94, 18, 4), a), (-135, 34, 20), b)
        T = lerp3((-22, 1, 5), (-21, 1, 17), b)
        if 300 <= f < 330:
            P = _add(P, _noise3(f, 0.8 * math.exp(-(f - 300) / 8.0), 1.0))
        return dict(pos=P, target=T, focal=lerp(44, 31, b), fstop=2.8)
    if name == "CAM_03_Inside":
        P = lerp3((-24, 82, 14), (24, 82, 12), lerp(lin, u, 0.5))
        T = lerp3((-14, 0, 10), (14, 0, 9), lerp(lin, u, 0.5))
        return dict(pos=P, target=T, focal=lerp(35, 45, u), fstop=2.8)
    if name == "CAM_04_Exploded":
        ang = math.radians(lerp(130, 25, u))
        opening = smoothstep(780, 905, f)
        closing = smoothstep(1030, 1139, f)
        rad = lerp(190, 320, opening) - 110 * closing
        P = (rad * math.cos(ang), rad * math.sin(ang), lerp(40, 92, u))
        T = (0, 4, lerp(10, 22, opening) - 12 * closing)
        return dict(pos=P, target=T, focal=lerp(32, 26, opening) + 4 * closing, fstop=lerp(5.6, 4.0, closing))
    if name == "CAM_05_FullPower":
        P = lerp3((165, 140, -28), (115, 110, -12), u)
        T = lerp3((12, 0, 10), (18, 0, 8), u)
        if 1290 <= f < 1385:
            P = _add(P, _noise3(f, 0.25, 7.0))
        return dict(pos=P, target=T, focal=lerp(26, 30, u), fstop=2.8)
    if name == "CAM_06_Hero":
        P = lerp3((-150, 160, 25), (-230, 230, 95), u)
        T = lerp3((0, 0, 5), (21, 21, -2), u)
        return dict(pos=P, target=T, focal=lerp(45, 32, u), fstop=4.0)
    raise KeyError(name)


def look_at_rotator(pos, target):
    """Unreal (pitch, yaw) in degrees for a camera at pos looking at target."""
    dx, dy, dz = target[0] - pos[0], target[1] - pos[1], target[2] - pos[2]
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.atan2(dz, math.sqrt(dx * dx + dy * dy)))
    return pitch, yaw


def dist(a, b):
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3)))


# =============================================================================
# 6) Lights (positions in Unreal cm, intensities in candela)
# =============================================================================
LIGHTS = {
    # name: type, location, aim target, base intensity (cd), extra settings
    "LGT_Key":       dict(type="rect",  loc=(-90, 140, 150),  aim=(0, 0, 10),   cd=120.0, size=(80, 50),   kelvin=6200),
    "LGT_Fill":      dict(type="rect",  loc=(140, 110, 40),   aim=(0, 0, 5),    cd=18.0,  size=(100, 70),  kelvin=8000),
    "LGT_Top":       dict(type="rect",  loc=(0, 0, 170),      aim=(0, 0, 0),    cd=35.0,  size=(90, 50),   kelvin=5600),
    "LGT_Rim_Left":  dict(type="spot",  loc=(-110, -160, 140), aim=(0, 0, 15),  cd=400.0, cone=25,         kelvin=4500),
    "LGT_Rim_Right": dict(type="spot",  loc=(120, -150, 120), aim=(0, 0, 10),   cd=350.0, cone=25,         kelvin=7500),
    "LGT_FloorPool": dict(type="spot",  loc=(0, 0, 300),      aim=(0, 0, -75),  cd=250.0, cone=32,         kelvin=5200),
    "LGT_Title":     dict(type="spot",  loc=(40, 120, 150),   aim=(190, -20, -53), cd=900.0, cone=18,      kelvin=5000,
                          channel=1),
}
COMBUSTION_CD = 3.0
COMBUSTION_RGB = (1.0, 0.42, 0.12)


def light_value(name, f):
    """(intensity multiplier, colour temperature K) for a light at frame f."""
    k = LIGHTS[name]["kelvin"]
    if name in ("LGT_Rim_Left", "LGT_Rim_Right"):
        m = smoothstep(15, 75, f) * (1 + 0.35 * smoothstep(1215, 1300, f) * (1 - smoothstep(1420, 1460, f)))
        return m, k
    if name == "LGT_Key":
        m = keyed([(75, 0.0), (77, 0.35), (79, 0.05), (82, 0.7), (84, 0.25), (88, 1.0)], f, ease=smoothstep) if f < 88 else 1.0
        m *= 1 - 0.5 * smoothstep(440, 470, f) * (1 - smoothstep(760, 790, f))
        m *= 1 + 0.15 * smoothstep(1215, 1300, f) * (1 - smoothstep(1420, 1460, f))
        kel = keyed([(0, 6200), (300, 6200), (330, 4700), (780, 4700), (800, 5600), (1140, 5600),
                     (1300, 4200), (1440, 4200), (1500, 5200)], f)
        return m, kel
    if name == "LGT_Fill":
        m = smoothstep(100, 160, f) * (1 - 0.6 * smoothstep(440, 470, f) * (1 - smoothstep(760, 790, f)))
        return m, k
    if name == "LGT_Top":
        return smoothstep(120, 180, f), k
    if name == "LGT_FloorPool":
        return smoothstep(30, 90, f), k
    if name == "LGT_Title":
        if f < 1462:
            return 0.0, k
        return (keyed([(1462, 0.0), (1466, 0.6), (1469, 0.2), (1474, 1.0)], f) if f < 1474 else 1.0), k
    return 1.0, k


def combustion(cyl, f):
    """Flash intensity multiplier for one cylinder (follows the firing order)."""
    if not is_running(f):
        return 0.0
    th = crank_angle(f)
    start = max(a for a, b in RUN_WINDOWS if a <= f)
    rps = max(crank_rps(f), 0.05)
    decay = 34.0 + 12.0 * rps
    rel = th - FIRE_ANGLE[cyl]
    d = rel % 720.0
    fired_at = th - d
    boost = 1.6 if 300 <= f < 330 else (1.35 if 1215 <= f < 1390 else 1.0)
    out = 0.0
    if fired_at >= crank_angle(start) and d < 150.0:
        out = math.exp(-d / decay) * boost
    if d > 708.0:                                    # spark just before TDC
        out = max(out, 0.25 * (d - 708.0) / 12.0)
    return out


TITLE_RISE = (1452, 1500, -42.0)     # start, end, hidden depth (cm below its final height)


def title_offset_z(f):
    """Title waits under the floor, then rises into its spotlight (ease-out-back)."""
    a, b, depth = TITLE_RISE
    if f < a:
        return depth
    return depth * (1.0 - ease_out_back((f - a) / float(b - a), 1.1))


def fade(f):
    """1 = black, 0 = clear (Sequencer Fade track)."""
    if f < 24:
        return 1.0 - smoothstep(0, 24, f)
    if f >= 1608:
        return smoothstep(1608, 1646, f)
    return 0.0


# =============================================================================
# 7) V1 DRAFT sequence (first attempt - kept as incremental evidence)
# =============================================================================
DRAFT_FRAMES = 300


def draft_camera(f):
    ang = math.radians(150 - 70 * smootherstep(0, DRAFT_FRAMES - 1, f))
    P = (260 * math.cos(ang), 260 * math.sin(ang), 70)
    return dict(pos=P, target=(0, 0, 10), focal=35.0, fstop=8.0)


def draft_crank(f):
    return f * 0.5 * 360.0 / FPS          # constant 0.5 rev/s, no easing (draft)


def draft_part_motion(name, f):
    th = draft_crank(f)
    roll, dz = 0.0, 0.0
    if name in CRANK_GROUP:
        roll = th
    elif name in CAM_GROUP:
        roll = th * CAM_RATIO
    elif name == "SM_Tensioner":
        roll = th * TENSIONER_RATIO
    elif name.startswith("SM_Piston_") or name.startswith("SM_ConRod_"):
        c = int(name[-1]) - 1
        dz = piston_pin_z(c, th) - PIN_REST_Z[c]
        if name.startswith("SM_ConRod_"):
            roll = rod_roll(c, th)
    return roll, (0.0, 0.0, dz)


# =============================================================================
# Self-test (python f21ga_anim.py)
# =============================================================================
if __name__ == "__main__":
    print("frames:", N_FRAMES, "duration s:", N_FRAMES / FPS)
    print("crank at stop:", round(CRANK[STOP_FRAME], 3), " mod 720 =", round(CRANK[STOP_FRAME] % 720, 6))
    print("crank at end:", round(CRANK[N_FRAMES], 1), "deg =", round(CRANK[N_FRAMES] / 360, 1), "rev")
    print("max deg/frame:", round(max(CRANK[i + 1] - CRANK[i] for i in range(N_FRAMES)), 2))
    # kinematic check: rod big end must sit on the crank pin at every frame
    worst = 0.0
    for f in range(N_FRAMES):
        th = crank_angle(f)
        for c in range(4):
            phi = math.radians(th + CYL_PHASE[c])
            pin = (R * math.sin(phi), R * math.cos(phi))
            zp = piston_pin_z(c, th)
            rr = math.radians(rod_roll(c, th))
            big = (-L * math.sin(rr) * -1 * -1, zp - L * math.cos(rr))
            big = (L * math.sin(-rr), zp - L * math.cos(rr))
            worst = max(worst, math.hypot(big[0] - pin[0], big[1] - pin[1]))
    print("max rod big-end error (cm):", worst)
    fl = [sum(combustion(c, f) > 0.5 for f in range(N_FRAMES)) for c in range(4)]
    print("frames with bright flash per cylinder:", fl)
