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
from structures.house_suburban import build_house_suburban
from structures.house_craftsman import build_house_craftsman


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
    build_house_suburban(location=(-22,house_y,0),name='HouseSuburban')
    build_house_craftsman(location=(22,house_y,0),name='HouseCraftsman')
    for i,(x,y,size,tint) in enumerate(((-36,house_y+9,.85,(.84,1,.89)),(-29,house_y+12,1.1,(.9,.95,.82)),
                                        (-12,house_y+12,.88,(1,1,1)),(12,house_y+12,1.07,(.84,.96,.87)),
                                        (30,house_y+12,.95,(.95,1,.86)),(37,house_y+9,1.12,(.86,.93,1)))):
        build_tree_oak(location=(x,y,0),rot_z=i*.71,scale_mult=size,leaf_tint=tint,name='Neighborhood oak '+str(i+1))
    village=build_house_village(location=(0,house_y,0))
    classic=build_house_classic_roblox(location=(0,house_y,0))
    colonial=build_house_colonial(location=(0,house_y,0))
    # Warm key and cool rim aimed at both sidewalk and porch.
    def area(name,position,target,energy,color,size):
        bpy.ops.object.light_add(type='AREA',location=position)
        lamp=bpy.context.object; lamp.name=name; lamp.data.energy=energy
        lamp.data.color=color; lamp.data.size=size
        lamp.rotation_euler=(Vector(target)-lamp.location).to_track_quat('-Z','Y').to_euler()
    area('Warm sidewalk key',(-4,sidewalk-7,6),(0,sidewalk,1.1),900,(1,.78,.58),5)
    area('Cool sidewalk rim',(5,sidewalk+5,5),(0,sidewalk,1.3),1100,(.53,.73,1),5)
    area('Warm porch key',(-2,house_y-10,7),(2,house_y-4.0*h,1.2),950,(1,.75,.52),6)
    area('Cool porch rim',(7,house_y,6),(2,house_y-4.0*h,1.4),800,(.57,.72,1),5)
    a,b=start(6),start(9)
    visibility(village,start(1),end(5)); visibility(classic,a,end(8)); visibility(colonial,b,total_frames)
    for frame,x in ((start(1),0),(start(4),-.22),(mid(4),.22),(start(5),-.22),(mid(5),.22),(end(5),0)):
        village.location.x=x; village.keyframe_insert(data_path='location',frame=frame)
    constant(village)
    win=next(mat for mat in bpy.data.materials if mat.name.startswith('HouseVillage warm glowing 3x4 windows'))
    emit=win.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
    for frame,power in ((start(1),1.3),(start(4),3),(mid(4),5),(start(5),2),(mid(5),5),(end(5),1.5)):
        emit.default_value=power; emit.keyframe_insert(data_path='default_value',frame=frame)
    for curve in win.node_tree.animation_data.action.fcurves:
        for key in curve.keyframe_points: key.interpolation='CONSTANT'
    for i in (6,9):
        poof=build_smoke_poof(location=(0,house_y-2.9*h,2.0*h),scale=1.7*h,name='MorphPoof'+str(i))
        visibility(poof,start(i),mid(i))
    # Rings propagate away from Hero, toward the mansion, in S12 only.
    rings=build_roast_rings(location=(-.15,sidewalk+.15,1.3),name='Hero roast rings')
    visibility(rings,start(12),end(12))
    colonial_scale=1.35*h/2.42
    gf_start=house_y-6.75*colonial_scale; gf_finish=house_y-8.0*colonial_scale
    sign=build_wooden_sign(location=(1.25,gf_finish,.06),scale=.85,name='RentSign')
    visibility(sign,start(16),total_frames)
    # Hide the entire GF hierarchy through S13. Face keys below restore only the selected decal.
    visibility(gf['root'],start(14),total_frames)
    # One-frame face changes (some mid-shot) are all relative to the shared shot plan.
    def face_timeline(actor,events):
        set_face_timeline(actor['face_map'],[(frame,face) for frame,face in events])
    face_timeline(hero,[(start(1),'smile'),(start(4),'nervous'),(start(6),'surprised'),
                        (start(8),'disbelief'),(start(9),'stare'),(start(11),'smirk'),
                        (start(12),'angry'),(mid(12),'roar'),(start(13),'roar'),(mid(13)+1,'smirk'),
                        (start(14),'stare'),(start(17),'shocked'),(start(19),'disbelief'),(start(20),'sad')])
    face_timeline(bro,[(start(1),'smirk'),(start(3),'cool'),(start(4),'surprised'),
                       (start(6),'laugh'),(start(8),'cool'),(start(10),'cool'),(mid(10),'laugh'),
                       (start(11),'smile'),(start(18),'sad'),(start(19),'stare')])
    face_timeline(gf,[(start(14),'cool'),(start(15),'wink'),(start(16),'smirk')])
    # Baked arm vertices are in actor-local coordinates. Move their origin to
    # the upper outside shoulder before rotating, rather than rotating at the torso.
    def shoulder(actor,name):
        arm=next(o for o in actor['root'].children if o.name == name)
        points=[Vector(v) for v in arm.bound_box]
        center=(min(v.x for v in points)+max(v.x for v in points))/2
        y=(min(v.y for v in points)+max(v.y for v in points))/2
        z=max(v.z for v in points)-.12
        pivot=world.group(name+' shoulder pivot'); pivot.parent=actor['root']; pivot.location=(center,y,z)
        arm.parent=pivot; arm.location=(-center,-y,-z)
        return pivot
    hl=shoulder(hero,'Left Arm'); hr=shoulder(hero,'Right Arm')
    bl=shoulder(bro,'Brother Right arm'); br=shoulder(bro,'Brother Left arm')
    # Local +/-Y lifts the arms outward, -X reaches forward, keeping the face clear.
    poses_arms={1:((0,.25),(0,-.10),(0,.32),(0,-.12)),
        2:((-.28,.30),(0,-.12),(-.70,.85),(0,-.20)),
        3:((0,.12),(-.22,-.30),(0,.12),(-.15,-.35)),
        4:((-.25,.48),(0,-.12),(-.25,.15),(-.4,-.55)),
        5:((-.55,.65),(-.28,-.25),(-.35,.35),(-.6,-.65)),
        6:((0,.12),(0,-.12),(0,.4),(0,-.4)),
        7:((0,.12),(-.15,-.25),(-.50,.95),(-.35,-.8)),
        8:((0,.18),(0,-.18),(-.3,.8),(-.45,-.9)),
        9:((0,.12),(0,-.12),(0,.25),(0,-.2)),
        10:((0,.10),(0,-.1),(-.42,.9),(-.28,-.75)),
        11:((-.25,.42),(0,-.12),(0,.2),(0,-.15)),
        12:((-.3,.5),(-.2,-.35),(0,.1),(0,-.1)),
        13:((-.28,.35),(0,-.15),(0,.1),(0,-.1)),
        14:((0,.12),(0,-.12),(0,.12),(0,-.12)),
        17:((-.6,.7),(-.3,-.4),(-.35,.4),(-.55,-.6)),
        18:((.1,.10),(.12,-.1),(0,.1),(0,-.1)),
        19:((.05,.1),(0,-.1),(0,.1),(0,-.1)),
        20:((.14,.08),(.12,-.08),(.1,.08),(.12,-.08))}
    for shot,angles in poses_arms.items():
        for pivot,(x,y) in zip((hl,hr,bl,br),angles):
            pivot.rotation_euler=(x,y,0); pivot.keyframe_insert(data_path='rotation_euler',frame=start(shot))
    for pivot in (hl,hr,bl,br): constant(pivot)
    # Only the cap's four exact objects spin; Brother R6 Head and face stay put.
    cap=world.group('Cap only spin'); cap.parent=bro['head_group']; cap.location=(0,0,0)
    for prefix in ('Brown cap dome','Red curved cap brim','DONKEY curved cap lettering','Red cap button'):
        obj=next(o for o in bro['head_group'].children if o.name.startswith(prefix))
        obj.parent=cap
    for frame,angle in ((start(1),0),(start(10),0),(mid(10),math.radians(115)),(end(10),2*math.pi),(start(11),2*math.pi)):
        cap.rotation_euler.z=angle; cap.keyframe_insert(data_path='rotation_euler',frame=frame)
    for curve in cap.animation_data.action.fcurves:
        for key in curve.keyframe_points: key.interpolation='LINEAR'
    # Cut-specific staging keeps foreground players inside diagonal wide frames.
    hero_z=hero['root'].location.z; bro_z=bro['root'].location.z
    poses={1:((-6.4,sidewalk+2.3),(-4.9,sidewalk+2.3)),
           2:((-1.9,sidewalk),(0,sidewalk)),
           6:((5.6,sidewalk+4),(4.1,sidewalk+4)),
           7:((-1.9,sidewalk),(0,sidewalk)),
           9:((-4.8,sidewalk+3),(-3.3,sidewalk+3)),
           10:((-1.9,sidewalk),(0,sidewalk)),
           11:((-1.9,sidewalk+.8),(0,sidewalk)),
           12:((-1.3,sidewalk),(30,sidewalk)),
           13:((-1.9,sidewalk+.8),(0,sidewalk)),
           14:((-1.9,sidewalk),(0,sidewalk)),
           19:((-1.0,sidewalk),(.1,sidewalk)),
           20:((-1.1,sidewalk),(.5,sidewalk))}
    for i,(hp,bp) in poses.items():
        hero['root'].location=(*hp,hero_z); hero['root'].keyframe_insert(data_path='location',frame=start(i))
        bro['root'].location=(*bp,bro_z); bro['root'].keyframe_insert(data_path='location',frame=start(i))
    constant(hero['root']); constant(bro['root'])
    # Turn and lean actors as a unit so the baked head and hair stay together.
    for i,hr,br,ht,bt in ((1,0,0,0,0),(3,math.pi/2,-math.pi/2,.08,-.10),
            (4,0,0,0,0),(5,.55,-.45,-.08,-.08),(6,0,0,0,0),
            (8,1.89,0,0,0),(9,0,0,0,0),(11,0,0,-.10,.06),
            (12,math.pi/4,0,0,0),(13,0,0,.12,.04),(14,0,0,0,0),
            (18,0,0,.16,.12),(19,2.85,-2.85,0,0),(20,0,0,.12,-.10)):
        for actor,z,tilt in ((hero,hr,ht),(bro,br,bt)):
            actor['root'].rotation_euler=(tilt,0,z); actor['root'].keyframe_insert(data_path='rotation_euler',frame=start(i))
    constant(hero['root']); constant(bro['root'])
    for i,tilt in ((1,0),(3,-.14),(4,0),(5,.12),(6,0),(11,.12),(13,-.10),(14,0),(18,.16),(19,0),(20,-.16)):
        bro['head_group'].rotation_euler.y=tilt; bro['head_group'].keyframe_insert(data_path='rotation_euler',frame=start(i))
    constant(bro['head_group'])
    # The first step sits outside the porch columns; keep her centered on x=0.
    gf_z=gf['root'].location.z
    for frame,position in ((start(1),(0,gf_start,gf_z+.18)),(start(14),(0,gf_start,gf_z+.18)),
                           (start(16),(0,gf_finish,gf_z)),(start(19),(1.15,sidewalk+3,gf_z)),
                           (start(20),(2.05,sidewalk+1.4,gf_z))):
        gf['root'].location=position; gf['root'].keyframe_insert(data_path='location',frame=frame)
    for c in gf['root'].animation_data.action.fcurves:
        for k in c.keyframe_points: k.interpolation='LINEAR' if k.co.x==start(14) else 'CONSTANT'
    for i,position,rotation in ((1,(1.25,gf_finish,.06),0),(19,(-.45,sidewalk+2.65,.06),math.pi),
                                (20,(3.0,sidewalk+1.35,.06),0)):
        sign.location=position; sign.rotation_euler.z=rotation
        sign.keyframe_insert(data_path='location',frame=start(i)); sign.keyframe_insert(data_path='rotation_euler',frame=start(i))
    constant(sign)
    bag_parts=[o for o in gf['root'].children if o.name in ('Cream canvas tote','Curved shoulder strap','Tote inner')]
    bag_pivot=world.group('Tote swing'); bag_pivot.parent=gf['root']; bag_pivot.location=(.5,0,3.3)
    for obj in bag_parts: obj.parent=bag_pivot; obj.location=(-.5,0,-3.3)
    for frame,angle in ((start(1),0),(start(14),0),(mid(14),.16),(mid(15),-.16),(start(16),0)):
        bag_pivot.rotation_euler.y=angle; bag_pivot.keyframe_insert(data_path='rotation_euler',frame=frame)
    bpy.ops.object.camera_add(); cam=bpy.context.object; cam.name='Episode Camera'; scene.camera=cam
    cam.data.sensor_fit='VERTICAL'; cam.data.clip_end=500; cam.data.dof.use_dof=False
    focus=world.group('Shot Track To Target')
    track=cam.constraints.new(type='TRACK_TO'); track.target=focus; track.track_axis='TRACK_NEGATIVE_Z'; track.up_axis='UP_Y'
    # Each entry is (camera position, tracked aim, focal length).
    # Distant y values scale with the actual lot and the GF position.
    gf_mid=(gf_start+gf_finish)/2
    cameras=(
        ((-7.5,-13.5,2.4),(0,house_y-3,3.4),28),
        ((2.9,sidewalk-4.1,1.7),(0,sidewalk,1.25),36),
        ((-4.1,sidewalk+2.05,2.15),(0,sidewalk,1.35),35),
        ((-6.4,sidewalk-7,.7),(0,house_y-2,3.45),32),
        ((-.95,sidewalk-7.7,2.8),(-.95,sidewalk,1.55),33),
        ((6.5,-12.5,2.6),(0,house_y-3,3.7),28),
        ((-2.8,sidewalk-4.0,1.8),(0,sidewalk,1.28),36),
        ((.65,sidewalk+.85,1.70),(-1.9,sidewalk,1.27),38),
        ((-6.5,-13.0,1.1),(0,house_y-3,4.0),26),
        ((2.6,sidewalk-4.5,1.1),(0,sidewalk,1.32),38),
        ((1.4,sidewalk-5.1,1.65),(-1.9,sidewalk+.8,1.27),36),
        ((.5,sidewalk-10,1.8),(.5,sidewalk,1.3),27),
        ((-4.4,sidewalk-6.0,1.00),(-1.9,sidewalk+.8,1.30),40),
        ((-1.6,gf_start-4.8,1.8),(0,gf_mid,1.2),35),
        ((0,gf_mid-4.4,1.8),(0,gf_mid,1.25),40),
        ((.65,gf_finish-7.3,1.8),(.65,gf_finish,1.2),34),
        ((-4.4,sidewalk-4.0,3.6),(-1.9,sidewalk,1.2),38),
        ((2.8,sidewalk-4.5,3.6),(0,sidewalk,1.2),37),
        ((1.9,sidewalk+9.4,2.3),(-.3,sidewalk+.15,1.25),28),
        ((1.4,sidewalk-8.5,3.2),(.7,sidewalk+2,2.0),22),
    )
    for index,(position,target,lens) in enumerate(cameras,1):
        frame=start(index); cam.location=position; focus.location=target; cam.data.lens=lens
        cam.keyframe_insert(data_path='location',frame=frame); focus.keyframe_insert(data_path='location',frame=frame)
        cam.data.keyframe_insert(data_path='lens',frame=frame)
    constant(cam); constant(focus); constant(cam.data)
    output=Path(opts.out_dir); output.mkdir(parents=True,exist_ok=True)
    for frame in selected:
        scene.frame_set(frame); scene.render.filepath=str(output/f'{frame:06d}.png'); bpy.ops.render.render(write_still=True)


if __name__=='__main__': main()
