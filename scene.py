"""Render a minimal vertical Cycles test scene in background Blender."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hero_red import build_hero_red
from faces import set_face_timeline, save_contact_sheet


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--start-frame", type=int, required=True)
    parser.add_argument("--end-frame", type=int, required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--config", required=True)
    opts = parser.parse_args(args)
    with open(opts.config, encoding="utf-8") as handle:
        config = json.load(handle)
    frames = int(config["frames"])
    if not 1 <= opts.start_frame <= opts.end_frame <= frames:
        parser.error("frame range must be within 1..config.frames")

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(config["samples"])
    scene.cycles.max_bounces = int(config["max_bounces"])
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.view_settings.view_transform = "AgX"
    scene.render.resolution_x = int(config["width"])
    scene.render.resolution_y = int(config["height"])
    scene.render.resolution_percentage = 100
    scene.render.fps = int(config["fps"])
    scene.render.image_settings.file_format = "PNG"
    scene.frame_start, scene.frame_end = 1, frames

    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "Ground"
    ground_mat = bpy.data.materials.new("Dark Studio Ground")
    ground_mat.diffuse_color = (0.007, 0.0075, 0.009, 1)
    ground_mat.use_nodes = True
    ground_mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = ground_mat.diffuse_color
    ground.data.materials.append(ground_mat)

    hero = build_hero_red()
    set_face_timeline(hero['face_map'], [
        (1, 'smile'), (4, 'laugh'), (8, 'wink'), (11, 'smirk'),
        (15, 'cool'), (18, 'evil'), (21, 'stare'), (25, 'disbelief'),
        (28, 'nervous'), (32, 'sad'), (35, 'surprised'), (39, 'shocked'),
        (42, 'angry'), (45, 'roar'),
    ])

    # #141518 in linear RGB, to match the source's sRGB studio background.
    def linear(c):
        c = c / 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    scene.world.use_nodes = True
    world_bg = scene.world.node_tree.nodes.get("Background")
    world_bg.inputs["Color"].default_value = (*[linear(c) for c in (20, 21, 24)], 1)
    world_bg.inputs["Strength"].default_value = 1

    target = Vector((0, 0, .95))
    def area_light(name, location, energy, color, size):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.name = name
        light.data.energy = energy
        light.data.color = color
        light.data.shape = "DISK"
        light.data.size = size
        light.rotation_euler = (target - light.location).to_track_quat("-Z", "Y").to_euler()
    area_light("Key", (3, -4, 5), 350, (1, 1, 1), 4)
    area_light("Cool Fill", (-3, -3, 3), 180, (.77, .85, 1), 4)
    area_light("White Rim", (0, 3, 4), 400, (1, 1, 1), 3)

    camera_target = Vector((0, 0, 1.58))
    bpy.ops.object.camera_add(location=(0, -2.2, 1.58))
    camera = bpy.context.object
    camera.name = "Camera"
    camera.rotation_euler = (camera_target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = 45
    camera.data.sensor_fit = "VERTICAL"
    camera.data.dof.use_dof = False
    scene.camera = camera

    output = Path(opts.out_dir)
    output.mkdir(parents=True, exist_ok=True)
    if opts.start_frame == 1:
        save_contact_sheet(output / "faces_sheet.png")
    for frame in range(opts.start_frame, opts.end_frame + 1):
        scene.frame_set(frame)
        scene.render.filepath = str(output / f"{frame:06d}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
