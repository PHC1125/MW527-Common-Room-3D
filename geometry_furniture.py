import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from geometry_room import get_or_create_collection, make_box_uv, _append_box_to_bm, X_MIN, X_MAX, Y_MIN, Y_MAX


def _finalize_bm_object(col, name, bm, mat_list, location=(0.0, 0.0, 0.0), rot_z=0.0, smooth=False):
    make_box_uv(bm, uv_scale=1.0)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    obj.location = Vector(location)
    obj.rotation_euler = (0.0, 0.0, rot_z)
    for m in mat_list:
        obj.data.materials.append(m)
    if obj.data.uv_layers:
        obj.data.uv_layers[0].name = "UVMap"
    col.objects.link(obj)
    return obj


def _append_beveled_box(bm, center, size, mat_idx=0, bevel=0.02, segments=2):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = set(res["verts"])
    bmesh.ops.scale(bm, vec=Vector(size), verts=list(verts))
    bmesh.ops.translate(bm, vec=Vector(center), verts=list(verts))
    edges = [e for e in bm.edges if e.verts[0] in verts and e.verts[1] in verts]
    faces = [f for f in bm.faces if all(v in verts for v in f.verts)]
    for f in faces:
        f.material_index = mat_idx
    if bevel > 0.0:
        bv = bmesh.ops.bevel(
            bm, geom=edges, offset=bevel, segments=segments,
            profile=0.5, affect='EDGES', clamp_overlap=True,
        )
        for f in bv.get("faces", []):
            f.material_index = mat_idx
    return list(verts)


def _append_cylinder(bm, center, radius, depth, segments=16, rot_euler=(0.0, 0.0, 0.0), mat_idx=0):
    res = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segments,
        radius1=radius, radius2=radius, depth=depth,
    )
    verts = res["verts"]
    if any(abs(a) > 1e-5 for a in rot_euler):
        rot_m = Euler(rot_euler, 'XYZ').to_matrix()
        bmesh.ops.rotate(bm, matrix=rot_m, verts=verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=verts)
    for f in bm.faces:
        if all(v in verts for v in f.verts):
            f.material_index = mat_idx
    return verts


