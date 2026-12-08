"""Render a minimal vertical Cycles test scene in background Blender."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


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
    bpy.context.object.name = "Ground"
    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 1))
    cube = bpy.context.object
    cube.name = "Test Cube"
    material = bpy.data.materials.new(name="Cube Color")
    material.diffuse_color = (0.05, 0.3, 0.8, 1.0)
    material.use_nodes = True
    material.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = material.diffuse_color
    cube.data.materials.append(material)
    cube.rotation_euler.z = 0
    cube.keyframe_insert(data_path="rotation_euler", frame=1)
    if frames > 1:
        cube.rotation_euler.z = 2 * math.pi
        cube.keyframe_insert(data_path="rotation_euler", frame=frames)
        for curve in cube.animation_data.action.fcurves:
            for point in curve.keyframe_points:
                point.interpolation = "LINEAR"

    bpy.ops.object.light_add(type="SUN", location=(0, 0, 5))
    sun = bpy.context.object
    sun.name = "Sun"
    sun.rotation_euler = (math.radians(25), math.radians(-30), math.radians(-25))
    sun.data.energy = 3
    bpy.ops.object.camera_add(location=(6, -8, 6))
    camera = bpy.context.object
    camera.name = "Camera"
    camera.rotation_euler = (Vector((0, 0, 1)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = 45
    camera.data.dof.use_dof = False
    scene.camera = camera

    output = Path(opts.out_dir)
    output.mkdir(parents=True, exist_ok=True)
    for frame in range(opts.start_frame, opts.end_frame + 1):
        scene.frame_set(frame)
        scene.render.filepath = str(output / f"{frame:06d}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
