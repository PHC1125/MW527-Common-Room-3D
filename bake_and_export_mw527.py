import os
import sys
import json
import math
import time
import traceback
import numpy as np
import bpy
import bmesh

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
BLEND_IN = os.path.join(PROJECT_DIR, "MW 527 Common Room.blend")
TEX_FROSTED = os.path.join(PROJECT_DIR, "textures", "tex_frosted_stripes.png")
LIGHTMAPS_DIR = os.path.join(PROJECT_DIR, "web", "public", "lightmaps")
GLB_OUT = os.path.join(PROJECT_DIR, "web", "public", "models", "mw527_common_room.glb")
LOG_PATH = os.path.join(PROJECT_DIR, "bake_mw527_log.txt")

MAX_RAD = 6.0
GAMMA = 2.2
EXPOSURE = -0.35

# 4 rows (front Y=1.20 -> back Y=6.60), 3 troffers per row
ROW_TROFFERS = {
    1: ("Troffer_00", "Troffer_04", "Troffer_08"),
    2: ("Troffer_01", "Troffer_05", "Troffer_09"),
    3: ("Troffer_02", "Troffer_06", "Troffer_10"),
    4: ("Troffer_03", "Troffer_07", "Troffer_11"),
}

BASE_AREA_LIGHTS = {
    "AdjFront_Area_1": 20.0,
    "AdjFront_Area_2": 20.0,
    "AdjRight_Area_1": 22.0,
    "AdjRight_Area_2": 22.0,
}

GLASS_FROSTED_NAMES = (
    {f"Glass_Front_Panel_{i}" for i in range(1, 5)}
    | {f"Glass_Right_Panel_{i}" for i in range(1, 6)}
)
GLASS_OBS_UPPER = {"Glass_ObsWindow_Upper"}
GLASS_OBS_LOWER = {"Glass_ObsWindow_Lower"}
GLASS_SMOKED = {"Movable_Side_Table_Glass"}
ALL_GLASS_NAMES = GLASS_FROSTED_NAMES | GLASS_OBS_UPPER | GLASS_OBS_LOWER | GLASS_SMOKED


def log(msg):
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def _set_material_emission(mat_name, strength):
    mat = bpy.data.materials.get(mat_name)
    if mat and mat.use_nodes:
        bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf and "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = strength