def _add_textured_quad(col, name, p0, p1, p2, p3, mat):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    verts = [bm.verts.new(Vector(p)) for p in (p0, p1, p2, p3)]
    face = bm.faces.new(verts)
    uv_layer = bm.loops.layers.uv.verify()
    for loop, uv in zip(face.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        loop[uv_layer].uv = uv
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.data.materials.append(mat)
    if obj.data.uv_layers:
        obj.data.uv_layers[0].name = "UVMap"
    col.objects.link(obj)
    return obj


# ============================================================================
# BACK WALL (Y = 6.00, facing -Y): Pantry -> Water Dispenser -> Fridge -> Pink Sofa -> Glass Side Table
# ============================================================================

def build_pantry_lower(col, mats):
    """4-bay light-oak base cabinet along BACK wall X=-3.60..-1.28, Y=5.40..6.00, facing -Y."""
    bm = bmesh.new()
    length = 2.32
    depth = 0.60
    cab_h = 0.84
    toe_h = 0.09
    top_t = 0.04

    # Local origin at (X=-2.44, Y=6.00, Z=0.0): X spans -1.16..+1.16, Y spans -0.60..0.0 (facing -Y)
    _append_box_to_bm(bm, (0.0, -depth / 2 + 0.03, toe_h / 2), (length, depth - 0.06, toe_h), 3)
    _append_box_to_bm(bm, (0.0, -depth / 2, toe_h + (cab_h - toe_h) / 2), (length, depth, cab_h - toe_h), 0)

    bay_w = length / 4.0
    for i in range(4):
        bx = -length / 2 + (i + 0.5) * bay_w
        # Drawer front + knob
        _append_beveled_box(bm, (bx, -depth - 0.011, 0.74), (bay_w - 0.012, 0.020, 0.165), 0, bevel=0.004)
        _append_cylinder(bm, (bx, -depth - 0.026, 0.74), 0.011, 0.014, segments=12, rot_euler=(math.pi / 2, 0, 0), mat_idx=2)
        # Door front + knob
        _append_beveled_box(bm, (bx, -depth - 0.011, 0.37), (bay_w - 0.012, 0.020, 0.545), 0, bevel=0.004)
        knob_x = bx + (bay_w * 0.36 if i % 2 == 0 else -bay_w * 0.36)
        _append_cylinder(bm, (knob_x, -depth - 0.026, 0.57), 0.011, 0.014, segments=12, rot_euler=(math.pi / 2, 0, 0), mat_idx=2)

    # Countertop & backsplash against Y = 6.00
    _append_beveled_box(bm, (0.0, -depth / 2 - 0.015, cab_h + top_t / 2), (length + 0.02, depth + 0.03, top_t), 1, bevel=0.004)
    _append_box_to_bm(bm, (0.0, -0.012, cab_h + top_t + 0.055), (length + 0.02, 0.024, 0.11), 1)

    # Recessed stainless sink + drainboard + chrome faucet (around local X = +0.34)
    sx = 0.34
    _append_beveled_box(bm, (sx, -0.31, cab_h + top_t + 0.005), (0.78, 0.44, 0.010), 2, bevel=0.003)
    _append_box_to_bm(bm, (sx - 0.16, -0.31, cab_h + top_t + 0.009), (0.38, 0.34, 0.006), 4)
    _append_cylinder(bm, (sx - 0.16, -0.11, cab_h + top_t + 0.022), 0.022, 0.032, segments=14, mat_idx=2)
    _append_cylinder(bm, (sx - 0.16, -0.11, cab_h + top_t + 0.145), 0.011, 0.22, segments=12, mat_idx=2)
    _append_cylinder(bm, (sx - 0.16, -0.18, cab_h + top_t + 0.245), 0.011, 0.15, segments=12, rot_euler=(math.pi / 2, 0, 0), mat_idx=2)
    _append_cylinder(bm, (sx - 0.16, -0.25, cab_h + top_t + 0.215), 0.010, 0.06, segments=12, mat_idx=2)
    # Soap bottle
    _append_cylinder(bm, (sx + 0.14, -0.17, cab_h + top_t + 0.08), 0.034, 0.16, segments=12, mat_idx=2)

    return _finalize_bm_object(
        col, "Pantry_Lower_Cabinets", bm,
        [mats["oak_cabinet"], mats["countertop"], mats["stainless"], mats["baseboard"], mats["hvac_dark"]],
        location=(-2.44, Y_MAX, 0.0),
    )


def build_pantry_upper(col, mats):
    """Upper light-oak cabinet along BACK wall: open 2-shelf cubby on far-left + 3 doors + towels."""
    bm = bmesh.new()
    length = 2.32
    depth = 0.36
    z_bot = 1.50
    cab_h = 0.72
    bay_w = length / 4.0

    x0 = -length / 2
    t = 0.022
    # Open left bay (bay 0: X=-3.60..-3.02)
    _append_box_to_bm(bm, (x0 + t / 2, -depth / 2, z_bot + cab_h / 2), (t, depth, cab_h), 0)
    _append_box_to_bm(bm, (x0 + bay_w - t / 2, -depth / 2, z_bot + cab_h / 2), (t, depth, cab_h), 0)
    _append_box_to_bm(bm, (x0 + bay_w / 2, -depth / 2, z_bot + t / 2), (bay_w, depth, t), 0)
    _append_box_to_bm(bm, (x0 + bay_w / 2, -depth / 2, z_bot + cab_h - t / 2), (bay_w, depth, t), 0)
    _append_box_to_bm(bm, (x0 + bay_w / 2, -depth / 2, z_bot + cab_h * 0.48), (bay_w - t, depth - 0.02, t), 0)
    _append_box_to_bm(bm, (x0 + bay_w / 2, -0.012, z_bot + cab_h / 2), (bay_w, 0.024, cab_h), 0)

    # Closed 3 bays (bays 1..3: X=-3.02..-1.28)
    closed_w = bay_w * 3.0
    closed_cx = -length / 2 + bay_w + closed_w / 2
    _append_box_to_bm(bm, (closed_cx, -depth / 2, z_bot + cab_h / 2), (closed_w, depth, cab_h), 0)
    for i in range(1, 4):
        bx = -length / 2 + (i + 0.5) * bay_w
        _append_beveled_box(bm, (bx, -depth - 0.010, z_bot + cab_h / 2), (bay_w - 0.010, 0.020, cab_h - 0.010), 0, bevel=0.004)
        _append_cylinder(bm, (bx - bay_w * 0.34, -depth - 0.024, z_bot + 0.09), 0.010, 0.014, segments=10, rot_euler=(math.pi / 2, 0, 0), mat_idx=1)

    # Hanging brown towel (left of sink) & green towel (right of sink)
    _append_cylinder(bm, (-0.02, -0.04, 1.48), 0.012, 0.05, segments=10, rot_euler=(math.pi / 2, 0, 0), mat_idx=1)
    _append_beveled_box(bm, (-0.02, -0.055, 1.30), (0.13, 0.032, 0.34), 2, bevel=0.012, segments=2)
    _append_cylinder(bm, (0.90, -0.04, 1.48), 0.012, 0.05, segments=10, rot_euler=(math.pi / 2, 0, 0), mat_idx=1)
    _append_beveled_box(bm, (0.90, -0.055, 1.31), (0.13, 0.032, 0.32), 3, bevel=0.012, segments=2)

    obj = _finalize_bm_object(
        col, "Pantry_Upper_Cabinets", bm,
        [mats["oak_cabinet"], mats["chrome"], mats["towel_brown"], mats["towel_green"]],
        location=(-2.44, Y_MAX, 0.0),
    )

    # Notices on upper doors & backsplash (facing -Y)
    for idx, (nx, nz, nw, nh, mkey) in enumerate([
        (-2.72, 1.84, 0.30, 0.22, "notice_pantry_1"),
        (-2.14, 1.84, 0.30, 0.22, "notice_pantry_2"),
        (-2.84, 1.24, 0.24, 0.18, "notice_pantry_2"),
        (-2.18, 1.24, 0.24, 0.18, "notice_pantry_1"),
        (-1.82, 1.24, 0.24, 0.18, "notice_pantry_2"),
    ]):
        ny = Y_MAX - (0.383 if nz > 1.5 else 0.013)
        _add_textured_quad(
            col, f"Notice_Pantry_{idx+1}",
            (nx - nw / 2, ny, nz - nh / 2),
            (nx + nw / 2, ny, nz - nh / 2),
            (nx + nw / 2, ny, nz + nh / 2),
            (nx - nw / 2, ny, nz + nh / 2),
            mats[mkey],
        )
    return obj


def build_microwave(col, mats):
    """Countertop white/black microwave on far-left end of back-wall pantry counter."""
    bm = bmesh.new()
    _append_beveled_box(bm, (0.0, 0.0, 0.135), (0.46, 0.34, 0.27), 0, bevel=0.008)
    _append_box_to_bm(bm, (-0.055, -0.172, 0.135), (0.30, 0.012, 0.195), 1)
    _append_box_to_bm(bm, (0.155, -0.171, 0.135), (0.095, 0.010, 0.205), 1)
    _append_cylinder(bm, (0.065, -0.184, 0.135), 0.009, 0.17, segments=10, mat_idx=2)
    return _finalize_bm_object(
        col, "Pantry_Microwave", bm,
        [mats["microwave_white"], mats["microwave_glass"], mats["chrome"]],
        location=(-3.26, Y_MAX - 0.28, 0.88),
    )


def build_water_dispenser(col, mats):
    """Stainless-steel freestanding hot/cold water dispenser immediately right of pantry (facing -Y)."""
    bm = bmesh.new()
    w, d, h = 0.42, 0.44, 1.28
    _append_beveled_box(bm, (0.0, 0.0, h / 2), (w, d, h), 0, bevel=0.008)
    _append_box_to_bm(bm, (0.0, -d / 2 - 0.004, 1.15), (w - 0.03, 0.018, 0.14), 1)
    _append_box_to_bm(bm, (0.0, -d / 2 - 0.015, 1.15), (0.08, 0.008, 0.035), 2)
    _append_box_to_bm(bm, (0.0, -d / 2 - 0.002, 0.90), (w - 0.05, 0.014, 0.30), 1)
    _append_beveled_box(bm, (0.0, -d / 2 - 0.055, 0.72), (w - 0.02, 0.12, 0.05), 0, bevel=0.006)
    for tx, midx in [(-0.095, 4), (0.0, 0), (0.095, 3)]:
        _append_box_to_bm(bm, (tx, -d / 2 - 0.036, 0.98), (0.026, 0.045, 0.055), midx)
        _append_cylinder(bm, (tx, -d / 2 - 0.046, 0.94), 0.009, 0.038, segments=10, mat_idx=0)
    # Brown cloth floor mat in front
    _append_beveled_box(bm, (0.0, -d / 2 - 0.22, 0.009), (0.44, 0.28, 0.018), 5, bevel=0.006)
    return _finalize_bm_object(
        col, "Water_Dispenser", bm,
        [mats["stainless"], mats["dispenser_dark"], mats["led_red"], mats["tap_blue"], mats["fire_red"], mats["towel_brown"]],
        location=(-1.03, Y_MAX - 0.26, 0.0),
    )


def build_refrigerator(col, mats):
    """Silver/grey 2-door top-freezer refrigerator immediately right of dispenser (facing -Y)."""
    bm = bmesh.new()
    w, d, h = 0.60, 0.62, 1.66
    _append_beveled_box(bm, (0.0, 0.0, h / 2), (w, d, h), 0, bevel=0.012)
    _append_box_to_bm(bm, (0.0, -d / 2 - 0.003, 1.18), (w - 0.01, 0.016, 0.022), 1)
    _append_box_to_bm(bm, (-w / 2 + 0.05, -d / 2 - 0.008, 1.24), (0.06, 0.020, 0.05), 2)
    _append_box_to_bm(bm, (-w / 2 + 0.05, -d / 2 - 0.008, 1.09), (0.06, 0.020, 0.08), 2)
    obj = _finalize_bm_object(
        col, "Refrigerator_Silver", bm,
        [mats["fridge_silver"], mats["dispenser_dark"], mats["chrome"]],
        location=(-0.48, Y_MAX - 0.34, 0.0),
    )
    fy = Y_MAX - 0.34 - d / 2 - 0.014
    _add_textured_quad(
        col, "Notice_Fridge_Door",
        (-0.63, fy, 1.32), (-0.33, fy, 1.32),
        (-0.33, fy, 1.54), (-0.63, fy, 1.54),
        mats["notice_fridge"],
    )
    return obj


# ============================================================================
# LEFT WALL (X = -3.60): Wall Box, Round Table, Wet Floor Sign, Trash Bin, Mop
# ============================================================================

def build_trash_bin(col, mats):
    """Grey plastic flip-top 'PUSH' trash bin under left observation window."""
    bm = bmesh.new()
    _append_beveled_box(bm, (0.0, 0.0, 0.25), (0.34, 0.38, 0.50), 0, bevel=0.018)
    _append_beveled_box(bm, (0.0, 0.0, 0.50), (0.365, 0.405, 0.085), 1, bevel=0.016)
    _append_beveled_box(bm, (0.0, 0.0, 0.595), (0.35, 0.39, 0.14), 0, bevel=0.022)
    obj = _finalize_bm_object(
        col, "Trash_Bin_Push", bm,
        [mats["trash_grey"], mats["trash_bag"]],
        location=(X_MIN + 0.24, 4.35, 0.0),
    )
    _add_textured_quad(
        col, "Trash_Bin_PushLabel",
        (X_MIN + 0.422, 4.25, 0.555), (X_MIN + 0.422, 4.45, 0.555),
        (X_MIN + 0.422, 4.45, 0.655), (X_MIN + 0.422, 4.25, 0.655),
        mats["trash_push_label"],
    )
    return obj


def build_mop_and_dustpan(col, mats):
    """Wooden-handled mop and upright black dustpan between trash bin and back-wall pantry."""
    bm = bmesh.new()
    _append_cylinder(bm, (0.0, -0.05, 0.72), 0.013, 1.38, segments=10, rot_euler=(0.06, -0.10, 0.0), mat_idx=0)
    _append_beveled_box(bm, (0.06, -0.05, 0.06), (0.16, 0.18, 0.12), 1, bevel=0.028)
    _append_beveled_box(bm, (0.05, 0.14, 0.045), (0.24, 0.24, 0.09), 2, bevel=0.010)
    _append_cylinder(bm, (-0.01, 0.14, 0.46), 0.011, 0.80, segments=10, rot_euler=(0.0, -0.08, 0.0), mat_idx=2)
    return _finalize_bm_object(
        col, "Mop_And_Dustpan", bm,
        [mats["mop_wood"], mats["mop_string"], mats["trash_bag"]],
        location=(X_MIN + 0.16, 4.82, 0.0),
    )


def build_wall_firstaid_box(col, mats):
    bm = bmesh.new()
    _append_beveled_box(bm, (0.0, 0.0, 0.0), (0.14, 0.30, 0.28), 0, bevel=0.008)
    _append_box_to_bm(bm, (0.072, 0.0, 0.0), (0.010, 0.25, 0.22), 1)
    return _finalize_bm_object(
        col, "Wall_FirstAid_Box", bm,
        [mats["plastic_white"], mats["glass_obs"]],
        location=(X_MIN + 0.08, 1.05, 1.48),
    )


def build_wet_floor_sign(col, mats):
    bm = bmesh.new()
    _append_beveled_box(bm, (0.0, 0.0, 0.30), (0.036, 0.28, 0.60), 0, bevel=0.006)
    obj = _finalize_bm_object(
        col, "Wet_Floor_Sign_Yellow", bm,
        [mats["wet_floor"]],
        location=(X_MIN + 0.09, 2.36, 0.0),
        rot_z=-0.06,
    )
    obj.rotation_euler.y = -0.14
    return obj


# ============================================================================
# FRONT WALL (Y = 0.00): Empty Tall Display Shelf & Empty Corner Cubby
# ============================================================================

def build_display_bookshelf_tall(col, mats):
    """Tall EMPTY light-oak 4-tier display bookshelf (NO books, NO grey newspaper stand)."""
    bm = bmesh.new()
    w, d, h = 0.96, 0.36, 1.92
    t = 0.028
    _append_box_to_bm(bm, (-w / 2 + t / 2, 0.0, h / 2), (t, d, h), 0)
    _append_box_to_bm(bm, (w / 2 - t / 2, 0.0, h / 2), (t, d, h), 0)
    _append_box_to_bm(bm, (0.0, -d / 2 + 0.012, h / 2), (w - 2 * t, 0.024, h - 0.02), 0)
    for sz in (0.42, 0.82, 1.22, 1.62):
        _append_box_to_bm(bm, (0.0, 0.02, sz), (w - 2 * t, 0.24, 0.022), 0)
        _append_box_to_bm(bm, (0.0, 0.14, sz + 0.025), (w - 2 * t, 0.020, 0.055), 0)
    _append_box_to_bm(bm, (0.0, 0.0, h - 0.014), (w, d, 0.028), 0)
    return _finalize_bm_object(
        col, "Display_Bookshelf_Tall", bm,
        [mats["bookshelf_oak"]],
        location=(-0.82, 0.22, 0.0),
    )


def build_corner_cubby_wood(col, mats):
    """Low EMPTY natural-wood 2-shelf open cubby in front-right corner (NO books)."""
    bm = bmesh.new()
    w, d, h = 0.56, 0.34, 0.76
    t = 0.024
    _append_box_to_bm(bm, (0.0, -d / 2 + t / 2, h / 2), (w, t, h), 0)
    _append_box_to_bm(bm, (0.0, d / 2 - t / 2, h / 2), (w, t, h), 0)
    _append_box_to_bm(bm, (w / 2 - t / 2, 0.0, h / 2), (t, d, h), 0)
    _append_box_to_bm(bm, (0.0, 0.0, t / 2), (w, d, t), 0)
    _append_box_to_bm(bm, (0.0, 0.0, h * 0.50), (w, d - 2 * t, t), 0)
    _append_box_to_bm(bm, (0.0, 0.0, h - t / 2), (w, d, t), 0)
    return _finalize_bm_object(
        col, "Corner_Cubby_Wood", bm,
        [mats["wood_cubby"]],
        location=(X_MAX - 0.32, 0.28, 0.0),
    )


# ============================================================================
# Movable Lounge & Study Furniture (each standalone; hidden in Co-creation Mode)
# ============================================================================

def build_round_table_grey(col, mats):
    bm = bmesh.new()
    _append_cylinder(bm, (0.0, 0.0, 0.728), 0.40, 0.026, segments=32, mat_idx=0)
    for k in range(3):
        ang = k * (2 * math.pi / 3)
        res = bmesh.ops.create_cube(bm, size=1.0)
        verts = res["verts"]
        bmesh.ops.scale(bm, vec=(0.34, 0.022, 0.715), verts=verts)
        bmesh.ops.translate(bm, vec=(0.17, 0.0, 0.358), verts=verts)
        bmesh.ops.rotate(bm, matrix=Matrix.Rotation(ang, 3, 'Z'), verts=verts)
        for f in bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = 0
    return _finalize_bm_object(
        col, "Movable_Round_Table_Grey", bm,
        [mats["table_grey"]],
        location=(-3.14, 1.90, 0.0),
    )


def build_sofa_blue_3seat(col, mats):
    bm = bmesh.new()
    w, d, arm_w = 1.86, 0.80, 0.14
    seat_w = w - 2 * arm_w
    for fx in (-w / 2 + 0.10, w / 2 - 0.10):
        for fy in (-d / 2 + 0.10, d / 2 - 0.10):
            _append_box_to_bm(bm, (fx, fy, 0.035), (0.09, 0.09, 0.07), 1)
    _append_beveled_box(bm, (0.0, 0.0, 0.19), (seat_w + 0.04, d - 0.04, 0.24), 0, bevel=0.03, segments=3)
    _append_beveled_box(bm, (-w / 2 + arm_w / 2, 0.0, 0.35), (arm_w, d, 0.56), 0, bevel=0.042, segments=3)
    _append_beveled_box(bm, (w / 2 - arm_w / 2, 0.0, 0.35), (arm_w, d, 0.56), 0, bevel=0.042, segments=3)
    _append_beveled_box(bm, (0.0, -d / 2 + 0.13, 0.43), (seat_w + 0.04, 0.25, 0.72), 0, bevel=0.045, segments=3)
    cw = seat_w / 3.0
    for i in range(3):
        cx = -seat_w / 2 + (i + 0.5) * cw
        _append_beveled_box(bm, (cx, 0.10, 0.36), (cw - 0.015, 0.54, 0.14), 0, bevel=0.038, segments=3)
        _append_beveled_box(bm, (cx, -0.17, 0.57), (cw - 0.015, 0.19, 0.38), 0, bevel=0.042, segments=3)
    return _finalize_bm_object(
        col, "Movable_Sofa_Blue_3Seat", bm,
        [mats["sofa_blue"], mats["sofa_foot"]],
        location=(0.98, 0.52, 0.0),
        smooth=True,
    )


def build_armchair_blue(col, name, location, rot_z, mats):
    bm = bmesh.new()
    w, d, arm_w = 0.80, 0.78, 0.15
    seat_w = w - 2 * arm_w
    _append_beveled_box(bm, (0.0, 0.02, 0.15), (seat_w + 0.04, d - 0.04, 0.28), 0, bevel=0.035, segments=3)
    _append_beveled_box(bm, (-w / 2 + arm_w / 2, 0.0, 0.31), (arm_w, d, 0.62), 0, bevel=0.048, segments=3)
    _append_beveled_box(bm, (w / 2 - arm_w / 2, 0.0, 0.31), (arm_w, d, 0.62), 0, bevel=0.048, segments=3)
    _append_beveled_box(bm, (0.0, -d / 2 + 0.14, 0.39), (seat_w + 0.04, 0.27, 0.76), 0, bevel=0.055, segments=3)
    _append_beveled_box(bm, (0.0, 0.11, 0.34), (seat_w - 0.01, 0.52, 0.15), 0, bevel=0.042, segments=3)
    _append_beveled_box(bm, (0.0, -0.15, 0.58), (seat_w - 0.01, 0.19, 0.36), 0, bevel=0.045, segments=3)
    return _finalize_bm_object(
        col, name, bm,
        [mats["sofa_blue"]],
        location=location,
        rot_z=rot_z,
        smooth=True,
    )


def build_coffee_table_white(col, mats):
    bm = bmesh.new()
    w, d, h = 1.18, 0.76, 0.44
    top_t, leg_s = 0.048, 0.052
    _append_beveled_box(bm, (0.0, 0.0, h - top_t / 2), (w, d, top_t), 0, bevel=0.004)
    for lx in (-w / 2 + leg_s / 2, w / 2 - leg_s / 2):
        for ly in (-d / 2 + leg_s / 2, d / 2 - leg_s / 2):
            _append_box_to_bm(bm, (lx, ly, (h - top_t) / 2), (leg_s, leg_s, h - top_t), 0)
    return _finalize_bm_object(
        col, "Movable_Coffee_Table_White", bm,
        [mats["coffee_white"]],
        location=(0.98, 1.88, 0.0),
    )


def build_sofa_pink_2seat(col, mats):
    """Dusty-rose 2-seater sofa along BACK wall immediately right of the refrigerator."""
    bm = bmesh.new()
    w, d, arm_w = 1.54, 0.78, 0.15
    seat_w = w - 2 * arm_w
    _append_beveled_box(bm, (0.0, 0.0, 0.15), (seat_w + 0.04, d - 0.02, 0.26), 0, bevel=0.035, segments=3)
    _append_beveled_box(bm, (-w / 2 + arm_w / 2, 0.0, 0.31), (arm_w, d - 0.02, 0.56), 0, bevel=0.052, segments=3)
    _append_beveled_box(bm, (w / 2 - arm_w / 2, 0.0, 0.31), (arm_w, d - 0.02, 0.56), 0, bevel=0.052, segments=3)
    _append_beveled_box(bm, (0.0, -d / 2 + 0.13, 0.40), (seat_w + 0.04, 0.25, 0.74), 0, bevel=0.055, segments=3)
    cw = seat_w / 2.0
    for i in range(2):
        cx = -seat_w / 2 + (i + 0.5) * cw
        _append_beveled_box(bm, (cx, 0.10, 0.35), (cw - 0.015, 0.52, 0.15), 0, bevel=0.042, segments=3)
        _append_beveled_box(bm, (cx, -0.15, 0.57), (cw - 0.015, 0.19, 0.36), 0, bevel=0.045, segments=3)
    return _finalize_bm_object(
        col, "Movable_Sofa_Pink_2Seat", bm,
        [mats["sofa_pink"]],
        location=(0.67, Y_MAX - 0.42, 0.0),
        rot_z=math.pi,
        smooth=True,
    )


def build_side_table_glass(col, mats):
    """Low square smoked-glass & chrome side table along BACK wall right beside the pink sofa."""
    bm_f = bmesh.new()
    s, h, r = 0.52, 0.42, 0.014
    for lx in (-s / 2 + 0.02, s / 2 - 0.02):
        for ly in (-s / 2 + 0.02, s / 2 - 0.02):
            _append_cylinder(bm_f, (lx, ly, h / 2), r, h, segments=12, mat_idx=0)
    for rz in (0.14, h - 0.015):
        _append_box_to_bm(bm_f, (0.0, -s / 2 + 0.02, rz), (s - 0.02, 0.022, 0.022), 0)
        _append_box_to_bm(bm_f, (0.0, s / 2 - 0.02, rz), (s - 0.02, 0.022, 0.022), 0)
        _append_box_to_bm(bm_f, (-s / 2 + 0.02, 0.0, rz), (0.022, s - 0.02, 0.022), 0)
        _append_box_to_bm(bm_f, (s / 2 - 0.02, 0.0, rz), (0.022, s - 0.02, 0.022), 0)
    frame_obj = _finalize_bm_object(
        col, "Movable_Side_Table_Frame", bm_f,
        [mats["chrome"]],
        location=(1.76, Y_MAX - 0.34, 0.0),
    )

    bm_g = bmesh.new()
    _append_box_to_bm(bm_g, (0.0, 0.0, h + 0.004), (s - 0.01, s - 0.01, 0.008), 0)
    _finalize_bm_object(
        col, "Movable_Side_Table_Glass", bm_g,
        [mats["glass_smoked"]],
        location=(1.76, Y_MAX - 0.34, 0.0),
    )
    return frame_obj


def build_study_desk(col, name, location, length, depth, top_mat, leg_mat, modesty_mat, mats, with_props=False):
    bm = bmesh.new()
    h = 0.74
    top_t = 0.032
    _append_beveled_box(bm, (0.0, 0.0, h - top_t / 2), (depth, length, top_t), 0, bevel=0.004)
    for ly in (-length / 2 + 0.06, length / 2 - 0.06):
        _append_box_to_bm(bm, (0.0, ly, (h - top_t) / 2), (0.055, 0.045, h - top_t), 1)
        _append_box_to_bm(bm, (0.0, ly, 0.022), (depth - 0.08, 0.055, 0.044), 1)
    _append_box_to_bm(bm, (0.14, 0.0, h * 0.56), (0.022, length - 0.14, 0.44), 2)
    if with_props:
        _append_cylinder(bm, (-0.18, -length / 2 + 0.24, h + 0.062), 0.042, 0.124, segments=14, mat_idx=3)
        _append_cylinder(bm, (-0.22, -length / 2 + 0.10, h + 0.075), 0.032, 0.15, segments=12, mat_idx=4)
        _append_cylinder(bm, (-0.22, -length / 2 + 0.10, h + 0.165), 0.012, 0.035, segments=10, mat_idx=3)
    return _finalize_bm_object(
        col, name, bm,
        [top_mat, leg_mat, modesty_mat, mats["cup_beige"], mats["sanitizer"]],
        location=location,
    )


def build_desk_chair(col, name, location, rot_z, seat_mat, frame_mat):
    bm = bmesh.new()
    _append_beveled_box(bm, (0.0, 0.0, 0.45), (0.48, 0.46, 0.065), 0, bevel=0.018)
    _append_beveled_box(bm, (0.0, -0.22, 0.72), (0.46, 0.06, 0.42), 0, bevel=0.018)
    for lx in (-0.21, 0.21):
        for ly in (-0.20, 0.20):
            _append_cylinder(bm, (lx, ly, 0.22), 0.014, 0.44, segments=10, mat_idx=1)
        _append_box_to_bm(bm, (lx + (0.03 if lx > 0 else -0.03), 0.0, 0.62), (0.038, 0.36, 0.028), 1)
        _append_cylinder(bm, (lx + (0.03 if lx > 0 else -0.03), 0.16, 0.53), 0.012, 0.18, segments=10, mat_idx=1)
        _append_cylinder(bm, (lx + (0.03 if lx > 0 else -0.03), -0.18, 0.53), 0.012, 0.18, segments=10, mat_idx=1)
    return _finalize_bm_object(
        col, name, bm,
        [seat_mat, frame_mat],
        location=location,
        rot_z=rot_z,
    )


def build_all_furniture(mats):
    col = get_or_create_collection("04_Furniture")

    # Fixed back-wall pantry + dispenser + fridge
    build_pantry_lower(col, mats)
    build_pantry_upper(col, mats)
    build_microwave(col, mats)
    build_water_dispenser(col, mats)
    build_refrigerator(col, mats)

    # Fixed left-wall & front-wall fixtures
    build_trash_bin(col, mats)
    build_mop_and_dustpan(col, mats)
    build_wall_firstaid_box(col, mats)
    build_wet_floor_sign(col, mats)
    build_display_bookshelf_tall(col, mats)   # EMPTY
    build_corner_cubby_wood(col, mats)        # EMPTY

    # Movable lounge & study furniture (each standalone; hidden in Co-creation Mode)
    build_round_table_grey(col, mats)
    build_sofa_blue_3seat(col, mats)
    build_coffee_table_white(col, mats)       # EMPTY
    build_armchair_blue(col, "Movable_Armchair_Blue_01", (0.35, 3.22, 0.0), math.pi, mats)
    build_armchair_blue(col, "Movable_Armchair_Blue_02", (1.20, 3.22, 0.0), math.pi, mats)
    build_sofa_pink_2seat(col, mats)
    build_side_table_glass(col, mats)

    # 3 Study desks lined end-to-end along right glass wall (Y=0..6.00)
    build_study_desk(
        col, "Movable_Study_Desk_01", (X_MAX - 0.40, 1.30, 0.0),
        1.60, 0.72, mats["desk_white"], mats["desk_leg_grey"], mats["desk_leg_grey"], mats, with_props=False,
    )
    build_study_desk(
        col, "Movable_Study_Desk_02", (X_MAX - 0.40, 2.94, 0.0),
        1.60, 0.72, mats["desk_grey"], mats["desk_leg_grey"], mats["desk_dark"], mats, with_props=True,
    )
    build_study_desk(
        col, "Movable_Study_Desk_03", (X_MAX - 0.34, 4.78, 0.0),
        1.20, 0.60, mats["desk_grey"], mats["desk_leg_grey"], mats["desk_leg_grey"], mats, with_props=False,
    )

    # 5 Separate desk armchairs facing +X toward desks
    build_desk_chair(col, "Movable_Desk_Chair_01", (2.84, 1.32, 0.0), -math.pi / 2 + 0.08, mats["chair_brown"], mats["chair_black_frame"])
    build_desk_chair(col, "Movable_Desk_Chair_02", (2.48, 2.86, 0.0), -math.pi / 2 + 0.28, mats["chair_black"], mats["chrome"])
    build_desk_chair(col, "Movable_Desk_Chair_03", (2.78, 3.45, 0.0), -math.pi / 2 - 0.14, mats["chair_black"], mats["chair_black_frame"])
    build_desk_chair(col, "Movable_Desk_Chair_04", (2.74, 4.52, 0.0), -math.pi / 2 + 0.10, mats["chair_brown"], mats["chrome"])
    build_desk_chair(col, "Movable_Desk_Chair_05", (2.74, 5.06, 0.0), -math.pi / 2 - 0.08, mats["chair_black"], mats["chair_black_frame"])

    return col
