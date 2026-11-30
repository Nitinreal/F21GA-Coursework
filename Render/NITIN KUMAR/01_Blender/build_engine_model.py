"""
build_engine_model.py  -  F21GA Part 2 (Engine Animation), Blender 5.2 LTS
===========================================================================
Procedurally models a stylised, CUTAWAY inline-four petrol engine ("IGNITION")
plus a small studio set, ready for export to Unreal Engine.

Why a script?  Every moving part needs an exact pivot (crank axis, wrist pin,
camshaft axis) and exact dimensions so the animation in Unreal can use the real
crank-slider equations. Building the model from numbers guarantees that.

Stages written by this script (incremental evidence):
    Engine_V01_Blockout.blend   - primitive block-out, proportions only
    Engine_V02_Detail.blend     - detailed parts, NON-destructive modifiers live
                                  (bevels, booleans for bores/cutaway)
    Engine_V03_Materials.blend  - modifiers applied, UVs, PBR materials+textures
    Engine_V04_Final.blend      - final engine + studio set, export-ready
    Engine_Assembly.fbx         - every engine part as a separate mesh
    Studio_Set.fbx              - floor, display ring, title text
    rig_manifest.json           - pivots/bounds for the Unreal scripts

How to run
    * In Blender: Scripting workspace -> Open -> this file -> Run Script.
      Files are written to OUT_DIR below (edit it) or next to this script.
    * Headless:  blender -b -P build_engine_model.py -- --out <folder>

Coordinate notes (very important for the Unreal pipeline)
    Blender: metres, right-handed, Z up.   Crank axis = Blender X axis.
    Unreal : centimetres, left-handed, Z up.
    With Blender's default FBX axes (-Z forward, Y up) and Unreal's default
    import, a point (x, y, z) in Blender arrives as (100x, -100y, 100z).
    The CUTAWAY faces Blender -Y, i.e. Unreal +Y.
"""
import bpy
import bmesh
import json
import math
import os
import sys
from math import pi, sin, cos, radians
from mathutils import Vector, Matrix
from mathutils.geometry import tessellate_polygon

# ----------------------------------------------------------------------------
# Paths
# ----------------------------------------------------------------------------
HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
OUT_DIR = os.path.join(HERE, "..")              # kit root by default
if "--out" in sys.argv:
    OUT_DIR = sys.argv[sys.argv.index("--out") + 1]
BLEND_DIR = os.path.join(OUT_DIR, "01_Blender")
EXPORT_DIR = os.path.join(OUT_DIR, "02_Export")
TEX_DIR = os.path.join(EXPORT_DIR, "Textures")
RENDER_DIR = os.path.join(OUT_DIR, "01_Blender", "version_renders")
DO_RENDERS = "--no-renders" not in sys.argv
RENDER_SAMPLES = 40

# ----------------------------------------------------------------------------
# Engine dimensions (metres) - a 1.6 L square engine (80 mm bore x 80 mm stroke)
# ----------------------------------------------------------------------------
R_CRANK = 0.040            # crank throw = stroke / 2
L_ROD = 0.140              # connecting rod length, centre to centre
R_BORE = 0.040
CYL_X = [-0.135, -0.045, 0.045, 0.135]
CYL_PHASE = [0.0, 180.0, 180.0, 0.0]          # crank-pin angle at rest (deg)
MAIN_X = [-0.18, -0.09, 0.0, 0.09, 0.18]
DECK_Z = 0.215
HEAD_TOP = 0.305
COVER_TOP = 0.348
CAM_Y = 0.050                                  # cam axes at y = -CAM_Y (intake) / +CAM_Y (exhaust)
CAM_Z = 0.290
FRONT_X = -0.215                               # timing-drive plane
TENS_Y, TENS_Z = -0.070, 0.130                 # timing belt idler (tensioner)
FLOOR_Z = -0.75
PIN_REST_Z = [R_CRANK * cos(radians(a)) + L_ROD for a in CYL_PHASE]   # 0.18 / 0.10
CUTAWAY = dict(x0=-0.165, x1=0.165, y0=-0.30, y1=0.0, z0=-0.07, z1=0.245)

# ----------------------------------------------------------------------------
# Materials (names are kept identical in Unreal so slots can be matched)
# (base colour, metallic, roughness, roughness variation, normal tex, normal strength)
# ----------------------------------------------------------------------------
MATERIALS = {
    "M_CastIron":      ((0.105, 0.105, 0.11), 0.85, 0.58, 0.25, "T_CastIron_N.png", 0.8),
    "M_BoreLiner":     ((0.62, 0.62, 0.64), 1.0, 0.16, 0.08, "T_Brushed_N.png", 0.3),
    "M_SectionRed":    ((0.50, 0.022, 0.018), 0.0, 0.38, 0.06, None, 0.0),
    "M_AluCast":       ((0.58, 0.58, 0.60), 1.0, 0.42, 0.22, "T_CastIron_N.png", 0.45),
    "M_AluPolished":   ((0.86, 0.86, 0.88), 1.0, 0.10, 0.05, "T_Brushed_N.png", 0.35),
    "M_SteelPolished": ((0.72, 0.72, 0.74), 1.0, 0.08, 0.04, "T_Brushed_N.png", 0.25),
    "M_SteelForged":   ((0.33, 0.33, 0.35), 1.0, 0.34, 0.20, "T_CastIron_N.png", 0.35),
    "M_PistonAlu":     ((0.70, 0.70, 0.72), 1.0, 0.26, 0.14, "T_Brushed_N.png", 0.4),
    "M_RingSteel":     ((0.18, 0.18, 0.19), 1.0, 0.22, 0.06, None, 0.0),
    "M_Bearing":       ((0.80, 0.55, 0.28), 1.0, 0.20, 0.08, None, 0.0),
    "M_RedPaint":      ((0.30, 0.010, 0.010), 0.0, 0.24, 0.10, None, 0.0),
    "M_Gold":          ((0.85, 0.62, 0.22), 1.0, 0.22, 0.10, "T_Brushed_N.png", 0.3),
    "M_BlackPlastic":  ((0.025, 0.025, 0.028), 0.0, 0.45, 0.15, None, 0.0),
    "M_Rubber":        ((0.03, 0.03, 0.032), 0.0, 0.75, 0.10, "T_Fabric_N.png", 0.6),
    "M_HeatSteel":     ((0.45, 0.36, 0.34), 1.0, 0.30, 0.25, "T_Brushed_N.png", 0.3),
    "M_Oil":           ((0.20, 0.10, 0.015), 0.0, 0.04, 0.0, None, 0.0),
    "M_FloorDark":     ((0.018, 0.018, 0.02), 0.0, 0.20, 0.30, None, 0.0),
    "M_RingGlow":      ((1.0, 0.55, 0.20), 0.0, 0.5, 0.0, None, 0.0),
    "M_TitleWhite":    ((0.80, 0.80, 0.80), 0.0, 0.45, 0.05, None, 0.0),
}
EMISSIVE = {"M_RingGlow": ((1.0, 0.45, 0.12), 6.0)}
ROUGH_TEX = {"M_FloorDark": "T_Floor_Rough.png", "M_AluPolished": "T_Brushed_Rough.png",
             "M_SteelPolished": "T_Brushed_Rough.png", "M_BoreLiner": "T_Brushed_Rough.png"}


# ============================================================================
# Small geometry toolkit (bmesh based - works in the UI and headless)
# ============================================================================
AX = {"X": Vector((1, 0, 0)), "Y": Vector((0, 1, 0)), "Z": Vector((0, 0, 1))}


