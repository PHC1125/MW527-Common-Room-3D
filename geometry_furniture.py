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
# Fixed Pantry, Appliances & Corner Fixtures (stay visible in Co-creation Mode)
# ============================================================================

def build_pantry_lower(col, mats):
    """4-bay light-oak base cabinet, speckled countertop, backsplash, sink & chrome faucet."""
    bm = bmesh.new()
    # Local origin at (X=-3.60, Y=5.24, Z=0.0); cabinet spans Y: -1.16..+1.16 (2.32m), X: 0..0.60
    length = 2.32
    depth = 0.60
    cab_h = 0.84
    toe_h = 0.09
    top_t = 0.04

    # 0: oak, 1: countertop, 2: chrome/stainless, 3: baseboard dark, 4: hvac_dark (sink basin dark)
    _append_box_to_bm(bm, (depth / 2 - 0.03, 0.0, toe_h / 2), (depth - 0.06, length, toe_h), 3)
    _append_box_to_bm(bm, (depth / 2, 0.0, toe_h + (cab_h - toe_h) / 2), (depth, length, cab_h - toe_h), 0)

    # 4 bay doors + 4 top drawers + round metal knobs
    bay_w = length / 4.0
    for i in range(4):
        by = -length / 2 + (i + 0.5) * bay_w
        # Top drawer front
        _append_beveled_box(bm, (depth + 0.011, by, 0.74), (0.020, bay_w - 0.012, 0.165), 0, bevel=0.004)
        # Drawer knob / lock
        _append_cylinder(bm, (depth + 0.026, by, 0.74), 0.011, 0.014, segments=12, rot_euler=(0, math.pi / 2, 0), mat_idx=2)
        # Lower door front
        _append_beveled_box(bm, (depth + 0.011, by, 0.37), (0.020, bay_w - 0.012, 0.545), 0, bevel=0.004)
        # Door knob
        knob_y = by + (bay_w * 0.36 if i % 2 == 0 else -bay_w * 0.36)
        _append_cylinder(bm, (depth + 0.026, knob_y, 0.57), 0.011, 0.014, segments=12, rot_euler=(0, math.pi / 2, 0), mat_idx=2)

    # Countertop & low backsplash
    _append_beveled_box(bm, (depth / 2 + 0.015, 0.0, cab_h + top_t / 2), (depth + 0.03, length + 0.02, top_t), 1, bevel=0.004)
    _append_box_to_bm(bm, (0.012, 0.0, cab_h + top_t + 0.055), (0.024, length + 0.02, 0.11), 1)

    # Stainless steel recessed sink rim + drainboard + faucet (center-right bay around local Y=+0.34)
    sy = 0.34
    _append_beveled_box(bm, (0.31, sy, cab_h + top_t + 0.005), (0.44, 0.78, 0.010), 2, bevel=0.003)
    _append_box_to_bm(bm, (0.31, sy - 0.16, cab_h + top_t + 0.009), (0.34, 0.38, 0.006), 4)
    # Chrome faucet gooseneck
    _append_cylinder(bm, (0.11, sy - 0.16, cab_h + top_t + 0.022), 0.022, 0.032, segments=14, mat_idx=2)
    _append_cylinder(bm, (0.11, sy - 0.16, cab_h + top_t + 0.145), 0.011, 0.22, segments=12, mat_idx=2)
    _append_cylinder(bm, (0.18, sy - 0.16, cab_h + top_t + 0.245), 0.011, 0.15, segments=12, rot_euler=(0, math.pi / 2, 0), mat_idx=2)
    _append_cylinder(bm, (0.25, sy - 0.16, cab_h + top_t + 0.215), 0.010, 0.06, segments=12, mat_idx=2)

    # Soap bottle next to sink
    _append_cylinder(bm, (0.17, sy + 0.14, cab_h + top_t + 0.08), 0.034, 0.16, segments=12, mat_idx=2)

    return _finalize_bm_object(
        col, "Pantry_Lower_Cabinets", bm,
        [mats["oak_cabinet"], mats["countertop"], mats["stainless"], mats["baseboard"], mats["hvac_dark"]],
        location=(X_MIN, 5.24, 0.0),
    )