def _make_off_fluorescent_material():
    name = "Mat_Light_Fluorescent_OFF"
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name], do_unlink=True)
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.36, 0.37, 0.36, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.28
    bsdf.inputs["Emission Strength"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def set_lighting_state(active_rows_set, base_on, mat_on, mat_off, troffer_tube_slot):
    for r in (1, 2, 3, 4):
        is_on = r in active_rows_set
        target_mat = mat_on if is_on else mat_off
        energy = 34.0 if is_on else 0.0
        for tname in ROW_TROFFERS[r]:
            tobj = bpy.data.objects.get(tname)
            if tobj and tobj.type == 'MESH' and tname in troffer_tube_slot:
                tobj.data.materials[troffer_tube_slot[tname]] = target_mat
            lobj = bpy.data.objects.get(f"{tname}_AreaLight")
            if lobj and lobj.type == 'LIGHT':
                lobj.data.energy = energy

    for lname, nom_energy in BASE_AREA_LIGHTS.items():
        lobj = bpy.data.objects.get(lname)
        if lobj and lobj.type == 'LIGHT':
            lobj.data.energy = nom_energy if base_on else 0.0

    _set_material_emission("Mat_Light_Corridor_Emissive", 4.2 if base_on else 0.0)
    _set_material_emission("Mat_LED_Red", 6.0 if base_on else 0.0)
    _set_material_emission("Mat_Thermostat_Screen", 0.35 if base_on else 0.0)

    world = bpy.context.scene.world
    if world and world.use_nodes:
        bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
        if bg:
            bg.inputs["Strength"].default_value = 0.05 if base_on else 0.0


def ensure_explicit_uvmap_on_textured_materials():
    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.node_tree:
            continue
        nt = mat.node_tree
        for node in list(nt.nodes):
            if node.type == 'TEX_IMAGE' and not node.inputs["Vector"].is_linked:
                uv_node = nt.nodes.new("ShaderNodeUVMap")
                uv_node.uv_map = "UVMap"
                uv_node.location = (node.location.x - 220, node.location.y)
                nt.links.new(uv_node.outputs["UV"], node.inputs["Vector"])


def classify_mesh_objects():
    groups = {
        "Atlas_WallsFloor": [],
        "Atlas_Ceiling": [],
        "Atlas_PantryProps": [],
        "Atlas_Lounge": [],
        "Atlas_DesksChairs": [],
    }
    ceiling_prefixes = (
        "Ceiling_", "Troffer_", "HVAC_", "Fire_Detector_", "Sprinkler_",
        "AdjFront_Light_", "AdjRight_Light_",
    )
    pantry_prefixes = (
        "Pantry_", "Water_Dispenser", "Refrigerator_", "Notice_Fridge",
        "Notice_Pantry", "Trash_Bin_", "Mop_And_Dustpan", "Wall_FirstAid_Box",
        "Wet_Floor_Sign_", "Display_Bookshelf_Tall", "Corner_Cubby_Wood",
    )
    lounge_prefixes = (
        "Movable_Round_Table_", "Movable_Sofa_", "Movable_Coffee_Table_",
        "Movable_Armchair_", "Movable_Side_Table_Frame",
    )
    desks_prefixes = (
        "Movable_Study_Desk_", "Movable_Desk_Chair_",
    )

    for obj in sorted(bpy.data.objects, key=lambda o: o.name):
        if obj.type != 'MESH' or obj.name in ALL_GLASS_NAMES:
            continue
        if obj.name.startswith(desks_prefixes):
            groups["Atlas_DesksChairs"].append(obj)
        elif obj.name.startswith(lounge_prefixes):
            groups["Atlas_Lounge"].append(obj)
        elif obj.name.startswith(pantry_prefixes):
            groups["Atlas_PantryProps"].append(obj)
        elif obj.name.startswith(ceiling_prefixes):
            groups["Atlas_Ceiling"].append(obj)
        else:
            groups["Atlas_WallsFloor"].append(obj)

    for k, v in groups.items():
        log(f"  Group {k}: {len(v)} objects")
    return groups


def make_meshes_single_user(objs):
    for obj in objs:
        if obj.type == 'MESH' and obj.data.users > 1:
            obj.data = obj.data.copy()


def _count_inter_object_face_overlaps(objs):
    """Count pairs of UV face AABBs belonging to different objects that strictly overlap."""
    face_boxes = []
    for obj_idx, obj in enumerate(objs):
        me = obj.data
        uv_layer = me.uv_layers.get("BakeUV")
        if uv_layer is None:
            continue
        uv_data = uv_layer.data
        for poly in me.polygons:
            us = [uv_data[li].uv[0] for li in poly.loop_indices]
            vs = [uv_data[li].uv[1] for li in poly.loop_indices]
            if not us:
                continue
            face_boxes.append((obj_idx, min(us), max(us), min(vs), max(vs)))

    # Sort by min_u for fast sweep-line check
    face_boxes.sort(key=lambda b: b[1])
    eps = 1e-4
    overlaps = 0
    for i in range(len(face_boxes)):
        oi, u10, u11, v10, v11 = face_boxes[i]
        for j in range(i + 1, len(face_boxes)):
            oj, u20, u21, v20, v21 = face_boxes[j]
            if u20 >= u11 - eps:
                break
            if oi == oj:
                continue
            if v10 < v21 - eps and v20 < v11 - eps:
                overlaps += 1
                if overlaps >= 50:
                    return overlaps
    return overlaps


def _pack_objects_in_grid(objs):
    """Deterministic non-overlapping grid-cell tiling per object (guaranteed 0 overlaps)."""
    n = len(objs)
    grid_n = math.ceil(math.sqrt(n))
    cell = 1.0 / grid_n
    pad = 0.006
    inner = max(0.01, cell - 2.0 * pad)

    for idx, obj in enumerate(objs):
        me = obj.data
        uv_layer = me.uv_layers.get("BakeUV")
        if uv_layer is None or len(uv_layer.data) == 0:
            continue
        arr = np.empty(len(uv_layer.data) * 2, dtype=np.float32)
        uv_layer.data.foreach_get("uv", arr)
        arr = arr.reshape((-1, 2))
        uv_min = arr.min(axis=0)
        uv_span = np.maximum(arr.max(axis=0) - uv_min, 1e-6)
        norm = (arr - uv_min) / uv_span

        col_i = idx % grid_n
        row_i = idx // grid_n
        tiled = np.empty_like(norm)
        tiled[:, 0] = col_i * cell + pad + norm[:, 0] * inner
        tiled[:, 1] = row_i * cell + pad + norm[:, 1] * inner
        uv_layer.data.foreach_set("uv", tiled.ravel())
        me.uv_layers["UVMap"].active_render = True
        me.uv_layers.active = uv_layer


def prepare_group_bake_uv_smart(group_name, objs):
    t0 = time.time()
    make_meshes_single_user(objs)
    for obj in objs:
        me = obj.data
        if "UVMap" not in me.uv_layers:
            uv0 = me.uv_layers.new(name="UVMap")
            uv0.active_render = True
        else:
            me.uv_layers["UVMap"].active_render = True
        if "BakeUV" in me.uv_layers:
            me.uv_layers.remove(me.uv_layers["BakeUV"])
        bake_uv = me.uv_layers.new(name="BakeUV")
        me.uv_layers.active = bake_uv

        # Unwrap each object individually first so islands are clean and normalized
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(66.0),
            island_margin=0.01,
            area_weight=0.0,
            correct_aspect=True,
            scale_to_bounds=False,
        )
        bpy.ops.object.mode_set(mode='OBJECT')

    # Pack all objects together with strict AABB margin
    pack_ok = False
    try:
        bpy.ops.object.select_all(action='DESELECT')
        for obj in objs:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.select_all(action='SELECT')
        try:
            bpy.ops.uv.pack_islands(
                rotate=False, scale=True, merge_overlap=False,
                margin_method='FRACTION', margin=0.008, shape_method='AABB',
            )
        except TypeError:
            bpy.ops.uv.pack_islands(rotate=False, margin=0.008)
        bpy.ops.object.mode_set(mode='OBJECT')
        pack_ok = True
    except Exception as e:
        log(f"  WARN pack_islands failed on {group_name}: {e}")
        try:
            bpy.ops.object.mode_set(mode='OBJECT')
        except Exception:
            pass

    overlaps = _count_inter_object_face_overlaps(objs) if pack_ok else 999
    if overlaps > 0:
        log(f"  {group_name}: pack_islands had {overlaps} inter-object face overlaps -> switching to strict grid packing")
        _pack_objects_in_grid(objs)
        overlaps = _count_inter_object_face_overlaps(objs)

    log(f"UV unwrapped {group_name} ({len(objs)} objs) in {time.time() - t0:.2f}s | inter-object overlaps={overlaps}")