def axis_frame(axis):
    """Return (A, U, V): axis direction and two perpendicular directions."""
    if axis == "X":
        return Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    if axis == "Y":
        return Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((1, 0, 0))
    return Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0))


class Part:
    """Collects geometry for one object; geometry is built in WORLD space."""

    def __init__(self, name, mats):
        self.name = name
        self.mats = list(mats)
        self.bm = bmesh.new()

    def m(self, matname):
        if matname not in self.mats:
            self.mats.append(matname)
        return self.mats.index(matname)

    # -- primitives ---------------------------------------------------------
    def box(self, c, s, mat):
        c, s = Vector(c), Vector(s) * 0.5
        vs = [self.bm.verts.new(c + Vector((sx * s.x, sy * s.y, sz * s.z)))
              for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        idx = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        for q in idx:
            f = self.bm.faces.new([vs[i] for i in q])
            f.material_index = self.m(mat)

    def lathe(self, profile, origin, axis, mat, segs=48, phase=0.0):
        """Revolve [(radius, height), ...] around an axis through origin."""
        A, U, V = axis_frame(axis)
        o = Vector(origin)
        rings = []
        for r, h in profile:
            if r < 1e-9:
                rings.append([self.bm.verts.new(o + A * h)])
            else:
                rings.append([self.bm.verts.new(o + A * h + (U * cos(2 * pi * k / segs + phase)
                                                             + V * sin(2 * pi * k / segs + phase)) * r)
                              for k in range(segs)])
        mi = self.m(mat)
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            if len(r0) == 1 and len(r1) == 1:
                continue
            for k in range(segs):
                k2 = (k + 1) % segs
                if len(r0) == 1:
                    f = self.bm.faces.new((r0[0], r1[k], r1[k2]))
                elif len(r1) == 1:
                    f = self.bm.faces.new((r0[k], r1[0], r0[k2]))
                else:
                    f = self.bm.faces.new((r0[k], r1[k], r1[k2], r0[k2]))
                f.material_index = mi

    def cyl(self, origin, axis, h0, h1, r, mat, segs=48, phase=0.0):
        self.lathe([(0, h0), (r, h0), (r, h1), (0, h1)], origin, axis, mat, segs, phase)

    def ring(self, origin, axis, h0, h1, r_in, r_out, mat, segs=48):
        """Closed annular solid (washer / tube)."""
        A, U, V = axis_frame(axis)
        o = Vector(origin)
        pts = [(r_in, h0), (r_out, h0), (r_out, h1), (r_in, h1)]
        rings = [[self.bm.verts.new(o + A * h + (U * cos(2 * pi * k / segs) + V * sin(2 * pi * k / segs)) * r)
                  for k in range(segs)] for r, h in pts]
        mi = self.m(mat)
        for i in range(4):
            r0, r1 = rings[i], rings[(i + 1) % 4]
            for k in range(segs):
                k2 = (k + 1) % segs
                self.bm.faces.new((r0[k], r1[k], r1[k2], r0[k2])).material_index = mi

    def prism(self, loops, axis, h0, h1, mat, origin=(0, 0, 0)):
        """Extrude 2D loops [outer, hole, hole...] (u,v) along an axis from h0 to h1."""
        A, U, V = axis_frame(axis)
        o = Vector(origin)
        mi = self.m(mat)
        flat = []
        bottoms, tops = [], []
        for loop in loops:
            a = [self.bm.verts.new(o + A * h0 + U * u + V * v) for u, v in loop]
            b = [self.bm.verts.new(o + A * h1 + U * u + V * v) for u, v in loop]
            n = len(loop)
            for k in range(n):
                self.bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])).material_index = mi
            bottoms += a
            tops += b
            flat.append([Vector((u, v, 0)) for u, v in loop])
        tris = tessellate_polygon(flat)
        for t in tris:
            try:
                self.bm.faces.new([bottoms[i] for i in t]).material_index = mi
            except ValueError:
                pass
            try:
                self.bm.faces.new([tops[i] for i in reversed(t)]).material_index = mi
            except ValueError:
                pass

    def torus(self, origin, axis, R, r, mat, segs=96, rsegs=12):
        A, U, V = axis_frame(axis)
        o = Vector(origin)
        rings = []
        for k in range(segs):
            a = 2 * pi * k / segs
            d = U * cos(a) + V * sin(a)
            rings.append([self.bm.verts.new(o + d * (R + r * cos(2 * pi * j / rsegs)) + A * r * sin(2 * pi * j / rsegs))
                          for j in range(rsegs)])
        mi = self.m(mat)
        for k in range(segs):
            r0, r1 = rings[k], rings[(k + 1) % segs]
            for j in range(rsegs):
                j2 = (j + 1) % rsegs
                self.bm.faces.new((r0[j], r1[j], r1[j2], r0[j2])).material_index = mi

    def add_mesh(self, me, mat, matrix=Matrix()):
        """Copy a Mesh datablock (e.g. converted curve/text) into this part."""
        vs = [self.bm.verts.new(matrix @ v.co) for v in me.vertices]
        mi = self.m(mat)
        for p in me.polygons:
            try:
                self.bm.faces.new([vs[i] for i in p.vertices]).material_index = mi
            except ValueError:
                pass

    # -- finish -------------------------------------------------------------
    def build(self, origin, collection, face_up=False):
        bm = self.bm
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if face_up:                      # open surfaces (floor): force normals to +Z
            for f in bm.faces:
                if f.normal.z < 0:
                    f.normal_flip()
        o = Vector(origin)
        for v in bm.verts:
            v.co -= o
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        for mn in self.mats:
            me.materials.append(get_material(mn))
        obj = bpy.data.objects.new(self.name, me)
        obj.location = o
        collection.objects.link(obj)
        smooth_by_angle(obj, 32)
        return obj


def smooth_by_angle(obj, deg):
    me = obj.data
    me.shade_smooth()
    try:
        me.set_sharp_from_angle(angle=radians(deg))
    except Exception:
        pass