def build_pantry_upper(col, mats):
    """Upper light-oak wall cabinet: left open 2-shelf cubby + 3 closed hinged doors + hanging towels."""
    bm = bmesh.new()
    # 0: oak, 1: chrome, 2: towel_brown, 3: towel_green
    length = 2.32
    depth = 0.36
    z_bot = 1.50
    cab_h = 0.72
    bay_w = length / 4.0

    # Open left bay (bay 0: Y from -1.16 to -0.58)
    y0 = -length / 2
    t = 0.022
    _append_box_to_bm(bm, (depth / 2, y0 + t / 2, z_bot + cab_h / 2), (depth, t, cab_h), 0)  # left side
    _append_box_to_bm(bm, (depth / 2, y0 + bay_w - t / 2, z_bot + cab_h / 2), (depth, t, cab_h), 0)  # divider
    _append_box_to_bm(bm, (depth / 2, y0 + bay_w / 2, z_bot + t / 2), (depth, bay_w, t), 0)  # bottom
    _append_box_to_bm(bm, (depth / 2, y0 + bay_w / 2, z_bot + cab_h - t / 2), (depth, bay_w, t), 0)  # top
    _append_box_to_bm(bm, (depth / 2, y0 + bay_w / 2, z_bot + cab_h * 0.48), (depth - 0.02, bay_w - t, t), 0)  # middle shelf
    _append_box_to_bm(bm, (0.012, y0 + bay_w / 2, z_bot + cab_h / 2), (0.024, bay_w, cab_h), 0)  # back

    # Closed 3 bays (bays 1..3: Y from -0.58 to +1.16)
    closed_w = bay_w * 3.0
    closed_cy = -length / 2 + bay_w + closed_w / 2
    _append_box_to_bm(bm, (depth / 2, closed_cy, z_bot + cab_h / 2), (depth, closed_w, cab_h), 0)
    for i in range(1, 4):
        by = -length / 2 + (i + 0.5) * bay_w
        _append_beveled_box(bm, (depth + 0.010, by, z_bot + cab_h / 2), (0.020, bay_w - 0.010, cab_h - 0.010), 0, bevel=0.004)
        _append_cylinder(bm, (depth + 0.024, by - bay_w * 0.34, z_bot + 0.09), 0.010, 0.014, segments=10, rot_euler=(0, math.pi / 2, 0), mat_idx=1)

    # Hanging brown towel (left of sink) & green towel (right of sink) mounted cleanly under upper cabinet
    _append_cylinder(bm, (0.04, -0.02, 1.48), 0.012, 0.05, segments=10, rot_euler=(0, math.pi / 2, 0), mat_idx=1)
    _append_beveled_box(bm, (0.055, -0.02, 1.30), (0.032, 0.13, 0.34), 2, bevel=0.012, segments=2)
    _append_cylinder(bm, (0.04, 0.90, 1.48), 0.012, 0.05, segments=10, rot_euler=(0, math.pi / 2, 0), mat_idx=1)
    _append_beveled_box(bm, (0.055, 0.90, 1.31), (0.032, 0.13, 0.32), 3, bevel=0.012, segments=2)

    obj = _finalize_bm_object(
        col, "Pantry_Upper_Cabinets", bm,
        [mats["oak_cabinet"], mats["chrome"], mats["towel_brown"], mats["towel_green"]],
        location=(X_MIN, 5.24, 0.0),
    )

    # Taped notices on upper cabinet doors & backsplash wall
    for idx, (ny, nz, nw, nh, mkey) in enumerate([
        (5.00, 1.84, 0.30, 0.22, "notice_pantry_1"),
        (5.60, 1.84, 0.30, 0.22, "notice_pantry_2"),
        (4.84, 1.24, 0.24, 0.18, "notice_pantry_2"),
        (5.42, 1.24, 0.24, 0.18, "notice_pantry_1"),
        (5.82, 1.24, 0.24, 0.18, "notice_pantry_2"),
    ]):
        nx = X_MIN + (0.382 if nz > 1.5 else 0.012)
        _add_textured_quad(
            col, f"Notice_Pantry_{idx+1}",
            (nx, ny - nw / 2, nz - nh / 2),
            (nx, ny + nw / 2, nz - nh / 2),
            (nx, ny + nw / 2, nz + nh / 2),
            (nx, ny - nw / 2, nz + nh / 2),
            mats[mkey],
        )
    return obj