def _create_bake_proxy(proxy_name, objs):
    bpy.context.view_layer.update()
    combined_bm = bmesh.new()
    uv_src_dst = combined_bm.loops.layers.uv.new("UVMap")
    uv_bake_dst = combined_bm.loops.layers.uv.new("BakeUV")
    mat_list = []
    mat_to_idx = {}

    for obj in objs:
        me = obj.data
        local_to_global = {}
        for slot_idx, slot in enumerate(obj.material_slots):
            mat = slot.material
            if mat is None:
                continue
            if mat.name not in mat_to_idx:
                mat_to_idx[mat.name] = len(mat_list)
                mat_list.append(mat)
            local_to_global[slot_idx] = mat_to_idx[mat.name]

        tmp_bm = bmesh.new()
        tmp_bm.from_mesh(me)
        tmp_bm.transform(obj.matrix_world)
        src_uv = tmp_bm.loops.layers.uv.get("UVMap")
        bake_uv = tmp_bm.loops.layers.uv.get("BakeUV")

        vert_map = {}
        for v in tmp_bm.verts:
            vert_map[v.index] = combined_bm.verts.new(v.co)
        for f in tmp_bm.faces:
            try:
                nf = combined_bm.faces.new([vert_map[v.index] for v in f.verts])
            except ValueError:
                continue
            nf.smooth = f.smooth
            nf.material_index = local_to_global.get(f.material_index, 0)
            for l_old, l_new in zip(f.loops, nf.loops):
                if src_uv:
                    l_new[uv_src_dst].uv = l_old[src_uv].uv
                if bake_uv:
                    l_new[uv_bake_dst].uv = l_old[bake_uv].uv
        tmp_bm.free()

    proxy_me = bpy.data.meshes.new(f"__PROXY_{proxy_name}")
    combined_bm.to_mesh(proxy_me)
    combined_bm.free()
    for m in mat_list:
        proxy_me.materials.append(m)
    if "UVMap" in proxy_me.uv_layers:
        proxy_me.uv_layers["UVMap"].active_render = True
    if "BakeUV" in proxy_me.uv_layers:
        proxy_me.uv_layers.active = proxy_me.uv_layers["BakeUV"]

    proxy_obj = bpy.data.objects.new(f"__PROXY_{proxy_name}", proxy_me)
    bpy.context.scene.collection.objects.link(proxy_obj)
    return proxy_obj, mat_list


