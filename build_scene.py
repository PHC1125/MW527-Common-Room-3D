import os
import sys
import math
import traceback

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

import bpy
from mathutils import Vector

from textures import generate_all_textures
from materials import build_all_materials, verify_all_principled_bsdf
from geometry_room import build_room, get_or_create_collection
from geometry_furniture import build_all_furniture

BLEND_OUT = os.path.join(PROJECT_DIR, "MW 527 Common Room.blend")
TEX_DIR = os.path.join(PROJECT_DIR, "textures")
RENDERS_DIR = os.path.join(PROJECT_DIR, "renders", "final")
LOG_PATH = os.path.join(PROJECT_DIR, "build_log.txt")


def log(msg):
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for block in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.lights,
        bpy.data.cameras,
        bpy.data.images,
    ):
        for item in list(block):
            item.use_fake_user = False
            block.remove(item, do_unlink=True)


def setup_world():
    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new("MW527_World")
    w = scene.world
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.012, 0.012, 0.014, 1.0)
    bg.inputs["Strength"].default_value = 0.05
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_aimed_camera(col, name, location, target, lens_mm=16.5, sensor_w=36.0):
    cdata = bpy.data.cameras.new(name)
    cdata.lens = lens_mm
    cdata.sensor_width = sensor_w
    cdata.clip_start = 0.05
    cdata.clip_end = 100.0
    cobj = bpy.data.objects.new(name, cdata)
    cobj.location = Vector(location)
    direction = Vector(target) - Vector(location)
    cobj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    col.objects.link(cobj)
    return cobj


def setup_cameras():
    cam_col = get_or_create_collection("05_Cameras")
    cams = [
        ("01_entry_wide.png", add_aimed_camera(
            cam_col, "Cam_01_Entry_Wide",
            location=(-2.85, 0.55, 1.56), target=(0.35, 4.35, 1.10), lens_mm=14.5,
        )),
        ("02_lounge_to_pantry.png", add_aimed_camera(
            cam_col, "Cam_02_Lounge_To_Pantry",
            location=(0.55, 1.25, 1.58), target=(-1.15, 5.20, 1.12), lens_mm=15.0,
        )),
        ("03_back_to_front.png", add_aimed_camera(
            cam_col, "Cam_03_Back_To_Front",
            location=(-0.55, 4.85, 1.56), target=(0.85, 0.90, 1.12), lens_mm=15.0,
        )),
        ("04_pantry_and_pink_sofa.png", add_aimed_camera(
            cam_col, "Cam_04_Pantry_PinkSofa",
            location=(-0.55, 2.25, 1.52), target=(-0.65, 5.85, 1.16), lens_mm=16.5,
        )),
        ("05_backright_to_entry.png", add_aimed_camera(
            cam_col, "Cam_05_BackRight_To_Entry",
            location=(2.20, 5.15, 1.56), target=(-0.85, 1.45, 1.12), lens_mm=15.0,
        )),
    ]
    bpy.context.scene.camera = cams[0][1]
    return cams


def setup_render(samples=96, res_x=1280, res_y=720):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == 'OPTIX')
    scene.cycles.device = 'GPU'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_min_samples = 24
    scene.cycles.adaptive_threshold = 0.015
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
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 8

    scene.view_settings.view_transform = 'AgX'
    for look_name in ('AgX - Medium High Contrast', 'AgX - Base Contrast', 'None'):
        try:
            scene.view_settings.look = look_name
            break
        except Exception:
            continue
    scene.view_settings.exposure = -0.35
    scene.view_settings.gamma = 1.0

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'


def main():
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        f.write("=== MW 527 Common Room Build ===\n")
    try:
        clear_scene()
        setup_world()
        textures = generate_all_textures(TEX_DIR)
        log(f"Generated {len(textures)} procedural textures.")
        mats = build_all_materials(textures)
        log(f"Created {len(mats)} materials.")

        issues = verify_all_principled_bsdf()
        if issues:
            log("PRINCIPLED BSDF AUDIT FAILED:\n" + "\n".join(issues))
            raise RuntimeError(f"Principled BSDF audit failed: {issues}")
        log(f"Principled BSDF audit PASSED ({len(bpy.data.materials)} materials).")

        build_room(mats)
        build_all_furniture(mats)
        cams = setup_cameras()
        log(f"Total objects: {len(bpy.data.objects)}")

        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
        log(f"Saved: {BLEND_OUT}")

        if "--no-render" not in sys.argv:
            os.makedirs(RENDERS_DIR, exist_ok=True)
            setup_render(samples=96, res_x=1280, res_y=720)
            for fname, cam in cams:
                bpy.context.scene.camera = cam
                out_p = os.path.join(RENDERS_DIR, fname)
                bpy.context.scene.render.filepath = out_p
                bpy.ops.render.render(write_still=True)
                log(f"Rendered: {fname}")
        log("SUCCESS")
    except Exception as e:
        log("ERROR: " + str(e))
        log(traceback.format_exc())
    finally:
        os._exit(0)


if __name__ == "__main__":
    main()