def build_microwave(col, mats):
    """Countertop white/black microwave on left end of pantry counter."""
    bm = bmesh.new()
    # 0: white, 1: black glass, 2: chrome
    _append_beveled_box(bm, (0.0, 0.0, 0.135), (0.34, 0.46, 0.27), 0, bevel=0.008)
    _append_box_to_bm(bm, (0.172, -0.055, 0.135), (0.012, 0.30, 0.195), 1)
    _append_box_to_bm(bm, (0.171, 0.155, 0.135), (0.010, 0.095, 0.205), 1)
    _append_cylinder(bm, (0.184, 0.065, 0.135), 0.009, 0.17, segments=10, mat_idx=2)
    return _finalize_bm_object(
        col, "Pantry_Microwave", bm,
        [mats["microwave_white"], mats["microwave_glass"], mats["chrome"]],
        location=(X_MIN + 0.28, 4.38, 0.88),
    )


def build_water_dispenser(col, mats):
    """Stainless-steel freestanding hot/cold water dispenser with 3 taps & floor mat."""
    bm = bmesh.new()
    # 0: stainless, 1: dark panel, 2: led_red, 3: tap_blue, 4: fire_red (hot tap), 5: towel_brown (mat)
    w, d, h = 0.42, 0.44, 1.28
    _append_beveled_box(bm, (0.0, 0.0, h / 2), (d, w, h), 0, bevel=0.008)
    # Upper recessed control & tap bay
    _append_box_to_bm(bm, (d / 2 + 0.004, 0.0, 1.15), (0.018, w - 0.03, 0.14), 1)
    _append_box_to_bm(bm, (d / 2 + 0.015, 0.0, 1.15), (0.008, 0.08, 0.035), 2)
    # Alcove backing & drip tray shelf
    _append_box_to_bm(bm, (d / 2 + 0.002, 0.0, 0.90), (0.014, w - 0.05, 0.30), 1)
    _append_beveled_box(bm, (d / 2 + 0.055, 0.0, 0.72), (0.12, w - 0.02, 0.05), 0, bevel=0.006)
    # 3 colored taps (Hot red, Warm dark, Cold blue)
    for ty, midx in [(-0.095, 4), (0.0, 0), (0.095, 3)]:
        _append_box_to_bm(bm, (d / 2 + 0.036, ty, 0.98), (0.045, 0.026, 0.055), midx)
        _append_cylinder(bm, (d / 2 + 0.046, ty, 0.94), 0.009, 0.038, segments=10, mat_idx=0)
    # Brown cloth floor mat in front
    _append_beveled_box(bm, (d / 2 + 0.22, 0.0, 0.009), (0.28, 0.44, 0.018), 5, bevel=0.006)

    return _finalize_bm_object(
        col, "Water_Dispenser", bm,
        [mats["stainless"], mats["dispenser_dark"], mats["led_red"], mats["tap_blue"], mats["fire_red"], mats["towel_brown"]],
        location=(X_MIN + 0.26, 6.66, 0.0),
    )


def build_refrigerator(col, mats):
    """Silver/grey 2-door top-freezer refrigerator with notice on upper door."""
    bm = bmesh.new()
    # 0: fridge_silver, 1: dark seam/gasket, 2: chrome
    d, w, h = 0.62, 0.60, 1.66
    _append_beveled_box(bm, (0.0, 0.0, h / 2), (d, w, h), 0, bevel=0.012)
    # Freezer / fridge horizontal seam
    _append_box_to_bm(bm, (d / 2 + 0.003, 0.0, 1.18), (0.016, w - 0.01, 0.022), 1)
    # Recessed handle grooves
    _append_box_to_bm(bm, (d / 2 + 0.008, -w / 2 + 0.05, 1.24), (0.020, 0.06, 0.05), 2)
    _append_box_to_bm(bm, (d / 2 + 0.008, -w / 2 + 0.05, 1.09), (0.020, 0.06, 0.08), 2)
    obj = _finalize_bm_object(
        col, "Refrigerator_Silver", bm,
        [mats["fridge_silver"], mats["dispenser_dark"], mats["chrome"]],
        location=(X_MIN + 0.34, 7.28, 0.0),
    )
    # White notice taped on upper freezer door
    fx = X_MIN + 0.34 + d / 2 + 0.014
    _add_textured_quad(
        col, "Notice_Fridge_Door",
        (fx, 7.12, 1.32), (fx, 7.42, 1.32),
        (fx, 7.42, 1.54), (fx, 7.12, 1.54),
        mats["notice_fridge"],
    )
    return obj