def save_linear_webp(img_hdr, out_path, res):
    scene = bpy.context.scene
    vs = scene.view_settings
    prev_vt, prev_look, prev_exp, prev_gam = vs.view_transform, vs.look, vs.exposure, vs.gamma

    n_pix = res * res * 4
    arr = np.empty(n_pix, dtype=np.float32)
    img_hdr.pixels.foreach_get(arr)
    arr = arr.reshape((res, res, 4))

    rgb = np.clip(arr[:, :, :3], 0.0, MAX_RAD) / MAX_RAD
    enc = np.power(rgb, 1.0 / GAMMA)
    out_arr = np.ones((res, res, 4), dtype=np.float32)
    out_arr[:, :, :3] = enc

    img_out = bpy.data.images.new(name="_WEBP_TMP", width=res, height=res, alpha=False, float_buffer=False)
    img_out.colorspace_settings.name = 'Non-Color'
    img_out.pixels.foreach_set(out_arr.ravel())

    vs.view_transform = 'Raw'
    try:
        vs.look = 'None'
    except Exception:
        pass
    vs.exposure = 0.0
    vs.gamma = 1.0

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    scene.render.image_settings.file_format = 'WEBP'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.quality = 95
    img_out.save_render(filepath=out_path, scene=scene)
    bpy.data.images.remove(img_out)

    vs.view_transform = prev_vt
    try:
        vs.look = prev_look
    except Exception:
        pass
    vs.exposure = prev_exp
    vs.gamma = prev_gam


def bake_pass_atlas(pass_name, group_name, objs, res, out_name=None, samples=192, threshold=0.01):
    t0 = time.time()
    save_name = out_name or group_name
    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.cycles.adaptive_threshold = threshold
    proxy_obj, group_mats = _create_bake_proxy(f"{pass_name}_{save_name}", objs)

    img_hdr = bpy.data.images.new(
        name=f"_HDR_{pass_name}_{save_name}",
        width=res, height=res, alpha=False, float_buffer=True,
    )

    temp_nodes = []
    for mat in group_mats:
        if not mat.use_nodes:
            mat.use_nodes = True
        nt = mat.node_tree
        for n in nt.nodes:
            n.select = False
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.name = "__BAKE_TARGET__"
        tex_n.image = img_hdr
        tex_n.location = (600, -400)
        tex_n.select = True
        nt.nodes.active = tex_n
        temp_nodes.append((nt, tex_n))

    for obj in objs:
        obj.hide_render = True

    bpy.ops.object.select_all(action='DESELECT')
    proxy_obj.select_set(True)
    bpy.context.view_layer.objects.active = proxy_obj

    scene.render.bake.use_pass_direct = True
    scene.render.bake.use_pass_indirect = True
    scene.render.bake.use_pass_diffuse = True
    scene.render.bake.use_pass_glossy = True
    scene.render.bake.use_pass_transmission = True
    scene.render.bake.use_pass_emit = True
    scene.render.bake.use_clear = True
    scene.render.bake.margin = 6
    scene.render.bake.margin_type = 'EXTEND'
    scene.render.bake.view_from = 'ABOVE_SURFACE'

    bpy.ops.object.bake(type='COMBINED')

    for obj in objs:
        obj.hide_render = False
    proxy_mesh = proxy_obj.data
    bpy.data.objects.remove(proxy_obj, do_unlink=True)
    bpy.data.meshes.remove(proxy_mesh)

    for nt, tex_n in temp_nodes:
        nt.nodes.remove(tex_n)

    out_webp = os.path.join(LIGHTMAPS_DIR, pass_name, f"{save_name}.webp")
    save_linear_webp(img_hdr, out_webp, res)
    bpy.data.images.remove(img_hdr)
    log(f"    [{pass_name}] {save_name} ({res}x{res}, {samples} spp) in {time.time() - t0:.1f}s")


