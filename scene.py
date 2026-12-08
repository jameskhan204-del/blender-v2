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
from structures.house_suburban import build_house_suburban
from characters.hero_brother import build_hero_brother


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
    build_house_suburban(location=(0, layout['house_y'], 0))
    build_tree_oak(location=(-5.4*h, layout['house_y']-1.2*h, 0),
                   rot_z=.28, scale_mult=1.0, leaf_tint=(1.0,1.0,1.0), name='Oak Left')
    build_tree_oak(location=(5.7*h, layout['house_y']-.1*h, 0),
                   rot_z=-.65, scale_mult=.9, leaf_tint=(.94,1.0,.92), name='Oak Right')
    # Both R6 characters share the same 0.35 scale and are grounded on the sidewalk.
    # 2.9m between centers leaves over 1.4m clear between their outstretched arms.
    hero['root'].location.x = -1.45
    hero['root'].location.y = layout['near_sidewalk_y']
    hero['root'].location.z += .06
    hero['root'].rotation_euler.z = .08
    brother = build_hero_brother(location=(1.45, layout['near_sidewalk_y'], .06),
                                 rot_z=-.08, default_face='smile')
    set_face_timeline(hero['face_map'], [(1,'smirk'), (17,'laugh'), (33,'surprised')])
    set_face_timeline(brother['face_map'], [(1,'smile'), (17,'stare'), (33,'angry')])

    # Portrait frame favors the two full figures, with the street and house behind.
    camera_target = Vector((0, layout['near_sidewalk_y'], 1.35))
    bpy.ops.object.camera_add(location=(0, layout['near_sidewalk_y']-8.8, 1.7))
    camera = bpy.context.object
    camera.name = 'Camera'
    camera.rotation_euler = (camera_target - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.lens = 35
    camera.data.sensor_fit = 'VERTICAL'
    camera.data.dof.use_dof = False
    scene.camera = camera
    camera.keyframe_insert(data_path='location', frame=1)
    camera.location.y += .25
    camera.keyframe_insert(data_path='location', frame=frames)
    for fcurve in camera.animation_data.action.fcurves:
        for key in fcurve.keyframe_points:
            key.interpolation='LINEAR'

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