def build_trash_bin(col, mats):
    """Grey plastic flip-top 'PUSH' trash bin with black liner overhang."""
    bm = bmesh.new()
    # 0: trash_grey, 1: trash_bag, 2: trash_push_label
    _append_beveled_box(bm, (0.0, 0.0, 0.25), (0.34, 0.38, 0.50), 0, bevel=0.018)
    _append_beveled_box(bm, (0.0, 0.0, 0.50), (0.365, 0.405, 0.085), 1, bevel=0.016)
    _append_beveled_box(bm, (0.0, 0.0, 0.595), (0.35, 0.39, 0.14), 0, bevel=0.022)
    obj = _finalize_bm_object(
        col, "Trash_Bin_Push", bm,
        [mats["trash_grey"], mats["trash_bag"]],
        location=(X_MIN + 0.24, 3.22, 0.0),
    )
    _add_textured_quad(
        col, "Trash_Bin_PushLabel",
        (X_MIN + 0.422, 3.12, 0.555), (X_MIN + 0.422, 3.32, 0.555),
        (X_MIN + 0.422, 3.32, 0.655), (X_MIN + 0.422, 3.12, 0.655),
        mats["trash_push_label"],
    )
    return obj


def build_mop_and_dustpan(col, mats):
    """Wooden-handled mop and upright black dustpan beside the trash bin."""
    bm = bmesh.new()
    # 0: mop_wood, 1: mop_string, 2: trash_bag (black dustpan)
    # Mop handle leaning gently back against wall
    _append_cylinder(bm, (0.0, -0.05, 0.72), 0.013, 1.38, segments=10, rot_euler=(0.06, -0.10, 0.0), mat_idx=0)
    _append_beveled_box(bm, (0.06, -0.05, 0.06), (0.16, 0.18, 0.12), 1, bevel=0.028)
    # Upright black dustpan
    _append_beveled_box(bm, (0.05, 0.14, 0.045), (0.24, 0.24, 0.09), 2, bevel=0.010)
    _append_cylinder(bm, (-0.01, 0.14, 0.46), 0.011, 0.80, segments=10, rot_euler=(0.0, -0.08, 0.0), mat_idx=2)
    return _finalize_bm_object(
        col, "Mop_And_Dustpan", bm,
        [mats["mop_wood"], mats["mop_string"], mats["trash_bag"]],
        location=(X_MIN + 0.16, 3.74, 0.0),
    )


def build_wall_firstaid_box(col, mats):
    """Small white/clear wall-mounted suggestion/first-aid box on left wall near entry."""
    bm = bmesh.new()
    _append_beveled_box(bm, (0.0, 0.0, 0.0), (0.14, 0.30, 0.28), 0, bevel=0.008)
    _append_box_to_bm(bm, (0.072, 0.0, 0.0), (0.010, 0.25, 0.22), 1)
    return _finalize_bm_object(
        col, "Wall_FirstAid_Box", bm,
        [mats["plastic_white"], mats["glass_obs"]],
        location=(X_MIN + 0.08, 0.88, 1.48),
    )


def build_wet_floor_sign(col, mats):
    """Folded yellow 'Caution Wet Floor' A-frame sign leaning against left wall."""
    bm = bmesh.new()
    _append_beveled_box(bm, (0.0, 0.0, 0.30), (0.036, 0.28, 0.60), 0, bevel=0.006)
    obj = _finalize_bm_object(
        col, "Wet_Floor_Sign_Yellow", bm,
        [mats["wet_floor"]],
        location=(X_MIN + 0.09, 1.50, 0.0),
        rot_z=-0.06,
    )
    obj.rotation_euler.y = -0.14  # lean top gently against left wall
    return obj


