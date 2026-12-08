"""Episode 1, $1 Haunted House: audio-length-scaled 9:16 comedy staging."""
import argparse
import json
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from hero_red import build_hero_red
from characters.hero_brother import build_hero_brother
from characters.hero_gf import build_hero_gf
from faces import set_face_timeline
import world_base as world
from props.tree_oak import build_tree_oak
from props.vfx_comedy import build_smoke_poof, build_roast_rings, build_wooden_sign
from structures.house_village import build_house_village
from structures.house_classic_roblox import build_house_classic_roblox
from structures.house_colonial import build_house_colonial


def constant(obj):
    if obj.animation_data and obj.animation_data.action:
        for curve in obj.animation_data.action.fcurves:
            for key in curve.keyframe_points: key.interpolation='CONSTANT'


def visibility(root,first,last):
    """Animate descendants, not just the empty parent (which does not hide meshes)."""
    changes={1:first>1,first:False,last+1:True}
    for obj in [root]+list(root.children_recursive):
        for frame,hidden in sorted(changes.items()):
            obj.hide_render=hidden; obj.keyframe_insert(data_path='hide_render',frame=frame)
        constant(obj)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--start-frame',type=int,required=True)
    parser.add_argument('--end-frame',type=int,required=True)
    parser.add_argument('--out-dir',required=True)
    parser.add_argument('--config',required=True)
    opts=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    with open(opts.config,encoding='utf-8') as stream: cfg=json.load(stream)
    total_frames=int(os.environ.get('TOTAL_FRAMES',cfg.get('total_frames',960)))
    if not 1<=opts.start_frame<=opts.end_frame<=total_frames: parser.error('frame range outside episode')
    if total_frames<100: parser.error('episode must be at least 100 frames')
    def beat(fraction): return max(1,min(total_frames,1+round((total_frames-1)*fraction)))
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
    scene=bpy.context.scene; scene.render.engine='CYCLES'; scene.cycles.device='CPU'
    scene.cycles.samples=int(cfg['samples']); scene.cycles.max_bounces=int(cfg['max_bounces'])
    scene.cycles.use_denoising=True; scene.cycles.denoiser='OPENIMAGEDENOISE'
    scene.view_settings.view_transform='AgX'; scene.view_settings.look='AgX - Medium High Contrast'
    scene.render.resolution_x=int(cfg['width']); scene.render.resolution_y=int(cfg['height']); scene.render.resolution_percentage=100
    scene.render.fps=24; scene.render.image_settings.file_format='PNG'; scene.frame_start=1; scene.frame_end=total_frames
    hero=build_hero_red(); h=world.lock_hero_scale(hero['root'])
    layout=world.build_suburban_world(style='spooky_dusk'); sidewalk=layout['near_sidewalk_y']; house_y=layout['house_y']
    hero['root'].location.x=-1.9; hero['root'].location.y=sidewalk; hero['root'].location.z+=.06
    bro=build_hero_brother(location=(0,sidewalk,.06),default_face='smirk')
    gf=build_hero_gf(location=(2.0,sidewalk,.06),default_face='cool')
    build_tree_oak(location=(-8.7,house_y+1.0*h,0),rot_z=.25,name='Left framing oak')
    build_tree_oak(location=(8.7,house_y+1.0*h,0),rot_z=-.5,name='Right framing oak')
    village=build_house_village(location=(0,house_y,0))
    classic=build_house_classic_roblox(location=(0,house_y,0))
    colonial=build_house_colonial(location=(0,house_y,0))
    a,b=beat(.25),beat(.38)
    visibility(village,1,a-1); visibility(classic,a,b-1); visibility(colonial,b,total_frames)
    for p in (.15,.17,.19,.21,.23,.249):
        village.location.x=0 if p in (.15,.249) else (.22 if int(p*100)%4==1 else -.22)
        village.keyframe_insert(data_path='location',frame=beat(p))
    constant(village)
    win=next(mat for mat in bpy.data.materials if mat.name.startswith('HouseVillage warm glowing 3x4 windows'))
    emit=win.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
    for p,power in ((0,.95),(.15,1.4),(.17,4),(.19,1),(.21,4),(.23,1),(.249,3)):
        emit.default_value=power; emit.keyframe_insert(data_path='default_value',frame=beat(p))
    for f in win.node_tree.animation_data.action.fcurves:
        for k in f.keyframe_points: k.interpolation='CONSTANT'
    for frame in (a,b):
        poof=build_smoke_poof(location=(0,house_y-2.9*h,2.0*h),scale=1.35*h,name='MorphPoof'+str(frame))
        visibility(poof,frame,min(total_frames,frame+7))
    rings=build_roast_rings(location=(-1.9,sidewalk-1.08,1.52),name='Hero roast rings')
    visibility(rings,beat(.52),beat(.65)-1)
    sign=build_wooden_sign(location=(3.1,house_y-5.4*h,.06),scale=.85,name='RentSign')
    visibility(sign,beat(.65),total_frames)
    def face_timeline(actor,events):
        changes={beat(p):face for p,face in events}; set_face_timeline(actor['face_map'],sorted(changes.items()))
    face_timeline(hero,[(0,'smile'),(.15,'nervous'),(.25,'surprised'),(.38,'stare'),(.52,'smirk'),(.585,'roar'),(.65,'stare'),(.82,'shocked'),(.91,'disbelief')])
    face_timeline(bro,[(0,'smirk'),(.15,'surprised'),(.25,'laugh'),(.38,'cool'),(.45,'laugh'),(.65,'smile'),(.82,'sad'),(.91,'stare')])
    face_timeline(gf,[(0,'cool'),(.65,'cool'),(.73,'wink'),(.82,'smirk')])
    # Pivot one shoulder of Brother without editing his source module.
    arm=next(o for o in bro['root'].children if o.name.startswith('Brother Right arm'))
    pivot=world.group('Brother gesture pivot'); pivot.parent=bro['root']; pivot.location=(-1.5,0,4)
    arm.parent=pivot; arm.location=(1.5,0,-4)
    for p,ang in ((0,-.9),(.15,0),(.25,-1.5),(.38,-1.9),(.52,0)):
        pivot.rotation_euler.y=ang; pivot.keyframe_insert(data_path='rotation_euler',frame=beat(p))
    constant(pivot)
    # Spin complete cap, face and head around their common headGroup axis.
    for p,angle in ((.38,0),(.43,0),(.48,2*math.pi),(.52,2*math.pi)):
        bro['head_group'].rotation_euler.z=angle; bro['head_group'].keyframe_insert(data_path='rotation_euler',frame=beat(p))
    # Smooth rotation for the visible complete spin, while cuts remain constant.
    for c in bro['head_group'].animation_data.action.fcurves:
        for k in c.keyframe_points: k.interpolation='LINEAR'
    for p,dy in ((0,0),(.52,0),(.56,-.8),(.65,-.8),(.82,0)):
        hero['root'].location.y=sidewalk+dy; hero['root'].keyframe_insert(data_path='location',frame=beat(p))
    # GF emerges from the steps then reaches the sidewalk for the final reaction.
    for p,x,y in ((0,2,sidewalk),(.649,2,sidewalk),(.65,2.0,house_y-5.1*h),(.76,2.0,house_y-5.7*h),(.82,2.0,house_y-5.7*h)):
        gf['root'].location.x=x; gf['root'].location.y=y; gf['root'].keyframe_insert(data_path='location',frame=beat(p))
    for c in gf['root'].animation_data.action.fcurves:
        for k in c.keyframe_points: k.interpolation='LINEAR'
    # Subtle tote sway, attached to shoulder while preserving baked mesh positions.
    bag_parts=[o for o in gf['root'].children if o.name in ('Cream canvas tote','Curved shoulder strap','Tote inner')]
    bag_pivot=world.group('Tote swing'); bag_pivot.parent=gf['root']; bag_pivot.location=(.5,0,3.3)
    for obj in bag_parts:
        obj.parent=bag_pivot; obj.location=(-.5,0,-3.3)
    for p,angle in ((0,0),(.65,0),(.69,.16),(.73,-.16),(.77,.12),(.82,0)):
        bag_pivot.rotation_euler.y=angle; bag_pivot.keyframe_insert(data_path='rotation_euler',frame=beat(p))
    bpy.ops.object.camera_add(); cam=bpy.context.object; cam.name='Episode Camera'; scene.camera=cam
    cam.data.sensor_fit='VERTICAL'; cam.data.clip_end=500; cam.data.dof.use_dof=False
    # Wide house/ensemble at beat boundaries; otherwise ~1.5 second tight cuts.
    cuts=set(range(1,total_frames+1,36)); cuts.update((1,a,b,beat(.65),beat(.82)))
    for frame in sorted(cuts):
        frac=(frame-1)/(total_frames-1)
        wide=frame in (1,a,b,beat(.65),beat(.82))
        if wide:
            cam.location=(0,sidewalk-18,7.5); target=Vector((0,house_y-3,3.7)); cam.data.lens=22
        else:
            if frac<.15: x,y=0,sidewalk
            elif frac<.25: x,y=((-1.9,sidewalk) if (frame//36)%2 else (0,sidewalk))
            elif frac<.52: x,y=0,sidewalk
            elif frac<.65: x,y=-1.9,sidewalk-.8
            elif frac<.82: x,y=2,house_y-5.4*h
            else: x,y=((-1.9,sidewalk) if (frame//36)%2 else (0,sidewalk))
            cam.location=(x+.3,y-4.2,1.6 if .52<=frac<.65 else 1.9)
            target=Vector((x,y,1.30)); cam.data.lens=33
        cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.keyframe_insert(data_path='location',frame=frame); cam.keyframe_insert(data_path='rotation_euler',frame=frame)
        cam.data.keyframe_insert(data_path='lens',frame=frame)
    constant(cam); constant(cam.data)
    output=Path(opts.out_dir); output.mkdir(parents=True,exist_ok=True)
    for frame in range(opts.start_frame,opts.end_frame+1):
        scene.frame_set(frame); scene.render.filepath=str(output/f'{frame:06d}.png'); bpy.ops.render.render(write_still=True)


if __name__=='__main__': main()