def hull2d(points):
    """Andrew monotone-chain convex hull (CCW)."""
    pts = sorted(set((round(x, 7), round(y, 7)) for x, y in points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def circle_pts(c, r, n=48, a0=0.0, a1=2 * pi):
    return [(c[0] + r * cos(a0 + (a1 - a0) * k / n), c[1] + r * sin(a0 + (a1 - a0) * k / n)) for k in range(n)]


def circle_loop(c, r, n=48, reverse=False):
    pts = circle_pts(c, r, n)
    return list(reversed(pts)) if reverse else pts


def gear_loop(r_root, r_tip, teeth, samples=8, phase=0.0):
    pts = []
    for t in range(teeth):
        for s in range(samples):
            f = s / samples
            a = 2 * pi * (t + f) / teeth + phase
            # trapezoid tooth: rise 0-0.2, top 0.2-0.5, fall 0.5-0.7, root 0.7-1
            if f < 0.2:
                h = f / 0.2
            elif f < 0.5:
                h = 1.0
            elif f < 0.7:
                h = 1.0 - (f - 0.5) / 0.2
            else:
                h = 0.0
            r = r_root + (r_tip - r_root) * h
            pts.append((r * cos(a), r * sin(a)))
    return pts


def to_mesh_from_curve_obj(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    return me


def pipe_mesh(points, radius, res_u=24):
    cu = bpy.data.curves.new("tmp_pipe", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 5
    cu.use_fill_caps = True
    cu.resolution_u = res_u
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, p in zip(sp.bezier_points, points):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    ob = bpy.data.objects.new("tmp_pipe", cu)
    bpy.context.scene.collection.objects.link(ob)
    me = to_mesh_from_curve_obj(ob)
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    return me


def text_mesh(body, size, extrude, bevel=0.0):
    cu = bpy.data.curves.new("tmp_text", "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.bevel_depth = bevel
    cu.bevel_resolution = 1
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.resolution_u = 4
    ob = bpy.data.objects.new("tmp_text", cu)
    bpy.context.scene.collection.objects.link(ob)
    me = to_mesh_from_curve_obj(ob)
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    return me


# ============================================================================
# Materials
# ============================================================================
_MAT_CACHE = {}
_IMG_CACHE = {}


def load_img(fname, non_color=True):
    path = os.path.join(TEX_DIR, fname)
    if not os.path.exists(path):
        return None
    if fname in _IMG_CACHE:
        return _IMG_CACHE[fname]
    img = bpy.data.images.load(path, check_existing=True)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    _IMG_CACHE[fname] = img
    return img


def get_material(name):
    """Plain placeholder material (V01/V02) - upgraded to full PBR in V03."""
    if name in _MAT_CACHE:
        return _MAT_CACHE[name]
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    base = MATERIALS.get(name, ((0.5, 0.5, 0.5), 0, 0.5, 0, None, 0))[0]
    mat.diffuse_color = (*base, 1.0)
    _MAT_CACHE[name] = mat
    return mat


def upgrade_material(mat):
    """Build a Principled BSDF network: base/metal/rough + roughness map + normal map."""
    name = mat.name
    if name not in MATERIALS:
        return
    base, metal, rough, var, ntex, nstr = MATERIALS[name]
    try:
        mat.use_nodes = True
    except Exception:
        pass
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (300, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (*base, 1.0)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.location = (-700, 0)
    uv.uv_map = "UVMap"
    rimg = load_img(ROUGH_TEX.get(name, "T_Noise_Rough.png"))
    if rimg is not None and var > 0:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = rimg
        t.location = (-450, 150)
        nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.location = (0, 150)
        mr.inputs["To Min"].default_value = max(0.02, rough - var * 0.5)
        mr.inputs["To Max"].default_value = min(1.0, rough + var * 0.5)
        nt.links.new(t.outputs["Color"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    if ntex:
        nimg = load_img(ntex)
        if nimg is not None:
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = nimg
            t.location = (-450, -200)
            nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.location = (0, -200)
            nm.inputs["Strength"].default_value = nstr
            nt.links.new(t.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if name in EMISSIVE:
        col, strength = EMISSIVE[name]
        bsdf.inputs["Emission Color"].default_value = (*col, 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
    mat.diffuse_color = (*base, 1.0)
    mat.metallic = metal
    mat.roughness = rough


# ============================================================================
# Scene helpers
# ============================================================================
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MAT_CACHE.clear()
    _IMG_CACHE.clear()
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    return sc


def collection(name, parent=None, hidden=False):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in (parent or bpy.context.scene.collection).children:
        (parent or bpy.context.scene.collection).children.link(c)
    if hidden:                    # cutters: never rendered, but still evaluated by booleans
        c.hide_render = True
    return c


def add_bevel(obj, width=0.0025, segs=3, angle=35):
    m = obj.modifiers.new("Bevel", "BEVEL")
    m.width = width
    m.segments = segs
    m.limit_method = "ANGLE"
    m.angle_limit = radians(angle)
    m.use_clamp_overlap = True
    return m


def add_boolean(obj, cutter, name="Cut"):
    m = obj.modifiers.new(name, "BOOLEAN")
    m.operation = "DIFFERENCE"
    m.solver = "EXACT"
    m.use_self = True            # parts contain overlapping islands (bolts, bosses)
    if isinstance(cutter, bpy.types.Collection):
        m.operand_type = "COLLECTION"
        m.collection = cutter
    else:
        m.operand_type = "OBJECT"
        m.object = cutter
    try:
        m.material_mode = "TRANSFER"
    except Exception:
        pass
    return m


def cutter_obj(name, part_fn, mat, coll):
    p = Part(name, [mat])
    part_fn(p, mat)
    o = p.build((0, 0, 0), coll)
    o.display_type = "WIRE"
    o.hide_render = True
    return o


def apply_all_modifiers(obj):
    if not obj.modifiers:
        return
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    old = obj.data
    obj.modifiers.clear()
    obj.data = me
    me.name = obj.name
    if old.users == 0:
        bpy.data.meshes.remove(old)


def box_uv(obj, scale=0.25):
    """World-space box projection UVs (seam-free look with tileable textures)."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.verify()
    M = obj.matrix_world
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for lp in f.loops:
            co = M @ lp.vert.co
            if ax == 0:
                u, v = co.y, co.z
            elif ax == 1:
                u, v = co.x, co.z
            else:
                u, v = co.x, co.y
            lp[uvl].uv = (u / scale, v / scale)
    bm.to_mesh(me)
    bm.free()
    if me.uv_layers:
        me.uv_layers[0].name = "UVMap"


def split_sharp_edges(obj):
    """Physically split hard edges so ANY importer (legacy FBX or Interchange,
    with or without imported normals) reproduces the same hard/soft shading."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.split_edges(bm, edges=[e for e in bm.edges if not e.smooth])
    bm.to_mesh(me)
    bm.free()


def join_into(target, src):
    """Merge src (modifiers already applied) into target, keeping materials."""
    tm = target.data
    bm = bmesh.new()
    bm.from_mesh(tm)
    names = [m.name for m in tm.materials]
    remap = []
    for m in src.data.materials:
        if m.name not in names:
            tm.materials.append(m)
            names.append(m.name)
        remap.append(names.index(m.name))
    inv = target.matrix_world.inverted() @ src.matrix_world
    vs = [bm.verts.new(inv @ v.co) for v in src.data.vertices]
    for p in src.data.polygons:
        try:
            f = bm.faces.new([vs[i] for i in p.vertices])
            f.material_index = remap[p.material_index] if remap else 0
        except ValueError:
            pass
    bm.to_mesh(tm)
    bm.free()
    bpy.data.objects.remove(src)


# ============================================================================
# V01 - BLOCK-OUT (proportions only)
# ============================================================================
def build_blockout(eng):
    def simple(name, fn, origin=(0, 0, 0), mat="M_CastIron"):
        p = Part(name, [mat])
        fn(p, mat)
        return p.build(origin, eng)

    simple("SM_Engine_Block", lambda p, m: p.box((0, 0, 0.075), (0.38, 0.19, 0.28), m))
    simple("SM_Cylinder_Head", lambda p, m: p.box((0, 0, 0.26), (0.38, 0.20, 0.09), m), mat="M_AluCast")
    simple("SM_Cam_Cover", lambda p, m: p.box((0, 0, 0.327), (0.37, 0.176, 0.043), m), mat="M_RedPaint")
    simple("SM_Oil_Pan", lambda p, m: p.box((0, 0, -0.118), (0.36, 0.17, 0.105), m), mat="M_AluCast")
    simple("SM_Crankshaft", lambda p, m: p.cyl((0, 0, 0), "X", -0.25, 0.21, 0.03, m, 24), mat="M_SteelForged")
    simple("SM_Flywheel", lambda p, m: p.cyl((0, 0, 0), "X", 0.212, 0.24, 0.138, m, 32), (0.222, 0, 0), "M_SteelForged")
    for i, x in enumerate(CYL_X):
        z = PIN_REST_Z[i]
        simple(f"SM_Piston_{i+1}", lambda p, m, x=x, z=z: p.cyl((x, 0, z), "Z", -0.025, 0.03, 0.0395, m, 24),
               (x, 0, z), "M_PistonAlu")
        simple(f"SM_ConRod_{i+1}", lambda p, m, x=x, z=z: p.box((x, 0, z - L_ROD / 2), (0.02, 0.03, L_ROD), m),
               (x, 0, z), "M_SteelForged")


# ============================================================================
# V02 - DETAILED PARTS
# ============================================================================
def build_engine(eng, cut):
    objs = {}

    # ---------------- ENGINE BLOCK (cast iron, cutaway) --------------------
    p = Part("SM_Engine_Block", ["M_CastIron"])
    prof = [(-0.085, 0.215), (0.085, 0.215), (0.085, 0.07), (0.098, 0.04), (0.098, -0.065),
            (-0.098, -0.065), (-0.098, 0.04), (-0.085, 0.07)]
    p.prism([[(-u, v) for u, v in prof]], "X", -0.19, 0.19, "M_CastIron")  # YZ profile
    # timing-belt idler bracket (static, behind the belt plane)
    p.box((-0.197, TENS_Y + 0.018, TENS_Z - 0.012), (0.013, 0.05, 0.03), "M_CastIron")
    # engine mount bosses on the exhaust side
    for x in (-0.12, 0.12):
        p.box((x, 0.104, 0.02), (0.05, 0.016, 0.05), "M_CastIron")
    block = p.build((0, 0, 0), eng)

    cc = collection("Cutters_Block", cut)
    for i, x in enumerate(CYL_X):
        cutter_obj(f"CUT_Bore_{i+1}", lambda q, m, x=x: q.cyl((x, 0, 0), "Z", 0.045, 0.26, R_BORE + 0.0005, m, 64),
                   "M_BoreLiner", cc)
        cutter_obj(f"CUT_Chamber_{i+1}",
                   lambda q, m, x=x: (q.cyl((0, 0, 0), "X", x - 0.035, x + 0.035, 0.079, m, 48),
                                      q.box((x, 0, 0.035), (0.07, 0.15, 0.07), m)),
                   "M_CastIron", cc)
        cutter_obj(f"CUT_Jacket_{i+1}", lambda q, m, x=x: q.ring((x, 0, 0), "Z", 0.10, 0.205, 0.047, 0.055, m, 48),
                   "M_CastIron", cc)
    cutter_obj("CUT_Main_Tunnel", lambda q, m: q.cyl((0, 0, 0), "X", -0.25, 0.25, 0.0258, m, 48), "M_Bearing", cc)
    add_bevel(block, 0.003)
    add_boolean(block, cc, "Bores_Chambers")
    cw = cutter_obj("CUT_Cutaway", lambda q, m: q.box(
        ((CUTAWAY["x0"] + CUTAWAY["x1"]) / 2, (CUTAWAY["y0"] + CUTAWAY["y1"]) / 2, (CUTAWAY["z0"] + CUTAWAY["z1"]) / 2),
        (CUTAWAY["x1"] - CUTAWAY["x0"], CUTAWAY["y1"] - CUTAWAY["y0"], CUTAWAY["z1"] - CUTAWAY["z0"]), m),
        "M_SectionRed", cut)
    add_boolean(block, cw, "Cutaway")
    objs["block"] = block

    # ---------------- CYLINDER HEAD (cast aluminium) -----------------------
    p = Part("SM_Cylinder_Head", ["M_AluCast"])
    p.box((0, 0, (DECK_Z + HEAD_TOP) / 2), (0.38, 0.20, HEAD_TOP - DECK_Z), "M_AluCast")
    # gasket line (thin dark band)
    p.box((0, 0, DECK_Z + 0.002), (0.382, 0.202, 0.004), "M_SteelForged")
    head = p.build((0, 0, 0), eng)
    ch = collection("Cutters_Head", cut)
    for i, x in enumerate(CYL_X):
        def dome(q, m, x=x):
            q.lathe([(0, -0.001)] + [(0.0395 * cos(a), 0.014 * sin(a)) for a in
                                     [k * pi / 2 / 8 for k in range(0, 9)]][:-1] + [(0, 0.014)],
                    (x, 0, DECK_Z), "Z", m, 48)
        cutter_obj(f"CUT_CombChamber_{i+1}", dome, "M_AluCast", ch)
        cutter_obj(f"CUT_PlugHole_{i+1}", lambda q, m, x=x: q.cyl((x, 0, 0), "Z", DECK_Z, HEAD_TOP + 0.01, 0.008, m, 24),
                   "M_SteelForged", ch)
    for s in (-1, 1):
        cutter_obj(f"CUT_CamTrough_{'In' if s < 0 else 'Ex'}",
                   lambda q, m, s=s: q.cyl((0, s * CAM_Y, CAM_Z), "X", -0.25, 0.25, 0.0245, m, 48),
                   "M_SteelForged", ch)
    add_bevel(head, 0.003)
    add_boolean(head, ch, "Chambers_Troughs")
    add_boolean(head, cw, "Cutaway")
    objs["head"] = head

    # ---------------- CAM COVER (red paint, raised lettering) --------------
    # Body gets a soft bevel + boolean plug wells; lettering/bolts are kept in a
    # separate "details" object in V02 (a bevel would melt the letters) and are
    # merged into the cover in V03.
    p = Part("SM_Cam_Cover", ["M_RedPaint"])
    p.box((0, 0, (HEAD_TOP + COVER_TOP) / 2), (0.37, 0.176, COVER_TOP - HEAD_TOP), "M_RedPaint")
    cover = p.build((0, 0, 0), eng)
    d = Part("SM_Cam_Cover_Details", ["M_AluPolished"])
    d.box((0, 0, COVER_TOP + 0.0028), (0.33, 0.06, 0.0056), "M_AluPolished")          # centre plateau
    tm = text_mesh("F21GA   DOHC 16V", 0.026, 0.0018)
    d.add_mesh(tm, "M_AluPolished", Matrix.Translation((0, -0.058, COVER_TOP + 0.0016)))
    bpy.data.meshes.remove(tm)
    tm = text_mesh("IGNITION  1.6", 0.022, 0.0018)
    d.add_mesh(tm, "M_AluPolished", Matrix.Translation((0, 0.058, COVER_TOP + 0.0016)))
    bpy.data.meshes.remove(tm)
    d.cyl((-0.09, 0.05, 0), "Z", COVER_TOP - 0.001, COVER_TOP + 0.012, 0.016, "M_BlackPlastic", 32)   # oil cap
    for x in (-0.17, -0.06, 0.06, 0.17):                                                            # bolts
        for y in (-0.078, 0.078):
            d.cyl((x, y, 0), "Z", COVER_TOP - 0.004, COVER_TOP + 0.0042, 0.0045, "M_SteelForged", 6)
    details = d.build((0, 0, 0), eng)
    cv = collection("Cutters_Cover", cut)
    for i, x in enumerate(CYL_X):
        cutter_obj(f"CUT_PlugWell_{i+1}", lambda q, m, x=x: q.cyl((x, 0, 0), "Z", HEAD_TOP + 0.01, COVER_TOP + 0.02, 0.0145, m, 32),
                   "M_BlackPlastic", cv)
    add_bevel(cover, 0.008, 4, 40)
    add_boolean(cover, cv, "PlugWells")
    add_boolean(details, cv, "PlugWells")
    objs["cover"] = cover
    objs["cover_details"] = details

    # ---------------- COIL PACKS --------------------------------------------
    p = Part("SM_Coil_Packs", ["M_BlackPlastic"])
    for x in CYL_X:
        p.cyl((x, 0, 0), "Z", HEAD_TOP + 0.02, COVER_TOP + 0.02, 0.011, "M_BlackPlastic", 24)
        p.box((x, 0, COVER_TOP + 0.034), (0.032, 0.04, 0.03), "M_BlackPlastic")
        p.box((x, 0, COVER_TOP + 0.0505), (0.034, 0.042, 0.004), "M_RedPaint")
        p.box((x, 0.026, COVER_TOP + 0.036), (0.014, 0.014, 0.016), "M_BlackPlastic")
    coils = p.build((0, 0, 0), eng)
    add_bevel(coils, 0.002, 2, 40)
    objs["coils"] = coils

    # ---------------- PISTONS ----------------------------------------------
    for i, x in enumerate(CYL_X):
        zp = PIN_REST_Z[i]
        p = Part(f"SM_Piston_{i+1}", ["M_PistonAlu"])
        prof = [(0.0, 0.0322), (0.020, 0.0318), (0.034, 0.0308), (0.0387, 0.0298), (0.0395, 0.0285),
                (0.0395, 0.0250), (0.0379, 0.0250), (0.0379, 0.0236), (0.0395, 0.0236),
                (0.0395, 0.0200), (0.0379, 0.0200), (0.0379, 0.0186), (0.0395, 0.0186),
                (0.0395, 0.0150), (0.0379, 0.0150), (0.0379, 0.0128), (0.0395, 0.0128),
                (0.0395, -0.0250), (0.0362, -0.0250), (0.0362, 0.0100), (0.0, 0.0120)]
        p.lathe(prof, (x, 0, zp), "Z", "M_PistonAlu", 64)
        for z0, z1 in ((0.0237, 0.0249), (0.0187, 0.0199), (0.0129, 0.0149)):
            p.ring((x, 0, zp), "Z", z0, z1, 0.0378, 0.03945, "M_RingSteel", 64)
        p.cyl((x, 0, zp), "X", -0.031, 0.031, 0.0094, "M_SteelPolished", 24)       # wrist pin
        for s in (-1, 1):
            p.box((x + s * 0.026, 0, zp), (0.012, 0.024, 0.026), "M_PistonAlu")   # pin bosses
        objs[f"piston{i+1}"] = p.build((x, 0, zp), eng)

    # ---------------- CONNECTING RODS (I-beam) ------------------------------
    for i, x in enumerate(CYL_X):
        zp = PIN_REST_Z[i]
        p = Part(f"SM_ConRod_{i+1}", ["M_SteelForged"])
        outline = hull2d(circle_pts((0, 0), 0.0135, 48) + circle_pts((0, -L_ROD), 0.031, 64))
        p.prism([outline, circle_loop((0, 0), 0.0096, 32, True), circle_loop((0, -L_ROD), 0.0226, 48, True)],
                "X", -0.0105, 0.0105, "M_SteelForged", origin=(x, 0, zp))
        # bronze bush + bearing shells
        p.ring((x, 0, zp), "X", -0.0095, 0.0095, 0.0094, 0.0097, "M_Bearing", 32)
        p.ring((x, 0, zp - L_ROD), "X", -0.0102, 0.0102, 0.0221, 0.0227, "M_Bearing", 48)
        # rod bolts and nuts
        for s in (-1, 1):
            p.cyl((x, s * 0.0262, zp - L_ROD), "Z", -0.03, 0.02, 0.0034, "M_SteelPolished", 12)
            p.cyl((x, s * 0.0262, zp - L_ROD), "Z", -0.036, -0.029, 0.0058, "M_SteelPolished", 6)
        rod = p.build((x, 0, zp), eng)
        cr = collection(f"Cutters_Rod_{i+1}", cut)
        pocket = [(-0.0058, -0.026), (0.0058, -0.026), (0.0095, -0.104), (-0.0095, -0.104)]
        for side, (h0, h1) in (("L", (-0.012, -0.0062)), ("R", (0.0062, 0.012))):
            # I-beam pockets on both faces
            cutter_obj(f"CUT_RodPocket_{i+1}_{side}", lambda q, m, h0=h0, h1=h1, x=x, zp=zp: q.prism(
                [pocket], "X", h0, h1, m, origin=(x, 0, zp)), "M_SteelForged", cr)
        # cap split line
        cutter_obj(f"CUT_RodCapLine_{i+1}", lambda q, m, x=x, zp=zp: q.box(
            (x, 0, zp - L_ROD), (0.03, 0.08, 0.0006), m), "M_SteelForged", cr)
        add_bevel(rod, 0.0012, 2, 40)
        add_boolean(rod, cr, "IBeam")
        objs[f"rod{i+1}"] = rod

    # ---------------- CRANKSHAFT --------------------------------------------
    p = Part("SM_Crankshaft", ["M_SteelForged", "M_SteelPolished"])
    spans = [(-0.205, CYL_X[0] - 0.025)] + [(CYL_X[k] + 0.025, CYL_X[k + 1] - 0.025) for k in range(3)] + \
            [(CYL_X[3] + 0.025, 0.205)]
    for a, b in spans:
        p.cyl((0, 0, 0), "X", a, b, 0.025, "M_SteelPolished", 48)                   # main journals
    p.cyl((0, 0, 0), "X", -0.268, -0.205, 0.0172, "M_SteelPolished", 32)            # front snout
    p.cyl((0, 0, 0), "X", 0.205, 0.2125, 0.040, "M_SteelForged", 48)                # rear flange
    for i, x in enumerate(CYL_X):
        ph = radians(CYL_PHASE[i])
        pin = (-R_CRANK * sin(ph), R_CRANK * cos(ph))          # (y, z): phase measured from +Z toward -Y
        p.cyl((x, pin[0], pin[1]), "X", -0.0125, 0.0125, 0.022, "M_SteelPolished", 48)
        opp = math.atan2(-pin[1], -pin[0])                      # direction away from the pin (in y,z)
        cwt = [(0.064 * cos(opp + d), 0.064 * sin(opp + d)) for d in [radians(t) for t in range(-66, 67, 6)]]
        web = hull2d(circle_pts((0, 0), 0.034, 40) + circle_pts(pin, 0.029, 40) + cwt)
        for a, b in ((x - 0.025, x - 0.0125), (x + 0.0125, x + 0.025)):
            p.prism([web], "X", a, b, "M_SteelForged")
    crank = p.build((0, 0, 0), eng)
    add_bevel(crank, 0.0015, 2, 40)
    objs["crank"] = crank

    # ---------------- FLYWHEEL ----------------------------------------------
    FW_X = 0.222
    p = Part("SM_Flywheel", ["M_SteelForged", "M_SteelPolished"])
    holes = [circle_loop((0.085 * cos(k * pi / 3 + pi / 6), 0.085 * sin(k * pi / 3 + pi / 6)), 0.016, 32, True) for k in range(6)]
    p.prism([circle_loop((0, 0), 0.116, 96), circle_loop((0, 0), 0.039, 64, True)] + holes, "X", 0.2125, 0.2275, "M_SteelForged")
    p.cyl((0, 0, 0), "X", 0.2125, 0.236, 0.040, "M_SteelForged", 64)                 # hub
    p.ring((0, 0, 0), "X", 0.2125, 0.241, 0.115, 0.129, "M_SteelForged", 128)
    p.prism([gear_loop(0.1288, 0.1378, 110, 6), circle_loop((0, 0), 0.1205, 128, True)], "X", 0.227, 0.241, "M_SteelPolished")
    p.ring((0, 0, 0), "X", 0.2275, 0.2285, 0.062, 0.112, "M_SteelPolished", 128)     # friction face
    for k in range(6):
        a = k * pi / 3
        p.cyl((0, 0.026 * cos(a), 0.026 * sin(a)), "X", 0.236, 0.242, 0.0055, "M_SteelPolished", 6)
    fly = p.build((FW_X, 0, 0), eng)
    add_bevel(fly, 0.0012, 2, 40)
    objs["flywheel"] = fly

    # ---------------- CRANK PULLEY (timing sprocket + balancer) ------------
    p = Part("SM_Crank_Pulley", ["M_SteelPolished", "M_SteelForged", "M_Rubber"])
    p.prism([gear_loop(0.0228, 0.0255, 20, 8), circle_loop((0, 0), 0.0172, 32, True)], "X", -0.2255, -0.2045, "M_SteelPolished")
    p.ring((0, 0, 0), "X", -0.2275, -0.2255, 0.0172, 0.030, "M_SteelPolished", 48)
    p.ring((0, 0, 0), "X", -0.2045, -0.2025, 0.0172, 0.030, "M_SteelPolished", 48)
    rib = [(0.064 if k % 2 == 0 else 0.0605, -0.258 + k * 0.0026) for k in range(11)]
    p.lathe([(0.0545, -0.258)] + rib + [(0.0545, -0.258 + 10 * 0.0026), (0.0545, -0.2581)],
            (0, 0, 0), "X", "M_SteelForged", 96)                                        # poly-V rim
    p.ring((0, 0, 0), "X", -0.258, -0.230, 0.0172, 0.022, "M_SteelForged", 48)
    p.ring((0, 0, 0), "X", -0.252, -0.236, 0.022, 0.052, "M_SteelForged", 64)
    p.ring((0, 0, 0), "X", -0.256, -0.232, 0.050, 0.0545, "M_Rubber", 64)
    p.cyl((0, 0, 0), "X", -0.264, -0.258, 0.011, "M_SteelPolished", 6)                # centre bolt
    cpul = p.build((FRONT_X, 0, 0), eng)
    add_bevel(cpul, 0.001, 2, 40)
    objs["crank_pulley"] = cpul

    # ---------------- CAMSHAFTS + CAM PULLEYS -------------------------------
    fire_deg = {0: 0.0, 2: 180.0, 3: 360.0, 1: 540.0}          # firing order 1-3-4-2 (index: angle)
    for side, s in (("In", -1), ("Ex", 1)):
        cy = s * CAM_Y
        p = Part(f"SM_Camshaft_{side}", ["M_SteelForged", "M_SteelPolished"])
        p.cyl((0, cy, CAM_Z), "X", -0.205, 0.188, 0.0105, "M_SteelForged", 32)
        for mx in MAIN_X:
            p.cyl((mx, cy, CAM_Z), "X", -0.006, 0.006, 0.0128, "M_SteelPolished", 40)
        for i, x in enumerate(CYL_X):
            peak = fire_deg[i] + (460.0 if side == "In" else 260.0)       # crank angle of max lift
            phi0 = radians(180.0 - peak / 2.0)                              # nose points down at that angle
            lobe = []
            for k in range(72):
                a = 2 * pi * k / 72
                d = math.atan2(sin(a - phi0), cos(a - phi0))
                lift = 0.0078 * (0.5 * (1 + cos(pi * d / radians(75)))) if abs(d) < radians(75) else 0.0
                r = 0.0155 + lift
                # direction(phi) = (-sin, cos) in (y, z): phi measured from +Z toward -Y
                lobe.append((-r * sin(a), r * cos(a)))
            for dx in (-0.016, 0.016):
                p.prism([lobe], "X", x + dx - 0.0055, x + dx + 0.0055, "M_SteelPolished", origin=(0, cy, CAM_Z))
        cam = p.build((0, cy, CAM_Z), eng)
        add_bevel(cam, 0.0008, 2, 40)
        objs[f"cam_{side.lower()}"] = cam

        p = Part(f"SM_CamPulley_{side}", ["M_Gold", "M_SteelPolished"])
        holes = [circle_loop((0.029 * cos(k * 2 * pi / 5), 0.029 * sin(k * 2 * pi / 5)), 0.0085, 24, True) for k in range(5)]
        p.prism([gear_loop(0.0458, 0.0486, 40, 6), circle_loop((0, 0), 0.0405, 96, True)], "X", -0.2255, -0.2045, "M_Gold",
                origin=(0, cy, CAM_Z))
        p.prism([circle_loop((0, 0), 0.0408, 96), circle_loop((0, 0), 0.0125, 32, True)] + holes, "X", -0.2185, -0.2115, "M_Gold",
                origin=(0, cy, CAM_Z))
        p.ring((0, cy, CAM_Z), "X", -0.2255, -0.2045, 0.0105, 0.017, "M_Gold", 40)
        p.ring((0, cy, CAM_Z), "X", -0.2275, -0.2255, 0.017, 0.051, "M_SteelPolished", 96)
        p.cyl((0, cy, CAM_Z), "X", -0.233, -0.2275, 0.0085, "M_SteelPolished", 6)
        cp = p.build((FRONT_X, cy, CAM_Z), eng)
        add_bevel(cp, 0.0008, 2, 40)
        objs[f"campulley_{side.lower()}"] = cp

    # ---------------- TIMING BELT + IDLER -----------------------------------
    circles = [((0.0, 0.0), 0.0255), ((-CAM_Y, CAM_Z), 0.0486), ((CAM_Y, CAM_Z), 0.0486), ((TENS_Y, TENS_Z), 0.0175)]

    def belt_loop(extra):
        pts = []
        for (c, r) in circles:
            pts += circle_pts(c, r + extra, 160)
        return hull2d(pts)
    p = Part("SM_Timing_Belt", ["M_Rubber"])
    inner = belt_loop(0.0002)
    outer = belt_loop(0.0042)
    p.prism([outer, list(reversed(inner))], "X", -0.2255 + 0.0006, -0.2045 - 0.0006, "M_Rubber")
    belt = p.build((FRONT_X, 0, 0.12), eng)
    objs["belt"] = belt

    p = Part("SM_Tensioner", ["M_SteelPolished", "M_BlackPlastic"])
    p.lathe([(0.0, -0.2275), (0.0205, -0.2275), (0.0205, -0.2258), (0.0175, -0.2252), (0.0175, -0.2048),
             (0.0205, -0.2042), (0.0205, -0.2025), (0.0, -0.2025)], (0, TENS_Y, TENS_Z), "X", "M_SteelPolished", 64)
    p.ring((0, TENS_Y, TENS_Z), "X", -0.229, -0.201, 0.0035, 0.0062, "M_BlackPlastic", 24)
    p.cyl((0, TENS_Y, TENS_Z), "X", -0.233, -0.229, 0.0062, "M_SteelPolished", 6)
    tens = p.build((FRONT_X, TENS_Y, TENS_Z), eng)
    objs["tensioner"] = tens

    # ---------------- INTAKE MANIFOLD (cutaway side, routed high) -----------
    p = Part("SM_Intake_Manifold", ["M_AluCast", "M_AluPolished"])
    p.box((0, -0.1035, 0.27), (0.34, 0.007, 0.036), "M_AluCast")
    for x in CYL_X:
        me = pipe_mesh([Vector((x, -0.098, 0.27)), Vector((x, -0.135, 0.272)), Vector((x, -0.162, 0.295)),
                        Vector((x * 0.96, -0.166, 0.335))], 0.0165)
        p.add_mesh(me, "M_AluCast")
        bpy.data.meshes.remove(me)
    p.lathe([(0.0, -0.172), (0.025, -0.172), (0.034, -0.160), (0.034, 0.160), (0.025, 0.172), (0.0, 0.172)],
            (0, -0.166, 0.345), "X", "M_AluCast", 64)
    p.lathe([(0.0, -0.172), (0.027, -0.172), (0.027, -0.19), (0.031, -0.19), (0.031, -0.196), (0.027, -0.196),
             (0.027, -0.208), (0.034, -0.222), (0.030, -0.222), (0.022, -0.208), (0.0, -0.208)],
            (0, -0.166, 0.345), "X", "M_AluPolished", 64)
    intake = p.build((0, -0.15, 0.31), eng)
    add_bevel(intake, 0.0015, 2, 40)
    objs["intake"] = intake

    # ---------------- EXHAUST MANIFOLD (back side) --------------------------
    p = Part("SM_Exhaust_Manifold", ["M_HeatSteel"])
    p.box((0, 0.1035, 0.262), (0.34, 0.007, 0.04), "M_HeatSteel")
    for x in CYL_X:
        me = pipe_mesh([Vector((x, 0.098, 0.262)), Vector((x, 0.14, 0.255)), Vector((x * 0.7 + 0.012, 0.162, 0.17)),
                        Vector((0.035 + x * 0.12, 0.158, 0.075))], 0.0155)
        p.add_mesh(me, "M_HeatSteel")
        bpy.data.meshes.remove(me)
    p.lathe([(0.0, 0.0), (0.042, 0.0), (0.024, -0.075), (0.0, -0.075)], (0.035, 0.158, 0.085), "Z", "M_HeatSteel", 48)
    me = pipe_mesh([Vector((0.035, 0.158, 0.02)), Vector((0.06, 0.158, -0.06)), Vector((0.16, 0.16, -0.12)),
                    Vector((0.29, 0.16, -0.14))], 0.022)
    p.add_mesh(me, "M_HeatSteel")
    bpy.data.meshes.remove(me)
    exhaust = p.build((0, 0.15, 0.1), eng)
    objs["exhaust"] = exhaust

    # ---------------- OIL PAN + OIL -----------------------------------------
    p = Part("SM_Oil_Pan", ["M_AluCast", "M_Oil"])
    prof = [(-0.095, -0.065), (0.095, -0.065), (0.095, -0.075), (0.086, -0.078), (0.074, -0.17), (-0.074, -0.17),
            (-0.086, -0.078), (-0.095, -0.075)]
    p.prism([prof], "X", -0.18, 0.18, "M_AluCast")
    for x in (-0.1, 0.0, 0.1):
        p.box((x, 0, -0.1735), (0.006, 0.12, 0.007), "M_AluCast")
    p.cyl((0.14, 0.05, 0), "Z", -0.179, -0.169, 0.008, "M_SteelPolished", 6)
    p.prism([[(0.0, -0.167), (0.0698, -0.167), (0.0775, -0.135), (0.0, -0.135)]], "X", -0.1495, 0.1495, "M_Oil")
    pan = p.build((0, 0, -0.12), eng)
    cpn = collection("Cutters_Pan", cut)
    cutter_obj("CUT_Pan_Inner", lambda q, m: q.prism([[(-0.091, -0.06), (0.091, -0.06), (0.091, -0.074), (0.082, -0.077),
                                                       (0.0705, -0.1665), (-0.0705, -0.1665), (-0.082, -0.077), (-0.091, -0.074)]],
                                                     "X", -0.176, 0.176, m), "M_AluCast", cpn)
    cutter_obj("CUT_Pan_Cutaway", lambda q, m: q.box((0, -0.1, -0.1125), (0.30, 0.2, 0.105), m), "M_SectionRed", cpn)
    add_bevel(pan, 0.003, 3, 35)
    m = add_boolean(pan, cpn.objects["CUT_Pan_Inner"], "Hollow")
    m2 = add_boolean(pan, cpn.objects["CUT_Pan_Cutaway"], "Cutaway")
    objs["pan"] = pan
    return objs


def build_studio(stu):
    objs = {}
    p = Part("SM_Studio_Floor", ["M_FloorDark"])
    p.lathe([(0.0, FLOOR_Z)] + [(r, FLOOR_Z) for r in (0.5, 1.0, 1.6, 2.4, 3.4, 4.6, 6.0)], (0, 0, 0), "Z", "M_FloorDark", 128)
    floor = p.build((0, 0, FLOOR_Z), stu, face_up=True)
    objs["floor"] = floor

    p = Part("SM_Display_Ring", ["M_RingGlow"])
    p.torus((0, 0, FLOOR_Z + 0.004), "Z", 0.50, 0.0055, "M_RingGlow", 160, 10)
    objs["ring"] = p.build((0, 0, FLOOR_Z), stu)

    # Title: stands on the floor behind the engine, facing the hero camera
    p = Part("SM_Title", ["M_TitleWhite"])
    tm = text_mesh("IGNITION", 0.30, 0.03, 0.002)
    p.add_mesh(tm, "M_TitleWhite", Matrix.Translation((0, 0.12, 0)))       # text "up" is +Y before standing it up
    bpy.data.meshes.remove(tm)
    tm = text_mesh("ANATOMY OF AN INLINE-FOUR", 0.058, 0.008)
    p.add_mesh(tm, "M_TitleWhite", Matrix.Translation((0, -0.075, 0)))
    bpy.data.meshes.remove(tm)
    title = p.build((0, 0, 0), stu)
    # stand the text up (rotate +90 deg about X so it faces -Y), then yaw toward the hero camera
    title.data.transform(Matrix.Rotation(radians(90), 4, "X"))
    yaw = math.degrees(math.atan2(HERO_CAM_BL[1] - TITLE_POS[1], HERO_CAM_BL[0] - TITLE_POS[0])) + 90.0
    title.data.transform(Matrix.Rotation(radians(yaw), 4, "Z"))
    title.location = TITLE_POS
    objs["title"] = title
    return objs


# Title placement (Blender coords): behind and to the right of the engine as
# seen from the final hero camera (Unreal (-230, 230, 95) = Blender (-2.3, -2.3, 0.95)).
HERO_CAM_BL = (-2.3, -2.3, 0.95)
TITLE_POS = (1.9, 0.2, FLOOR_Z + 0.115)


# ============================================================================
# Lighting + camera for Blender evidence renders
# ============================================================================
def setup_render_scene(sc, cam_loc=(-1.25, -1.45, 0.75), target=(0.0, 0.0, 0.06), lens=40):
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = RENDER_SAMPLES
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    for look in ("AgX - Punchy", "Punchy"):
        try:
            sc.view_settings.look = look
            break
        except Exception:
            pass
    w = bpy.data.worlds.new("StudioWorld")
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.012, 0.013, 0.016, 1)
        bg.inputs[1].default_value = 1.0
    cam_data = bpy.data.cameras.new("EvidenceCam")
    cam_data.lens = lens
    cam_data.sensor_width = 23.76
    cam = bpy.data.objects.new("EvidenceCam", cam_data)
    sc.collection.objects.link(cam)
    cam.location = cam_loc
    d = Vector(target) - Vector(cam_loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam

    def area(name, loc, energy, size, color=(1, 1, 1), tgt=(0, 0, 0.1)):
        L = bpy.data.lights.new(name, "AREA")
        L.energy = energy
        L.shape = "RECTANGLE"
        L.size = size[0]
        L.size_y = size[1]
        L.color = color
        o = bpy.data.objects.new(name, L)
        sc.collection.objects.link(o)
        o.location = loc
        o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return o
    area("Key", (-0.9, -1.2, 1.5), 260, (1.0, 0.6), (1.0, 0.95, 0.9))
    area("Fill", (1.3, -1.0, 0.5), 60, (1.2, 0.8), (0.8, 0.88, 1.0))
    area("Rim", (0.6, 1.4, 1.2), 300, (0.6, 0.3), (1.0, 0.9, 0.8))
    area("Top", (0.0, 0.0, 1.6), 90, (0.8, 0.5))
    return cam


def render(sc, path):
    if not DO_RENDERS:
        return
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def save_blend(path):
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)


# ============================================================================
# Manifest for the Unreal scripts
# ============================================================================
def to_unreal(v):
    return [round(100 * v[0], 4), round(-100 * v[1], 4), round(100 * v[2], 4)]


def world_bounds(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def write_manifest(objs, path, studio):
    roles = {
        "SM_Crankshaft": ("crank", (0, 0, 0)), "SM_Flywheel": ("crank", (0, 0, 0)),
        "SM_Crank_Pulley": ("crank", (0, 0, 0)),
        "SM_Camshaft_In": ("cam", (0, -CAM_Y, CAM_Z)), "SM_CamPulley_In": ("cam", (0, -CAM_Y, CAM_Z)),
        "SM_Camshaft_Ex": ("cam", (0, CAM_Y, CAM_Z)), "SM_CamPulley_Ex": ("cam", (0, CAM_Y, CAM_Z)),
        "SM_Tensioner": ("idler", (0, TENS_Y, TENS_Z)),
    }
    parts = {}
    for o in objs:
        lo, hi = world_bounds(o)
        c = (lo + hi) * 0.5
        size = hi - lo
        role, axis_pt = roles.get(o.name, ("static", (0, 0, 0)))
        if o.name.startswith("SM_Piston_"):
            i = int(o.name[-1]) - 1
            role, axis_pt = "piston", (CYL_X[i], 0, PIN_REST_Z[i])
        if o.name.startswith("SM_ConRod_"):
            i = int(o.name[-1]) - 1
            role, axis_pt = "rod", (CYL_X[i], 0, PIN_REST_Z[i])
        parts[o.name] = {
            "role": role,
            "origin_ue": to_unreal(o.location),
            "rot_axis_point_ue": to_unreal(axis_pt),
            "bounds_center_ue": to_unreal(c),
            "bounds_size_ue": [round(100 * size.x, 4), round(100 * size.y, 4), round(100 * size.z, 4)],
            "materials": [m.name for m in o.data.materials],
            "tris": sum(len(p.vertices) - 2 for p in o.data.polygons),
            "set": "studio" if o in studio else "engine",
        }
    data = {
        "units": "Unreal centimetres; Blender (x,y,z) m -> Unreal (100x,-100y,100z)",
        "crank_throw_cm": R_CRANK * 100, "rod_length_cm": L_ROD * 100,
        "cylinders_x_cm": [x * 100 for x in CYL_X], "cyl_phase_deg": CYL_PHASE,
        "pin_rest_z_cm": [z * 100 for z in PIN_REST_Z],
        "combustion_light_ue": [to_unreal((x, 0, DECK_Z + 0.006)) for x in CYL_X],
        "floor_z_ue": FLOOR_Z * 100,
        "title_ue": to_unreal(TITLE_POS),
        "parts": parts,
    }
    with open(path, "w") as f:
        json.dump(data, f, indent=1)


# ============================================================================
# MAIN
# ============================================================================
def main():
    for d in (BLEND_DIR, EXPORT_DIR, RENDER_DIR):
        os.makedirs(d, exist_ok=True)

    # ---- V01 block-out ------------------------------------------------------
    sc = reset_scene()
    eng = collection("Engine")
    build_blockout(eng)
    setup_render_scene(sc)
    save_blend(os.path.join(BLEND_DIR, "Engine_V01_Blockout.blend"))
    render(sc, os.path.join(RENDER_DIR, "V01_Blockout.png"))
    print("V01 done")

    # ---- V02 detailed parts, modifiers live ---------------------------------
    sc = reset_scene()
    eng = collection("Engine")
    cut = collection("Cutters", hidden=True)
    objs = build_engine(eng, cut)
    setup_render_scene(sc)
    save_blend(os.path.join(BLEND_DIR, "Engine_V02_Detail.blend"))
    render(sc, os.path.join(RENDER_DIR, "V02_Detail_ClayMaterials.png"))
    print("V02 done")

    # ---- V03 apply modifiers, UVs, PBR materials ----------------------------
    for o in list(eng.objects):
        apply_all_modifiers(o)
    join_into(objs["cover"], objs["cover_details"])
    for o in list(eng.objects):
        smooth_by_angle(o, 32)
        box_uv(o, 0.25)
    for c in list(cut.children) + [cut]:
        for o in list(c.objects):
            bpy.data.objects.remove(o)
    for c in list(cut.children):
        bpy.data.collections.remove(c)
    bpy.data.collections.remove(cut)
    for m in bpy.data.materials:
        upgrade_material(m)
    save_blend(os.path.join(BLEND_DIR, "Engine_V03_Materials.blend"))
    render(sc, os.path.join(RENDER_DIR, "V03_Materials.png"))
    print("V03 done")

    # ---- V04 studio set + export --------------------------------------------
    stu = collection("Studio")
    sobjs = build_studio(stu)
    for o in stu.objects:
        box_uv(o, 1.0 if o.name == "SM_Studio_Floor" else 0.25)
    for m in bpy.data.materials:
        if m.name in ("M_FloorDark", "M_RingGlow", "M_TitleWhite"):
            upgrade_material(m)
    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        print("pack_all failed:", e)
    save_blend(os.path.join(BLEND_DIR, "Engine_V04_Final.blend"))
    render(sc, os.path.join(RENDER_DIR, "V04_Final_Studio.png"))

    # Export copies with hard edges split (robust normals in any importer)
    eng_objs = list(eng.objects)
    stu_objs = list(stu.objects)
    for o in eng_objs + stu_objs:
        split_sharp_edges(o)

    def export(objs, path):
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.export_scene.fbx(
            filepath=path, use_selection=True, object_types={"MESH"},
            use_mesh_modifiers=True, mesh_smooth_type="FACE", use_tspace=False,
            apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", global_scale=1.0,
            axis_forward="-Z", axis_up="Y", bake_space_transform=False,
            add_leaf_bones=False, bake_anim=False, path_mode="RELATIVE", embed_textures=False,
            use_custom_props=False)
    export(eng_objs, os.path.join(EXPORT_DIR, "Engine_Assembly.fbx"))
    export(stu_objs, os.path.join(EXPORT_DIR, "Studio_Set.fbx"))
    write_manifest(eng_objs + stu_objs, os.path.join(EXPORT_DIR, "rig_manifest.json"), stu_objs)
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in eng_objs + stu_objs)
    print(f"V04 done - exported {len(eng_objs)} engine parts + {len(stu_objs)} studio parts, {tris} triangles")


if __name__ == "__main__":
    main()