def build_display_bookshelf_tall(col, mats):
    """Tall EMPTY light-oak 4-tier angled display bookshelf (NO books, NO grey newspaper stand)."""
    bm = bmesh.new()
    w, d, h = 0.96, 0.36, 1.92
    t = 0.028
    # Two vertical side uprights
    _append_box_to_bm(bm, (-w / 2 + t / 2, 0.0, h / 2), (t, d, h), 0)
    _append_box_to_bm(bm, (w / 2 - t / 2, 0.0, h / 2), (t, d, h), 0)
    # Full back panel
    _append_box_to_bm(bm, (0.0, -d / 2 + 0.012, h / 2), (w - 2 * t, 0.024, h - 0.02), 0)
    # 4 tilted display shelves with front lip rails
    for sz in (0.42, 0.82, 1.22, 1.62):
        _append_box_to_bm(bm, (0.0, 0.02, sz), (w - 2 * t, 0.24, 0.022), 0)
        _append_box_to_bm(bm, (0.0, 0.14, sz + 0.025), (w - 2 * t, 0.020, 0.055), 0)
    # Top cap rail
    _append_box_to_bm(bm, (0.0, 0.0, h - 0.014), (w, d, 0.028), 0)
    return _finalize_bm_object(
        col, "Display_Bookshelf_Tall", bm,
        [mats["bookshelf_oak"]],
        location=(-0.74, 0.22, 0.0),
    )


def build_corner_cubby_wood(col, mats):
    """Low EMPTY natural-wood 2-shelf open cubby in front-right corner (NO books)."""
    bm = bmesh.new()
    w, d, h = 0.56, 0.34, 0.76
    t = 0.024
    _append_box_to_bm(bm, (0.0, -d / 2 + t / 2, h / 2), (w, t, h), 0)
    _append_box_to_bm(bm, (0.0, d / 2 - t / 2, h / 2), (w, t, h), 0)
    _append_box_to_bm(bm, (w / 2 - t / 2, 0.0, h / 2), (t, d, h), 0)  # back against right glass
    _append_box_to_bm(bm, (0.0, 0.0, t / 2), (w, d, t), 0)
    _append_box_to_bm(bm, (0.0, 0.0, h * 0.50), (w, d - 2 * t, t), 0)
    _append_box_to_bm(bm, (0.0, 0.0, h - t / 2), (w, d, t), 0)
    return _finalize_bm_object(
        col, "Corner_Cubby_Wood", bm,
        [mats["wood_cubby"]],
        location=(X_MAX - 0.22, 0.36, 0.0),
    )


# ============================================================================
# Movable Lounge & Study Furniture (each standalone; hidden in Co-creation Mode)
# ============================================================================

def build_round_table_grey(col, mats):
    """Small round light-grey pedestal table with 3-fin star cross base."""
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
        location=(-3.12, 1.02, 0.0),
    )


def build_sofa_blue_3seat(col, mats):
    """Royal-blue 3-seater fabric sofa with rounded boxy arms & low wooden feet, facing +Y."""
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
        location=(1.12, 0.52, 0.0),
        smooth=True,
    )


def build_armchair_blue(col, name, location, rot_z, mats):
    """Boxy royal-blue 1-seater club armchair with smooth rounded upholstery."""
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
    """Matte white rectangular coffee table (EMPTY — NO newspaper)."""
    bm = bmesh.new()
    w, d, h = 1.18, 0.78, 0.44
    top_t, leg_s = 0.048, 0.052
    _append_beveled_box(bm, (0.0, 0.0, h - top_t / 2), (w, d, top_t), 0, bevel=0.004)
    for lx in (-w / 2 + leg_s / 2, w / 2 - leg_s / 2):
        for ly in (-d / 2 + leg_s / 2, d / 2 - leg_s / 2):
            _append_box_to_bm(bm, (lx, ly, (h - top_t) / 2), (leg_s, leg_s, h - top_t), 0)
    return _finalize_bm_object(
        col, "Movable_Coffee_Table_White", bm,
        [mats["coffee_white"]],
        location=(1.12, 1.98, 0.0),
    )