def make_placeholder_baked_material(group_name):
    mat_name = f"Mat_Baked_{group_name}"
    if mat_name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[mat_name], do_unlink=True)
    mat = bpy.data.materials.new(name=mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    bsdf.inputs["Emission Color"].default_value = (0.5, 0.5, 0.5, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 1.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def assign_baked_material_and_clean_uvs(objs, baked_mat):
    for obj in objs:
        me = obj.data
        me.materials.clear()
        me.materials.append(baked_mat)
        for slot in obj.material_slots:
            slot.link = 'DATA'
        if "BakeUV" in me.uv_layers:
            if "UVMap" in me.uv_layers:
                me.uv_layers.remove(me.uv_layers["UVMap"])
            me.uv_layers["BakeUV"].name = "UVMap"
            me.uv_layers["UVMap"].active = True
            me.uv_layers["UVMap"].active_render = True


def setup_realtime_glass_materials():
    # Frosted-stripe glass partitions (front 4 + right 5)
    img_frost = bpy.data.images.load(TEX_FROSTED, check_existing=True)
    img_frost.pack()

    mat_f = bpy.data.materials.new("Mat_Realtime_Glass_Frosted")
    mat_f.use_nodes = True
    nt = mat_f.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img_frost
    bsdf.inputs["Roughness"].default_value = 0.25
    bsdf.inputs["Emission Strength"].default_value = 0.22
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    for name in GLASS_FROSTED_NAMES:
        obj = bpy.data.objects.get(name)
        if obj and obj.type == 'MESH':
            obj.data.materials.clear()
            obj.data.materials.append(mat_f)

    # Observation window upper & lower frosted panes
    for mat_name, names, col, alpha in [
        ("Mat_Realtime_Glass_ObsUpper", GLASS_OBS_UPPER, (0.50, 0.62, 0.58, 1.0), 0.34),
        ("Mat_Realtime_Glass_ObsLower", GLASS_OBS_LOWER, (0.72, 0.78, 0.76, 1.0), 0.68),
        ("Mat_Realtime_Glass_Smoked", GLASS_SMOKED, (0.09, 0.08, 0.075, 1.0), 0.74),
    ]:
        mat_g = bpy.data.materials.new(mat_name)
        mat_g.use_nodes = True
        nt = mat_g.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Emission Color"].default_value = col
        bsdf.inputs["Emission Strength"].default_value = 0.18
        bsdf.inputs["Roughness"].default_value = 0.10
        bsdf.inputs["Alpha"].default_value = alpha
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        for name in names:
            obj = bpy.data.objects.get(name)
            if obj and obj.type == 'MESH':
                obj.data.materials.clear()
                obj.data.materials.append(mat_g)


def main():
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        f.write("=== MW 527 Common Room Multi-Row OIDN Bake & GLB Export ===\n")
    t_start = time.time()
    try:
        bpy.ops.wm.open_mainfile(filepath=BLEND_IN)
        scene = bpy.context.scene
        scene.render.engine = 'CYCLES'
        scene.cycles.device = 'GPU'
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == 'OPTIX')

        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_min_samples = 32
        scene.cycles.use_denoising = True
        try:
            scene.cycles.denoiser = 'OPENIMAGEDENOISE'
        except Exception:
            scene.cycles.denoiser = 'OPTIX'
        for attr, val in [
            ('denoising_input_passes', 'RGB_ALBEDO_NORMAL'),
            ('denoising_prefilter', 'ACCURATE'),
            ('denoising_use_gpu', True),
        ]:
            if hasattr(scene.cycles, attr):
                try:
                    setattr(scene.cycles, attr, val)
                except Exception:
                    pass
        log(f"Denoiser={scene.cycles.denoiser}, gpu={getattr(scene.cycles, 'denoising_use_gpu', 'n/a')}")

        scene.cycles.max_bounces = 8
        scene.cycles.diffuse_bounces = 4
        scene.cycles.glossy_bounces = 4
        scene.cycles.transmission_bounces = 8

        mat_on = bpy.data.materials.get("Mat_Light_Fluorescent_Emissive")
        mat_off = _make_off_fluorescent_material()
        troffer_tube_slot = {}
        for r, tnames in ROW_TROFFERS.items():
            for tname in tnames:
                tobj = bpy.data.objects.get(tname)
                if tobj and tobj.type == 'MESH':
                    for idx, m in enumerate(tobj.data.materials):
                        if m and m.name == "Mat_Light_Fluorescent_Emissive":
                            troffer_tube_slot[tname] = idx
                            break
        log(f"Indexed {len(troffer_tube_slot)} troffer tube slots across 4 rows.")

        ensure_explicit_uvmap_on_textured_materials()
        groups = classify_mesh_objects()
        for gname, gobjs in groups.items():
            if gobjs:
                prepare_group_bake_uv_smart(gname, gobjs)

        atlas_res = {
            "Atlas_WallsFloor": 2048,
            "Atlas_Ceiling": 1536,
            "Atlas_PantryProps": 2048,
            "Atlas_Lounge": 1536,
            "Atlas_DesksChairs": 1536,
        }
        atlas_samples = {
            "Atlas_WallsFloor": (192, 0.01),
            "Atlas_Ceiling": (192, 0.01),
            "Atlas_PantryProps": (192, 0.01),
            "Atlas_Lounge": (128, 0.012),
            "Atlas_DesksChairs": (128, 0.012),
        }
        bake_passes = [
            ("base", set(), True),
            ("row1", {1}, False),
            ("row2", {2}, False),
            ("row3", {3}, False),
            ("row4", {4}, False),
        ]

        # 5 additive linear passes for all 5 atlases
        for pass_name, rows, base_on in bake_passes:
            t_p = time.time()
            log(f"Baking pass [{pass_name}] (rows={sorted(rows)}, base_on={base_on})...")
            set_lighting_state(rows, base_on, mat_on, mat_off, troffer_tube_slot)
            for gname, gobjs in groups.items():
                if not gobjs:
                    continue
                spp, thr = atlas_samples[gname]
                bake_pass_atlas(pass_name, gname, gobjs, atlas_res[gname], samples=spp, threshold=thr)
            log(f"  Pass [{pass_name}] complete in {time.time() - t_p:.1f}s")

        # Bake spotless furniture-free Atlas_WallsFloor_noc for Co-creation Mode
        movable_objs = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith("Movable_")]
        log(f"Hiding {len(movable_objs)} Movable_* objects for clean floor Atlas_WallsFloor_noc bake...")
        for mo in movable_objs:
            mo.hide_render = True
        for pass_name, rows, base_on in bake_passes:
            set_lighting_state(rows, base_on, mat_on, mat_off, troffer_tube_slot)
            bake_pass_atlas(
                pass_name, "Atlas_WallsFloor", groups["Atlas_WallsFloor"],
                atlas_res["Atlas_WallsFloor"], out_name="Atlas_WallsFloor_noc",
                samples=192, threshold=0.01,
            )
        for mo in movable_objs:
            mo.hide_render = False

        os.makedirs(LIGHTMAPS_DIR, exist_ok=True)
        manifest = {
            "maxRad": MAX_RAD,
            "gamma": GAMMA,
            "exposure": EXPOSURE,
            "passes": ["base", "row1", "row2", "row3", "row4"],
            "atlases": list(atlas_res.keys()),
            "coCreateFloorAtlas": "Atlas_WallsFloor_noc",
        }
        with open(os.path.join(LIGHTMAPS_DIR, "manifest.json"), "w", encoding="utf-8") as mf:
            json.dump(manifest, mf, indent=2)
        log("Wrote manifest.json")

        for gname, gobjs in groups.items():
            if gobjs:
                pmat = make_placeholder_baked_material(gname)
                assign_baked_material_and_clean_uvs(gobjs, pmat)

        setup_realtime_glass_materials()

        for obj in list(bpy.data.objects):
            if obj.type == 'LIGHT':
                bpy.data.objects.remove(obj, do_unlink=True)
        for mat in list(bpy.data.materials):
            if mat.users == 0:
                bpy.data.materials.remove(mat)

        os.makedirs(os.path.dirname(GLB_OUT), exist_ok=True)
        bpy.ops.export_scene.gltf(
            filepath=GLB_OUT,
            export_format='GLB',
            export_image_format='WEBP',
            export_image_quality=88,
            export_draco_mesh_compression_enable=True,
            export_draco_mesh_compression_level=6,
            export_texcoords=True,
            export_normals=True,
            export_materials='EXPORT',
            export_cameras=True,
            export_lights=False,
            export_yup=True,
            export_apply=True,
        )
        glb_mb = os.path.getsize(GLB_OUT) / (1024 * 1024)
        log(f"Exported Draco GLB: {GLB_OUT} ({glb_mb:.2f} MB)")
        log(f"TOTAL TIME: {time.time() - t_start:.1f}s")
        log("SUCCESS")
    except Exception as e:
        log("ERROR: " + str(e))
        log(traceback.format_exc())
    finally:
        os._exit(0)


if __name__ == "__main__":
    main()
