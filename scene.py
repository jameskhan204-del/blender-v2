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
from shot_plan import SHOTS, get_shot_ranges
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
    parser.add_argument('--frame-list',default='',help='Optional comma-separated selected frames')
    opts=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    with open(opts.config,encoding='utf-8') as stream: cfg=json.load(stream)
    total_frames=int(os.environ.get('TOTAL_FRAMES',cfg.get('total_frames',960)))
    if not 1<=opts.start_frame<=opts.end_frame<=total_frames: parser.error('frame range outside episode')
    if total_frames<100: parser.error('episode must be at least 100 frames')
    shots=get_shot_ranges(total_frames)
    def start(i): return shots[i-1][1]
    def end(i): return shots[i-1][2]
    def mid(i): return shots[i-1][3]
    selected=([int(value) for value in opts.frame_list.split(',') if value]
              if opts.frame_list else list(range(opts.start_frame,opts.end_frame+1)))
    if not selected or any(f<opts.start_frame or f>opts.end_frame for f in selected):
        parser.error('selected frame outside requested range')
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
    # All story actions use the same boundaries/midpoints as the sheet.
    a,b=start(6),start(9)
    visibility(village,start(1),end(5)); visibility(classic,a,end(8)); visibility(colonial,b,total_frames)
    for frame,x in ((start(1),0),(start(4),-.22),(mid(4),.22),(start(5),-.22),(mid(5),.22),(end(5),0)):
        village.location.x=x; village.keyframe_insert(data_path='location',frame=frame)
    constant(village)
    win=next(mat for mat in bpy.data.materials if mat.name.startswith('HouseVillage warm glowing 3x4 windows'))
    emit=win.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
    for frame,power in ((start(1),.95),(start(4),1.4),(mid(4),4),(start(5),1),(mid(5),4),(end(5),1)):
        emit.default_value=power; emit.keyframe_insert(data_path='default_value',frame=frame)
    for f in win.node_tree.animation_data.action.fcurves:
        for k in f.keyframe_points: k.interpolation='CONSTANT'
    for i in (6,9):
        poof=build_smoke_poof(location=(0,house_y-2.9*h,2.0*h),scale=1.05*h,name='MorphPoof'+str(i))
        visibility(poof,start(i),mid(i))
    # Separate, tiny rings sit beside Hero's shoulder, entirely below his face.
    rings=build_roast_rings(location=(-1.58,sidewalk-1.05,1.02),name='Hero roast rings')
    visibility(rings,start(11),end(13))
    sign=build_wooden_sign(location=(2.48,house_y-5.1*h,.06),scale=.65,name='RentSign')
    visibility(sign,start(14),total_frames)
    def face_timeline(actor,events):
        set_face_timeline(actor['face_map'],[(start(i),face) for i,face in events])
    face_timeline(hero,[(1,'smile'),(4,'nervous'),(6,'surprised'),(9,'stare'),(11,'smirk'),(12,'roar'),(14,'stare'),(18,'shocked'),(20,'disbelief')])
    face_timeline(bro,[(1,'smirk'),(4,'surprised'),(6,'laugh'),(8,'cool'),(10,'laugh'),(14,'smile'),(18,'sad'),(19,'stare')])
    face_timeline(gf,[(1,'cool'),(15,'wink'),(17,'smirk')])
    arm=next(o for o in bro['root'].children if o.name.startswith('Brother Right arm'))
    pivot=world.group('Brother gesture pivot'); pivot.parent=bro['root']; pivot.location=(-1.5,0,4)
    arm.parent=pivot; arm.location=(1.5,0,-4)
    for i,ang in ((1,-.9),(4,0),(6,-1.5),(8,-1.9),(11,0)):
        pivot.rotation_euler.y=ang; pivot.keyframe_insert(data_path='rotation_euler',frame=start(i))
    constant(pivot)
    for frame,angle in ((start(1),0),(start(10),0),(end(10),2*math.pi),(start(11),2*math.pi)):
        bro['head_group'].rotation_euler.z=angle; bro['head_group'].keyframe_insert(data_path='rotation_euler',frame=frame)
    for c in bro['head_group'].animation_data.action.fcurves:
        for k in c.keyframe_points: k.interpolation='LINEAR'
    for frame,dy in ((start(1),0),(start(11),-.8),(start(14),-.8),(start(18),0)):
        hero['root'].location.y=sidewalk+dy; hero['root'].keyframe_insert(data_path='location',frame=frame)
    constant(hero['root'])
    # The GF emerges at the mansion; she and the sign advance together.
    gf_start=house_y-5.1*h; gf_finish=house_y-5.7*h
    for frame,y in ((start(1),sidewalk),(end(13),sidewalk),(start(14),gf_start),(start(17),gf_finish),(end(20),gf_finish)):
        gf['root'].location.x=2; gf['root'].location.y=y; gf['root'].keyframe_insert(data_path='location',frame=frame)
    for c in gf['root'].animation_data.action.fcurves:
        for k in c.keyframe_points: k.interpolation='LINEAR'
    for frame,y in ((start(1),gf_start),(start(14),gf_start),(start(17),gf_finish),(end(20),gf_finish)):
        sign.location.y=y; sign.keyframe_insert(data_path='location',frame=frame)
    bag_parts=[o for o in gf['root'].children if o.name in ('Cream canvas tote','Curved shoulder strap','Tote inner')]
    bag_pivot=world.group('Tote swing'); bag_pivot.parent=gf['root']; bag_pivot.location=(.5,0,3.3)
    for obj in bag_parts:
        obj.parent=bag_pivot; obj.location=(-.5,0,-3.3)
    for frame,angle in ((start(1),0),(start(14),0),(mid(14),.16),(mid(15),-.16),(mid(16),.12),(start(17),0)):
        bag_pivot.rotation_euler.y=angle; bag_pivot.keyframe_insert(data_path='rotation_euler',frame=frame)
    bpy.ops.object.camera_add(); cam=bpy.context.object; cam.name='Episode Camera'; scene.camera=cam
    cam.data.sensor_fit='VERTICAL'; cam.data.clip_end=500; cam.data.dof.use_dof=False
    for index,(_,frame,_,_) in enumerate(shots,1):
        subject=SHOTS[index-1]['subject']
        if subject=='wide':
            cam.location=(0,sidewalk-18,7.5); target=Vector((0,house_y-3,3.7)); cam.data.lens=22
        else:
            if subject=='hero':
                x=-1.9; y=sidewalk+(-.8 if 11<=index<=13 else 0); target_z=1.47
            elif subject=='brother':
                x=0; y=sidewalk; target_z=1.48
            else:
                x=2; target_z=1.38
                y=gf_start+(gf_finish-gf_start)*min(1,max(0,(mid(index)-start(14))/(start(17)-start(14))))
            if subject=='gf_sign':
                # Extra horizontal room to show both GF and the readable sign.
                cam.location=(2.25,y-4.4,1.55); target=Vector((2.25,y,1.35)); cam.data.lens=50
            else:
                # 55mm at 2.8 units: approx 1.22 vertical units, waist/chest up.
                cam.location=(x+.12,y-2.8,1.45 if index in (11,12,13) else 1.65)
                target=Vector((x+.05,y,target_z)); cam.data.lens=55
        cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.keyframe_insert(data_path='location',frame=frame); cam.keyframe_insert(data_path='rotation_euler',frame=frame)
        cam.data.keyframe_insert(data_path='lens',frame=frame)
    constant(cam); constant(cam.data)
    output=Path(opts.out_dir); output.mkdir(parents=True,exist_ok=True)
    for frame in selected:
        scene.frame_set(frame); scene.render.filepath=str(output/f'{frame:06d}.png'); bpy.ops.render.render(write_still=True)


if __name__=='__main__': main()