def build_sofa_pink_2seat(col, mats):
    """Dusty-rose / mauve-pink 2-seater fabric sofa against back wall facing -Y."""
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
        location=(-2.00, Y_MAX - 0.42, 0.0),
        rot_z=math.pi,
        smooth=True,
    )


def build_side_table_glass(col, mats):
    """Low square smoked-glass & chrome tubular-frame side table next to pink sofa."""
    # Separate frame and glass top so glass stays excluded from opaque lightmap atlas cleanly!
    bm_f = bmesh.new()
    s, h, r = 0.52, 0.42, 0.014
    for lx in (-s / 2 + 0.02, s / 2 - 0.02):
        for ly in (-s / 2 + 0.02, s / 2 - 0.02):
            _append_cylinder(bm_f, (lx, ly, h / 2), r, h, segments=12, mat_idx=0)
    # Upper & lower horizontal perimeter rails
    for rz in (0.14, h - 0.015):
        _append_box_to_bm(bm_f, (0.0, -s / 2 + 0.02, rz), (s - 0.02, 0.022, 0.022), 0)
        _append_box_to_bm(bm_f, (0.0, s / 2 - 0.02, rz), (s - 0.02, 0.022, 0.022), 0)
        _append_box_to_bm(bm_f, (-s / 2 + 0.02, 0.0, rz), (0.022, s - 0.02, 0.022), 0)
        _append_box_to_bm(bm_f, (s / 2 - 0.02, 0.0, rz), (0.022, s - 0.02, 0.022), 0)
    frame_obj = _finalize_bm_object(
        col, "Movable_Side_Table_Frame", bm_f,
        [mats["chrome"]],
        location=(-0.86, Y_MAX - 0.36, 0.0),
    )

    bm_g = bmesh.new()
    _append_box_to_bm(bm_g, (0.0, 0.0, h + 0.004), (s - 0.01, s - 0.01, 0.008), 0)
    _finalize_bm_object(
        col, "Movable_Side_Table_Glass", bm_g,
        [mats["glass_smoked"]],
        location=(-0.86, Y_MAX - 0.36, 0.0),
    )
    return frame_obj


def build_study_desk(col, name, location, length, depth, top_mat, leg_mat, modesty_mat, mats, with_props=False):
    """Office/study desk aligned lengthwise along Y against right glass wall."""
    bm = bmesh.new()
    h = 0.74
    top_t = 0.032
    # 0: top, 1: leg/frame, 2: modesty panel, 3: cup beige, 4: sanitizer
    _append_beveled_box(bm, (0.0, 0.0, h - top_t / 2), (depth, length, top_t), 0, bevel=0.004)
    # Inverted-T end legs with horizontal feet
    for ly in (-length / 2 + 0.06, length / 2 - 0.06):
        _append_box_to_bm(bm, (0.0, ly, (h - top_t) / 2), (0.055, 0.045, h - top_t), 1)
        _append_box_to_bm(bm, (0.0, ly, 0.022), (depth - 0.08, 0.055, 0.044), 1)
    # Rear modesty panel (toward right glass wall side or middle)
    _append_box_to_bm(bm, (0.14, 0.0, h * 0.56), (0.022, length - 0.14, 0.44), 2)
    if with_props:
        # Small beige cup & clear sanitizer pump bottle
        _append_cylinder(bm, (-0.18, -length / 2 + 0.24, h + 0.062), 0.042, 0.124, segments=14, mat_idx=3)
        _append_cylinder(bm, (-0.22, -length / 2 + 0.10, h + 0.075), 0.032, 0.15, segments=12, mat_idx=4)
        _append_cylinder(bm, (-0.22, -length / 2 + 0.10, h + 0.165), 0.012, 0.035, segments=10, mat_idx=3)
    return _finalize_bm_object(
        col, name, bm,
        [top_mat, leg_mat, modesty_mat, mats["cup_beige"], mats["sanitizer"]],
        location=location,
    )


