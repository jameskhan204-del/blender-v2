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
import world_base as world
from props.tree_oak import build_tree_oak
from structures.restaurant_mcdonalds import build_restaurant_mcdonalds
from structures.house_village import build_house_village
from structures.house_classic_roblox import build_house_classic_roblox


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

    hero = build_hero_red()
    h = world.lock_hero_scale(hero['root'])
    layout = world.build_suburban_world(style='day')
    # Separate lots along the same street, all front facades face negative Y.
    y = layout['house_y']
    build_restaurant_mcdonalds(location=(-26, y, 0))
    build_house_village(location=(0, y, 0))
    build_house_classic_roblox(location=(26, y, 0))
    build_tree_oak(location=(-13, y+1.2*h, 0), rot_z=.28, name='Oak between restaurant and village')
    build_tree_oak(location=(13, y+1.2*h, 0), rot_z=-.65, name='Oak between village and classic')
    set_face_timeline(hero['face_map'], [(1,'smile'), (17,'smirk'), (33,'shocked')])
    hero['root'].location.z += .06
    hero['root'].rotation_euler.z = -.12

    # Wide portrait establishing shots. Identical poses across each interval,
    # with stepwise cuts; spacious lens and distance leave both hero and roof in frame.
    bpy.ops.object.camera_add()
    camera = bpy.context.object
    camera.name = 'Camera'
    camera.data.lens = 17
    camera.data.sensor_fit = 'VERTICAL'
    camera.data.clip_end = 500
    camera.data.dof.use_dof = False
    scene.camera = camera
    for frame,x in ((1,-26),(17,0),(33,26)):
        hero['root'].location.x = x - .7*h
        hero['root'].location.y = layout['near_sidewalk_y']
        hero['root'].keyframe_insert(data_path='location',frame=frame)
        camera.location = (x, y-27*h, 6.4*h)
        target = Vector((x, y-1.0*h, 3.3*h))
        camera.rotation_euler = (target-camera.location).to_track_quat('-Z','Y').to_euler()
        camera.keyframe_insert(data_path='location',frame=frame)
        camera.keyframe_insert(data_path='rotation_euler',frame=frame)
    for animated in (camera,hero['root']):
        for fcurve in animated.animation_data.action.fcurves:
            for key in fcurve.keyframe_points:
                key.interpolation = 'CONSTANT'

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
