import math
import bpy
import bmesh
from mathutils import Vector


ROOM_W = 7.20       # X: -3.60 .. +3.60 (12 ceiling tiles of 0.60m)
ROOM_D = 6.00       # Y:  0.00 .. +6.00 (10 ceiling tiles of 0.60m)
ROOM_H = 2.78       # Z:  0.00 .. +2.78
GLASS_H = 2.35      # Frosted glass partition height
X_MIN, X_MAX = -3.60, 3.60
Y_MIN, Y_MAX = 0.00, 6.00


def get_or_create_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def make_box_uv(bm, uv_scale=1.0):
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x, co.y
            elif ax >= ay:
                u, v = co.y, co.z
            else:
                u, v = co.x, co.z
            loop[uv_layer].uv = (u * uv_scale, v * uv_scale)


def add_box(col, name, center, size, mat, rot_euler=(0.0, 0.0, 0.0), uv_scale=1.0, bevel=0.0):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)
    make_box_uv(bm, uv_scale=uv_scale)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.location = Vector(center)
    obj.rotation_euler = rot_euler
    obj.data.materials.append(mat)
    if obj.data.uv_layers:
        obj.data.uv_layers[0].name = "UVMap"
    col.objects.link(obj)
    return obj


def add_plane_quad(col, name, p0, p1, p2, p3, mat, uv_rect=(0.0, 0.0, 1.0, 1.0)):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    verts = [bm.verts.new(Vector(p)) for p in (p0, p1, p2, p3)]
    face = bm.faces.new(verts)
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_rect
    for loop, uv in zip(face.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
        loop[uv_layer].uv = uv
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.data.materials.append(mat)
    if obj.data.uv_layers:
        obj.data.uv_layers[0].name = "UVMap"
    col.objects.link(obj)
    return obj


def _append_box_to_bm(bm, center, size, mat_idx=0):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    bmesh.ops.scale(bm, vec=Vector(size), verts=verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=verts)
    for f in bm.faces:
        if all(v in verts for v in f.verts):
            f.material_index = mat_idx
    return verts


def _create_troffer(col, light_col, name, cx, cy, z_ceil, mats, add_light=True):
    """Recessed 1.20m (along X) x 0.30m (along Y) parabolic-louver fluorescent troffer."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()

    l_x, w_y = 1.20, 0.30
    frame_t = 0.022
    depth = 0.06

    # 0: frame, 1: louver, 2: emissive tubes
    _append_box_to_bm(bm, (cx - l_x / 2 + frame_t / 2, cy, z_ceil - 0.004), (frame_t, w_y, 0.012), 0)
    _append_box_to_bm(bm, (cx + l_x / 2 - frame_t / 2, cy, z_ceil - 0.004), (frame_t, w_y, 0.012), 0)
    _append_box_to_bm(bm, (cx, cy - w_y / 2 + frame_t / 2, z_ceil - 0.004), (l_x, frame_t, 0.012), 0)
    _append_box_to_bm(bm, (cx, cy + w_y / 2 - frame_t / 2, z_ceil - 0.004), (l_x, frame_t, 0.012), 0)

    # Recessed upper housing backing
    _append_box_to_bm(bm, (cx, cy, z_ceil + depth), (l_x, w_y, 0.01), 0)

    # Two parallel emissive fluorescent tubes running along X
    for dy in (-0.068, 0.068):
        _append_box_to_bm(bm, (cx, cy + dy, z_ceil - 0.002), (l_x - 0.06, 0.094, 0.016), 2)

    # Center longitudinal parabolic divider along X + transverse louver ribs across Y
    _append_box_to_bm(bm, (cx, cy, z_ceil - 0.008), (l_x - 0.04, 0.012, 0.018), 1)
    n_ribs = 11
    for i in range(n_ribs):
        rx = cx - l_x / 2 + 0.09 + i * ((l_x - 0.18) / (n_ribs - 1))
        _append_box_to_bm(bm, (rx, cy, z_ceil - 0.009), (0.008, w_y - 0.04, 0.016), 1)

    make_box_uv(bm, uv_scale=1.0)
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new(name, me)
    for m in (mats["troffer_frame"], mats["troffer_louver"], mats["light_emissive"]):
        obj.data.materials.append(m)
    if obj.data.uv_layers:
        obj.data.uv_layers[0].name = "UVMap"
    col.objects.link(obj)

    if add_light:
        ldata = bpy.data.lights.new(name=f"{name}_AreaLight", type='AREA')
        ldata.shape = 'RECTANGLE'
        ldata.size = l_x - 0.06
        ldata.size_y = w_y - 0.04
        ldata.energy = 34.0
        ldata.color = (1.0, 0.96, 0.90)
        if hasattr(ldata, "spread"):
            ldata.spread = math.radians(102.0)
        lobj = bpy.data.objects.new(f"{name}_AreaLight", ldata)
        lobj.location = (cx, cy, z_ceil - 0.025)
        lobj.rotation_euler = (0.0, 0.0, 0.0)
        light_col.objects.link(lobj)

    return obj


def _create_hvac_diffuser(col, name, cx, cy, z_ceil, mats, is_return=False):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    s = 0.56
    _append_box_to_bm(bm, (cx, cy, z_ceil + 0.012), (s - 0.04, s - 0.04, 0.012), 1)
    ft = 0.032
    _append_box_to_bm(bm, (cx - s / 2 + ft / 2, cy, z_ceil - 0.004), (ft, s, 0.012), 0)
    _append_box_to_bm(bm, (cx + s / 2 - ft / 2, cy, z_ceil - 0.004), (ft, s, 0.012), 0)
    _append_box_to_bm(bm, (cx, cy - s / 2 + ft / 2, z_ceil - 0.004), (s, ft, 0.012), 0)
    _append_box_to_bm(bm, (cx, cy + s / 2 - ft / 2, z_ceil - 0.004), (s, ft, 0.012), 0)

    if is_return:
        n_slats = 13
        for i in range(n_slats):
            sx = cx - s / 2 + 0.06 + i * ((s - 0.12) / (n_slats - 1))
            _append_box_to_bm(bm, (sx, cy, z_ceil - 0.004), (0.014, s - 0.07, 0.010), 0)
    else:
        for k in range(1, 5):
            r = s * (0.18 * k)
            t = 0.016
            dz = -0.008 - 0.004 * (4 - k)
            _append_box_to_bm(bm, (cx - r / 2, cy, z_ceil + dz), (t, r, 0.010), 0)
            _append_box_to_bm(bm, (cx + r / 2, cy, z_ceil + dz), (t, r, 0.010), 0)
            _append_box_to_bm(bm, (cx, cy - r / 2, z_ceil + dz), (r, t, 0.010), 0)
            _append_box_to_bm(bm, (cx, cy + r / 2, z_ceil + dz), (r, t, 0.010), 0)

    make_box_uv(bm, uv_scale=1.0)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.data.materials.append(mats["hvac_metal"])
    obj.data.materials.append(mats["hvac_dark"])
    if obj.data.uv_layers:
        obj.data.uv_layers[0].name = "UVMap"
    col.objects.link(obj)
    return obj


def _create_sprinkler(col, name, cx, cy, z_ceil, mats):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=12, radius1=0.022, radius2=0.022, depth=0.012)
    bmesh.ops.translate(bm, vec=(cx, cy, z_ceil - 0.006), verts=res["verts"])
    res2 = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=10, radius1=0.007, radius2=0.010, depth=0.042)
    bmesh.ops.translate(bm, vec=(cx, cy, z_ceil - 0.026), verts=res2["verts"])
    make_box_uv(bm, uv_scale=1.0)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.data.materials.append(mats["chrome"])
    if obj.data.uv_layers:
        obj.data.uv_layers[0].name = "UVMap"
    col.objects.link(obj)
    return obj


def _create_fire_detector(col, name, cx, cy, z_ceil, mats):
    return add_box(col, name, (cx, cy, z_ceil - 0.014), (0.095, 0.095, 0.028), mats["fire_red"], bevel=0.008)


def build_room(mats):
    """Build true 7.20m x 6.00m MW 527 Common Room shell, glass partitions, ceiling grid & 12 troffers."""
    arch_col = get_or_create_collection("01_Architecture")
    mep_col = get_or_create_collection("02_Ceiling_MEP")
    light_col = get_or_create_collection("03_Lighting")

    # ------------------------------------------------------------------
    # 1. TERRAZZO FLOOR (7.20 x 6.00 m)
    # ------------------------------------------------------------------
    add_plane_quad(
        arch_col, "Floor_Terrazzo",
        (X_MIN, Y_MIN, 0.0), (X_MAX, Y_MIN, 0.0),
        (X_MAX, Y_MAX, 0.0), (X_MIN, Y_MAX, 0.0),
        mats["floor"], uv_rect=(0.0, 0.0, 1.0, 1.0),
    )

    # ------------------------------------------------------------------
    # 2. SOLID WALLS & SOFFIT HEADERS
    # ------------------------------------------------------------------
    wt = 0.14

    # Back wall (Y = 6.00, full solid wall hosting pantry + dispenser + fridge + pink sofa + side table)
    add_box(arch_col, "Wall_Back", (0.0, Y_MAX + wt / 2, ROOM_H / 2), (ROOM_W + 2 * wt, wt, ROOM_H), mats["wall_cream"])

    # Front wall (Y = 0.00): solid cream X=-3.60..-1.40, 4-panel glass X=-1.40..+3.60
    # Door opening X=-3.26..-2.34, Z=0.0..2.12
    add_box(arch_col, "Wall_Front_LeftPier", (-3.43, -wt / 2, ROOM_H / 2), (0.34, wt, ROOM_H), mats["wall_cream"])
    add_box(arch_col, "Wall_Front_DoorHeader", (-2.80, -wt / 2, 2.45), (0.92, wt, 0.66), mats["wall_cream"])
    add_box(arch_col, "Wall_Front_SwitchPier", (-1.87, -wt / 2, ROOM_H / 2), (0.94, wt, ROOM_H), mats["wall_cream"])
    add_box(arch_col, "Soffit_Front_GlassHeader", (1.10, -wt / 2, 2.565), (5.00, wt, 0.43), mats["wall_cream"])

    # Left wall (X = -3.60, Y=0..6.00): observation window opening Y=2.55..5.20, Z=1.00..2.32
    add_box(arch_col, "Wall_Left_Front", (X_MIN - wt / 2, 1.275, ROOM_H / 2), (wt, 2.55, ROOM_H), mats["wall_cream"])
    add_box(arch_col, "Wall_Left_WinSill", (X_MIN - wt / 2, 3.875, 0.50), (wt, 2.65, 1.00), mats["wall_cream"])
    add_box(arch_col, "Wall_Left_WinHeader", (X_MIN - wt / 2, 3.875, 2.55), (wt, 2.65, 0.46), mats["wall_cream"])
    add_box(arch_col, "Wall_Left_Back", (X_MIN - wt / 2, 5.60, ROOM_H / 2), (wt, 0.80, ROOM_H), mats["wall_cream"])

    # Right wall soffit header above 5-panel glass (X = +3.60, Y=0..6.00)
    add_box(arch_col, "Soffit_Right_GlassHeader", (X_MAX + wt / 2, ROOM_D / 2, 2.565), (wt, ROOM_D + 2 * wt, 0.43), mats["wall_cream"])
    add_box(arch_col, "Trim_BackRight_Corner", (X_MAX - 0.02, Y_MAX - 0.02, GLASS_H / 2), (0.04, 0.04, GLASS_H), mats["alum_channel"])

    # Dark charcoal-brown baseboards (0.10m high)
    bb_h, bb_d = 0.10, 0.015
    add_box(arch_col, "Baseboard_Back", (0.0, Y_MAX - bb_d / 2, bb_h / 2), (ROOM_W, bb_d, bb_h), mats["baseboard"])
    add_box(arch_col, "Baseboard_Left", (X_MIN + bb_d / 2, ROOM_D / 2, bb_h / 2), (bb_d, ROOM_D, bb_h), mats["baseboard"])
    add_box(arch_col, "Baseboard_Front_LeftPier", (-3.43, bb_d / 2, bb_h / 2), (0.34, bb_d, bb_h), mats["baseboard"])
    add_box(arch_col, "Baseboard_Front_SwitchPier", (-1.87, bb_d / 2, bb_h / 2), (0.94, bb_d, bb_h), mats["baseboard"])

    # ------------------------------------------------------------------
    # 3. ENTRY DOOR, CLOSER, SWITCHES & AC THERMOSTATS (Front-Left)
    # ------------------------------------------------------------------
    dx_c = -2.80
    add_box(arch_col, "Door_Frame_Left", (-3.25, 0.01, 1.06), (0.055, 0.09, 2.12), mats["door_frame"])
    add_box(arch_col, "Door_Frame_Right", (-2.35, 0.01, 1.06), (0.055, 0.09, 2.12), mats["door_frame"])
    add_box(arch_col, "Door_Frame_Top", (dx_c, 0.01, 2.10), (0.96, 0.09, 0.055), mats["door_frame"])
    add_box(arch_col, "Entry_Door_Leaf", (dx_c, 0.012, 1.045), (0.87, 0.045, 2.07), mats["door_dark_wood"])
    # Silver lever handle on +X side toward switches
    add_box(arch_col, "Door_Handle_Rosette", (-2.44, 0.042, 0.98), (0.055, 0.018, 0.055), mats["chrome"])
    add_box(arch_col, "Door_Handle_Lever", (-2.50, 0.068, 0.98), (0.125, 0.020, 0.020), mats["chrome"])
    # Overhead door closer on -X hinge side
    add_box(arch_col, "Door_Closer_Body", (-3.07, 0.060, 2.01), (0.22, 0.055, 0.055), mats["chrome"])
    add_box(arch_col, "Door_Closer_Arm", (-3.01, 0.060, 2.055), (0.28, 0.014, 0.016), mats["chrome"], rot_euler=(0.0, 0.14, 0.0))

    # Switches & thermostats (X = -2.14 .. -1.68)
    for i, sx in enumerate((-2.06, -1.94, -1.82)):
        add_box(arch_col, f"Wall_Switch_{i+1}", (sx, 0.012, 1.38), (0.085, 0.016, 0.085), mats["plastic_white"], bevel=0.003)
    add_box(arch_col, "Wall_Switch_RedSticker", (-2.06, 0.021, 1.39), (0.024, 0.004, 0.024), mats["red_sticker"])
    add_plane_quad(
        arch_col, "Notice_Above_Switches",
        (-1.74, 0.008, 1.49), (-2.14, 0.008, 1.49),
        (-2.14, 0.008, 1.62), (-1.74, 0.008, 1.62),
        mats["notice_switches"],
    )
    for i, tx in enumerate((-2.02, -1.86)):
        add_box(arch_col, f"Wall_Thermostat_{i+1}", (tx, 0.014, 1.22), (0.092, 0.022, 0.092), mats["plastic_white"], bevel=0.004)
        add_box(arch_col, f"Wall_Thermostat_Screen_{i+1}", (tx, 0.026, 1.23), (0.068, 0.004, 0.052), mats["thermostat_screen"])

    # ------------------------------------------------------------------
    # 4. FROSTED-STRIPE GLASS PARTITIONS & ADJACENT BACKDROPS
    # ------------------------------------------------------------------
    add_box(arch_col, "Glass_Front_BotRail", (1.10, -0.01, 0.018), (5.00, 0.036, 0.036), mats["alum_channel"])
    add_box(arch_col, "Glass_Front_TopRail", (1.10, -0.01, GLASS_H - 0.018), (5.00, 0.036, 0.036), mats["alum_channel"])
    add_box(arch_col, "Glass_Right_BotRail", (X_MAX + 0.01, ROOM_D / 2, 0.018), (0.036, ROOM_D, 0.036), mats["alum_channel"])
    add_box(arch_col, "Glass_Right_TopRail", (X_MAX + 0.01, ROOM_D / 2, GLASS_H - 0.018), (0.036, ROOM_D, 0.036), mats["alum_channel"])

    # Front 4 frameless frosted-stripe panels (X = -1.40 .. +3.60)
    fw = 5.00 / 4.0
    for i in range(4):
        x0 = -1.40 + i * fw + 0.003
        x1 = -1.40 + (i + 1) * fw - 0.003
        add_plane_quad(
            arch_col, f"Glass_Front_Panel_{i+1}",
            (x0, 0.0, 0.036), (x1, 0.0, 0.036),
            (x1, 0.0, GLASS_H - 0.036), (x0, 0.0, GLASS_H - 0.036),
            mats["glass_frosted"],
        )

    # Right 5 frameless frosted-stripe panels (Y = 0.00 .. 6.00)
    rw = ROOM_D / 5.0
    for i in range(5):
        y0 = i * rw + 0.003
        y1 = (i + 1) * rw - 0.003
        add_plane_quad(
            arch_col, f"Glass_Right_Panel_{i+1}",
            (X_MAX, y0, 0.036), (X_MAX, y1, 0.036),
            (X_MAX, y1, GLASS_H - 0.036), (X_MAX, y0, GLASS_H - 0.036),
            mats["glass_frosted"],
        )

    # Left observation window (X = -3.60, Y = 2.55 .. 5.20, Z = 1.00 .. 2.32)
    add_box(arch_col, "ObsWin_Sill_Frame", (X_MIN - 0.03, 3.875, 1.00), (0.14, 2.67, 0.035), mats["alum_channel"])
    add_box(arch_col, "ObsWin_Top_Frame", (X_MIN - 0.03, 3.875, 2.32), (0.14, 2.67, 0.035), mats["alum_channel"])
    add_plane_quad(
        arch_col, "Glass_ObsWindow_Upper",
        (X_MIN - 0.02, 2.55, 1.56), (X_MIN - 0.02, 5.20, 1.56),
        (X_MIN - 0.02, 5.20, 2.30), (X_MIN - 0.02, 2.55, 2.30),
        mats["glass_obs"],
    )
    add_plane_quad(
        arch_col, "Glass_ObsWindow_Lower",
        (X_MIN - 0.02, 2.55, 1.02), (X_MIN - 0.02, 5.20, 1.02),
        (X_MIN - 0.02, 5.20, 1.56), (X_MIN - 0.02, 2.55, 1.56),
        mats["glass_obs_frosted"],
    )
    # 4 taped bilingual pantry notices on observation window lower section (above trash bin)
    obs_notices = [
        (3.15, 1.32, 0.28, 0.22, "notice_pantry_1"),
        (3.48, 1.32, 0.28, 0.22, "notice_pantry_2"),
        (3.15, 1.08, 0.28, 0.20, "notice_pantry_2"),
        (3.49, 1.08, 0.30, 0.20, "notice_pantry_1"),
    ]
    for idx, (ny, nz, nw, nh, mkey) in enumerate(obs_notices):
        add_plane_quad(
            arch_col, f"Notice_ObsWin_{idx+1}",
            (X_MIN + 0.008, ny - nw / 2, nz - nh / 2),
            (X_MIN + 0.008, ny + nw / 2, nz - nh / 2),
            (X_MIN + 0.008, ny + nw / 2, nz + nh / 2),
            (X_MIN + 0.008, ny - nw / 2, nz + nh / 2),
            mats[mkey],
        )

    # Small red/white notice on front glass above corner wooden cubby
    add_plane_quad(
        arch_col, "Notice_FrontGlass_Red",
        (3.14, 0.012, 1.18), (2.86, 0.012, 1.18),
        (2.86, 0.012, 1.40), (3.14, 0.012, 1.40),
        mats["notice_glass_red"],
    )

    # Adjacent backdrop corridors behind front, right & left glass
    add_box(arch_col, "AdjFront_BackWall", (1.15, -1.75, 1.40), (6.40, 0.12, 2.80), mats["adj_wall"])
    add_box(arch_col, "AdjFront_Floor", (1.15, -0.88, -0.02), (6.40, 1.75, 0.04), mats["adj_wall"])
    add_box(arch_col, "AdjFront_Ceiling", (1.15, -0.88, 2.78), (6.40, 1.75, 0.04), mats["adj_wall"])
    for i, bx in enumerate((-0.45, 0.72, 1.88, 3.00)):
        add_box(arch_col, f"Blinds_Front_{i+1}", (bx, -0.22, 1.16), (0.86, 0.02, 2.15), mats["blind_teal"])
    add_box(arch_col, "AdjFront_Light_01", (1.15, -0.95, 2.74), (2.60, 0.24, 0.02), mats["light_corridor"])

    # Right adjacent office backdrop + dark grey Venetian blind panels + pale teal blind near front
    add_box(arch_col, "AdjRight_BackWall", (5.25, ROOM_D / 2, 1.40), (0.12, ROOM_D + 0.8, 2.80), mats["adj_wall"])
    add_box(arch_col, "AdjRight_Floor", (4.42, ROOM_D / 2, -0.02), (1.65, ROOM_D + 0.8, 0.04), mats["adj_wall"])
    add_box(arch_col, "AdjRight_Ceiling", (4.42, ROOM_D / 2, 2.78), (1.65, ROOM_D + 0.8, 0.04), mats["adj_wall"])
    for i, by in enumerate((2.15, 3.70, 5.15)):
        add_box(arch_col, f"Blinds_Right_Dark_{i+1}", (3.84, by, 1.14), (0.02, 0.90, 1.98), mats["blind_dark"])
    add_box(arch_col, "Blinds_Right_Teal_Front", (3.82, 0.85, 1.14), (0.02, 1.05, 2.10), mats["blind_teal"])
    add_box(arch_col, "AdjRight_Light_01", (4.45, 1.80, 2.74), (0.24, 1.20, 0.02), mats["light_corridor"])
    add_box(arch_col, "AdjRight_Light_02", (4.45, 4.40, 2.74), (0.24, 1.20, 0.02), mats["light_corridor"])

    # Left observation alcove backdrop (keep side walls safely behind X=-3.78!)
    add_box(arch_col, "AdjLeft_BackWall", (-5.10, 3.88, 1.40), (0.12, 3.40, 2.80), mats["adj_wall"])
    add_box(arch_col, "AdjLeft_Floor", (-4.46, 3.88, -0.02), (1.36, 3.40, 0.04), mats["adj_wall"])
    add_box(arch_col, "AdjLeft_Ceiling", (-4.46, 3.88, 2.78), (1.36, 3.40, 0.04), mats["adj_wall"])
    add_box(arch_col, "AdjLeft_SideWall_1", (-4.46, 2.18, 1.40), (1.36, 0.12, 2.80), mats["adj_wall"])
    add_box(arch_col, "AdjLeft_SideWall_2", (-4.46, 5.58, 1.40), (1.36, 0.12, 2.80), mats["adj_wall"])
    # Red CNY "福" banner/calendar visible near the back end of the obs window behind the mop
    add_box(arch_col, "AdjLeft_RedAccent", (-4.96, 4.92, 1.72), (0.015, 0.34, 0.42), mats["cny_red"])

    # Base ambient fill lights in adjacent spaces
    for lname, loc, rot, sx, sy, energy in [
        ("AdjFront_Area_1", (0.20, -0.85, 2.60), (0.0, 0.0, 0.0), 1.8, 0.6, 20.0),
        ("AdjFront_Area_2", (2.40, -0.85, 2.60), (0.0, 0.0, 0.0), 1.8, 0.6, 20.0),
        ("AdjRight_Area_1", (4.35, 1.80, 2.60), (0.0, 0.0, 0.0), 0.6, 1.6, 22.0),
        ("AdjRight_Area_2", (4.35, 4.40, 2.60), (0.0, 0.0, 0.0), 0.6, 1.6, 22.0),
    ]:
        ldata = bpy.data.lights.new(name=lname, type='AREA')
        ldata.shape = 'RECTANGLE'
        ldata.size = sx
        ldata.size_y = sy
        ldata.energy = energy
        ldata.color = (0.86, 0.96, 0.94)
        lobj = bpy.data.objects.new(lname, ldata)
        lobj.location = loc
        lobj.rotation_euler = rot
        light_col.objects.link(lobj)

    # ------------------------------------------------------------------
    # 5. SUSPENDED CEILING (12 x 10 grid of 0.60m tiles, 12 Troffers along X)
    # ------------------------------------------------------------------
    add_plane_quad(
        mep_col, "Ceiling_Tiles",
        (X_MIN, Y_MAX, ROOM_H), (X_MAX, Y_MAX, ROOM_H),
        (X_MAX, Y_MIN, ROOM_H), (X_MIN, Y_MIN, ROOM_H),
        mats["ceiling_tile"], uv_rect=(0.0, 0.0, 1.0, 1.0),
    )

    grid_me = bpy.data.meshes.new("Ceiling_TBar_Grid")
    gbm = bmesh.new()
    bar_w, bar_h = 0.024, 0.008
    for ix in range(13):
        gx = X_MIN + ix * 0.60
        _append_box_to_bm(gbm, (gx, ROOM_D / 2, ROOM_H - bar_h / 2), (bar_w, ROOM_D, bar_h), 0)
    for iy in range(11):
        gy = Y_MIN + iy * 0.60
        _append_box_to_bm(gbm, (0.0, gy, ROOM_H - bar_h / 2), (ROOM_W, bar_w, bar_h), 0)
    make_box_uv(gbm, uv_scale=1.0)
    gbm.to_mesh(grid_me)
    gbm.free()
    grid_obj = bpy.data.objects.new("Ceiling_TBar_Grid", grid_me)
    grid_obj.data.materials.append(mats["ceiling_grid"])
    if grid_obj.data.uv_layers:
        grid_obj.data.uv_layers[0].name = "UVMap"
    mep_col.objects.link(grid_obj)

    # 4 rows (Y) x 3 columns (X) = 12 troffers lengthwise along X
    # Row 1 (front Y=0.90): Troffer_00, 04, 08
    # Row 2 (Y=2.40):       Troffer_01, 05, 09
    # Row 3 (Y=3.90):       Troffer_02, 06, 10
    # Row 4 (back Y=5.10):  Troffer_03, 07, 11
    col_xs = (-2.10, 0.30, 2.40)
    row_ys = (0.90, 2.40, 3.90, 5.10)
    idx = 0
    for cx in col_xs:
        for ry in row_ys:
            _create_troffer(mep_col, light_col, f"Troffer_{idx:02d}", cx, ry, ROOM_H, mats, add_light=True)
            idx += 1

    # HVAC supply diffusers & return grilles fitted cleanly to 7.2 x 6.0m grid
    for i, (dx, dy) in enumerate([(-1.20, 1.80), (-1.20, 4.50), (1.50, 1.80), (1.50, 4.50)]):
        _create_hvac_diffuser(mep_col, f"HVAC_Supply_{i+1}", dx, dy, ROOM_H, mats, is_return=False)
    for i, (dx, dy) in enumerate([(-1.20, 3.15), (2.10, 3.15)]):
        _create_hvac_diffuser(mep_col, f"HVAC_Return_{i+1}", dx, dy, ROOM_H, mats, is_return=True)

    _create_fire_detector(mep_col, "Fire_Detector_1", -0.90, 1.20, ROOM_H, mats)
    _create_fire_detector(mep_col, "Fire_Detector_2", 1.50, 4.80, ROOM_H, mats)
    for i, (sx, sy) in enumerate([
        (-2.10, 1.80), (-2.10, 4.50), (0.30, 3.15),
        (0.30, 5.40), (2.70, 1.80), (2.70, 4.50),
    ]):
        _create_sprinkler(mep_col, f"Sprinkler_{i+1}", sx, sy, ROOM_H, mats)

    return {"arch": arch_col, "mep": mep_col, "lights": light_col}