def build_desk_chair(col, name, location, rot_z, seat_mat, frame_mat):
    """Office armchair with tubular legs, curved armrests, padded seat & backrest."""
    bm = bmesh.new()
    # 0: seat/back upholstery, 1: frame metal
    # Seat cushion
    _append_beveled_box(bm, (0.0, 0.0, 0.45), (0.48, 0.46, 0.065), 0, bevel=0.018)
    # Backrest (tilted slightly back)
    _append_beveled_box(bm, (0.0, -0.22, 0.72), (0.46, 0.06, 0.42), 0, bevel=0.018)
    # 4 legs
    for lx in (-0.21, 0.21):
        for ly in (-0.20, 0.20):
            _append_cylinder(bm, (lx, ly, 0.22), 0.014, 0.44, segments=10, mat_idx=1)
        # Side armrests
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
    """Build every piece of MW 527 furniture as a separate standalone object."""
    col = get_or_create_collection("04_Furniture")

    # Fixed pantry, appliances & corner fixtures
    build_pantry_lower(col, mats)
    build_pantry_upper(col, mats)
    build_microwave(col, mats)
    build_water_dispenser(col, mats)
    build_refrigerator(col, mats)
    build_trash_bin(col, mats)
    build_mop_and_dustpan(col, mats)
    build_wall_firstaid_box(col, mats)
    build_wet_floor_sign(col, mats)
    build_display_bookshelf_tall(col, mats)   # EMPTY — no books, NO grey newspaper stand
    build_corner_cubby_wood(col, mats)        # EMPTY — no books

    # Movable lounge & study furniture (each standalone; hidden in Co-creation Mode)
    build_round_table_grey(col, mats)
    build_sofa_blue_3seat(col, mats)
    build_coffee_table_white(col, mats)       # EMPTY — no newspaper
    build_armchair_blue(col, "Movable_Armchair_Blue_01", (0.58, 3.45, 0.0), math.pi, mats)
    build_armchair_blue(col, "Movable_Armchair_Blue_02", (1.44, 3.45, 0.0), math.pi, mats)
    build_sofa_pink_2seat(col, mats)
    build_side_table_glass(col, mats)

    # 3 Study desks lined along right glass wall (front to back)
    build_study_desk(
        col, "Movable_Study_Desk_01", (X_MAX - 0.39, 1.56, 0.0),
        1.80, 0.74, mats["desk_white"], mats["desk_leg_grey"], mats["desk_leg_grey"], mats, with_props=False,
    )
    build_study_desk(
        col, "Movable_Study_Desk_02", (X_MAX - 0.39, 3.40, 0.0),
        1.80, 0.74, mats["desk_grey"], mats["desk_leg_grey"], mats["desk_dark"], mats, with_props=True,
    )
    build_study_desk(
        col, "Movable_Study_Desk_03", (X_MAX - 0.32, 5.75, 0.0),
        1.20, 0.60, mats["desk_grey"], mats["desk_leg_grey"], mats["desk_leg_grey"], mats, with_props=False,
    )

    # 5 Separate desk armchairs (facing +X toward desks, slight natural angles)
    build_desk_chair(col, "Movable_Desk_Chair_01", (2.82, 1.62, 0.0), -math.pi / 2 + 0.08, mats["chair_brown"], mats["chair_black_frame"])
    build_desk_chair(col, "Movable_Desk_Chair_02", (2.60, 3.05, 0.0), -math.pi / 2 + 0.28, mats["chair_black"], mats["chrome"])
    build_desk_chair(col, "Movable_Desk_Chair_03", (2.78, 3.88, 0.0), -math.pi / 2 - 0.14, mats["chair_black"], mats["chair_black_frame"])
    build_desk_chair(col, "Movable_Desk_Chair_04", (2.78, 5.46, 0.0), -math.pi / 2 + 0.10, mats["chair_brown"], mats["chrome"])
    build_desk_chair(col, "Movable_Desk_Chair_05", (2.78, 6.08, 0.0), -math.pi / 2 - 0.08, mats["chair_black"], mats["chair_black_frame"])

    return col
