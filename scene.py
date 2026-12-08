"""Episode 1, $1 Haunted House: audio-length-scaled 9:16 comedy staging."""
import argparse
import json
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from hero_red import build_hero_red
from characters.hero_brother import build_hero_brother
from characters.hero_gf import build_hero_gf
from faces import set_face_timeline
from shot_plan import SHOTS, get_shot_ranges
import world_base as world
from props.tree_oak import build_tree_oak
from props.vfx_comedy import build_smoke_poof, build_cartoon_ghost, build_wooden_sign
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
    cfg['fps']=30; cfg['output_width']=1080; cfg['output_height']=1920
    total_frames=int(os.environ.get('TOTAL_FRAMES',cfg.get('total_frames',960)))
    if not 1<=opts.start_frame<=opts.end_frame<=total_frames: parser.error('frame range outside episode')
    if total_frames<100: parser.error('episode must be at least 100 frames')
    shots=get_shot_ranges(total_frames)
    def at(seconds): return max(1,min(total_frames,1+round(seconds*30)))
    def start(i): return shots[i-1][1]
    def end(i): return shots[i-1][2]
    def mid(i): return shots[i-1][3]
    selected=([int(value) for value in opts.frame_list.split(',') if value]
              if opts.frame_list else list(range(opts.start_frame,opts.end_frame+1)))
    if not selected or any(f<opts.start_frame or f>opts.end_frame for f in selected):
        parser.error('selected frame outside requested range')
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
    scene=bpy.context.scene; scene.render.engine='BLENDER_EEVEE_NEXT'
    # GTAO is built into newer Eevee; enable legacy controls when present.
    eevee=getattr(scene,'eevee',None)
    scene.eevee.taa_render_samples = 12
    if hasattr(scene.eevee, "use_raytracing"): scene.eevee.use_raytracing = False
    if hasattr(scene.eevee, "use_volumetric_shadows"): scene.eevee.use_volumetric_shadows = False
    if hasattr(scene.eevee, "shadow_resolution_scale"): scene.eevee.shadow_resolution_scale = 0.5
    if eevee and hasattr(eevee,'use_gtao'): eevee.use_gtao=True
    if eevee and hasattr(eevee,'use_soft_shadows'): eevee.use_soft_shadows=True
    scene.view_settings.view_transform='AgX'; scene.view_settings.look='AgX - Medium High Contrast'
    scene.render.resolution_x=int(cfg['width']); scene.render.resolution_y=int(cfg['height']); scene.render.resolution_percentage=100
    scene.render.fps=30; scene.render.image_settings.file_format='PNG'; scene.frame_start=1; scene.frame_end=total_frames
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
        if hasattr(lamp.data,'use_shadow_jitter'): lamp.data.use_shadow_jitter=True
        lamp.rotation_euler=(Vector(target)-lamp.location).to_track_quat('-Z','Y').to_euler()
    area('Warm sidewalk key',(-4,sidewalk-7,6),(0,sidewalk,1.1),900,(1,.78,.58),5)
    area('Cool sidewalk rim',(5,sidewalk+5,5),(0,sidewalk,1.3),1100,(.53,.73,1),5)
    area('Warm porch key',(-2,house_y-10,7),(2,house_y-4.0*h,1.2),950,(1,.75,.52),6)
    area('Cool porch rim',(7,house_y,6),(2,house_y-4.0*h,1.4),800,(.57,.72,1),5)
    # Transformations and flashes are tied to absolute audio seconds.
    morph1,morph2=at(10.8),at(16.8)
    visibility(village,1,morph1-1); visibility(classic,morph1,morph2-1)
    visibility(colonial,morph2,total_frames)
    win=next(mat for mat in bpy.data.materials if mat.name.startswith('HouseVillage warm glowing 3x4 windows'))
    emit=win.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
    for frame,power in ((1,1.0),(at(8.5),1.0),(at(8.5)+4,15.0),(at(8.5)+8,1.0)):
        emit.default_value=power; emit.keyframe_insert(data_path='default_value',frame=frame)
    for i,frame in enumerate((morph1,morph2),1):
        poof=build_smoke_poof(location=(0,house_y-3*h,0),name='MorphPoof'+str(i))
        visibility(poof,frame,frame+7)
        for f,scale in ((frame,.35),(frame+4,1.0),(frame+7,1.2)):
            poof.scale=(scale,scale,scale); poof.keyframe_insert(data_path='scale',frame=f)
    # Door leaf and its texture share a left-edge hinge in porch coordinates.
    porch=next(o for o in colonial.children_recursive if o.name.startswith('Front entry porch'))
    leaf=next(o for o in porch.children if o.name.startswith('Front door leaf'))
    texture=next(o for o in porch.children if o.name.startswith('Front door detailed texture'))
    hinge=world.group('Front door left hinge'); hinge.parent=porch; hinge.location=(-.65,-.06,0)
    for obj in (leaf,texture):
        basis=obj.matrix_basis.copy(); obj.parent=hinge
        obj.matrix_basis=Matrix.Translation(-hinge.location) @ basis
    for frame,angle in ((1,0),(at(27),0),(at(27)+6,math.pi/2),(total_frames,math.pi/2)):
        hinge.rotation_euler.z=angle; hinge.keyframe_insert(data_path='rotation_euler',frame=frame)
    ghost=build_cartoon_ghost(location=(0,house_y-5.0,1.0))
    visibility(ghost,at(32.2),at(34.0))
    for frame,position,angle in ((at(32.2),(0,house_y-5.0,1.0),0),
                                 (at(33.0),(3,house_y-6.0,3.2),math.pi),
                                 (at(34.0),(10,house_y-8.0,10.0),math.tau)):
        ghost.location=position; ghost.rotation_euler.y=angle
        ghost.keyframe_insert(data_path='location',frame=frame)
        ghost.keyframe_insert(data_path='rotation_euler',frame=frame)
    colonial_scale=1.35*h/2.42
    gf_start=house_y-6.75*colonial_scale; gf_finish=house_y-8.0*colonial_scale
    sign=build_wooden_sign(location=(1.25,gf_finish,.06),scale=.85,name='RentSign')
    visibility(sign,start(16),total_frames)
    # Hide the entire GF hierarchy through S13. Face keys below restore only the selected decal.
    visibility(gf['root'],start(14),total_frames)
    # Offset every expression by at least 0.02 world units beyond its head.
    for actor,head_radius in ((hero,.58),(bro,.58),(gf,.51)):
        radius=head_radius+.021/actor['root'].scale.x
        for decal in actor['face_map'].values():
            for vertex in decal.data.vertices:
                length=math.hypot(vertex.co.x,vertex.co.y)
                if length:
                    vertex.co.x*=radius/length; vertex.co.y*=radius/length
            decal.data.update()
            for material in decal.data.materials:
                if hasattr(material,'surface_render_method'): material.surface_render_method='DITHERED'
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
    # R6 meshes are baked into actor-local coordinates. Parent each at its
    # shoulder or hip, preserving its rest transform, with arms vertical.
    def pivot_for(actor,obj,label,hip=False):
        points=[Vector(v) for v in obj.bound_box]
        center=(min(v.x for v in points)+max(v.x for v in points))/2
        y=(min(v.y for v in points)+max(v.y for v in points))/2
        z=max(v.z for v in points)-.03
        pivot=world.group(label); pivot.parent=actor['root']; pivot.location=(center,y,z)
        basis=obj.matrix_basis.copy(); obj.parent=pivot
        obj.matrix_basis=Matrix.Translation(-pivot.location) @ basis
        return pivot
    hl=pivot_for(hero,next(o for o in hero['root'].children if o.name=='Left Arm'),'Hero left shoulder')
    hr=pivot_for(hero,next(o for o in hero['root'].children if o.name=='Right Arm'),'Hero right shoulder')
    bl=pivot_for(bro,next(o for o in bro['root'].children if o.name=='Brother Right arm'),'Brother right shoulder')
    br=pivot_for(bro,next(o for o in bro['root'].children if o.name=='Brother Left arm'),'Brother left shoulder')
    hero_legs=[pivot_for(hero,next(o for o in hero['root'].children if o.name==n),n+' hip',True) for n in ('Left Leg','Right Leg')]
    bro_legs=[pivot_for(bro,o,'Brother hip '+str(i),True) for i,o in enumerate([x for x in bro['root'].children if x.name.startswith('Brother leg')])]
    gf_legs=sorted([o for o in gf['root'].children if o.name.startswith('Woman leg group')],key=lambda o:o.location.x)
    for leg in gf_legs: leg.rotation_euler=(0,0,0)
    # GF's individual upper arm, lower arm, elbow, shoulder and hand share a shoulder pivot.
    gf_arms=[]
    for side in (-1,1):
        pivot=world.group('GF shoulder '+str(side)); pivot.parent=gf['root']; pivot.location=(side*.60,0,3.36)
        candidates=[o for o in gf['root'].children if o.type=='MESH' and
                    o.name.startswith(('Shoulder joint','Elbow joint','Tapered arm','C-grip hand'))]
        for obj in candidates:
            center=obj.location.x
            if obj.name.startswith('C-grip hand'):
                center=sum(v.co.x for v in obj.data.vertices)/len(obj.data.vertices)
            if center*side>0:
                basis=obj.matrix_basis.copy(); obj.parent=pivot
                obj.matrix_basis=Matrix.Translation(-pivot.location) @ basis
        gf_arms.append(pivot)
    for pivot in (hl,hr,bl,br,*hero_legs,*bro_legs,*gf_arms,*gf_legs):
        pivot.rotation_euler=(0,0,0); pivot.keyframe_insert(data_path='rotation_euler',frame=1)
    def pose(pivot,seconds,angles):
        pivot.rotation_euler=tuple(math.radians(a) for a in angles)
        pivot.keyframe_insert(data_path='rotation_euler',frame=at(seconds))
    # Brother points toward the house, then performs a double-bicep flex.
    for sec,angle in ((1.9,0),(2.3,105),(3.8,105),(4.0,0)): pose(bl,sec,(angle,0,0))
    for pivot,direction in ((bl,1),(br,-1)):
        for sec,angle in ((12.9,0),(13.2,115),(20.8,115),(21.0,0)):
            pose(pivot,sec,(0,direction*angle,0))
    # Sine sampled at quarter-cycles: hips alternate and arms counter-swing.
    def walk(legs,arms,t0,t1):
        span=t1-t0; steps=max(2,round(span*4))
        for i in range(steps+1):
            sec=t0+span*i/steps; phase=math.sin(i*math.pi/2)
            if i in (0,steps): phase=0
            for j,pivot in enumerate(legs): pose(pivot,sec,((1 if j==0 else -1)*28*phase,0,0))
            for j,pivot in enumerate(arms): pose(pivot,sec,((-1 if j==0 else 1)*22*phase,0,0))
    walk(hero_legs,(hl,hr),22,24)
    walk(gf_legs,gf_arms,28,31)
    for sec,angle in ((24,0),(24.35,85),(25.5,85),(26,0)): pose(hr,sec,(angle,0,0))
    for sec,angle in ((31.9,0),(32.2,95),(32.55,95),(33.1,0)): pose(gf_legs[1],sec,(angle,0,0))
    # Only the cap's four exact objects spin; Brother R6 Head and face stay put.
    cap=world.group('Cap only spin'); cap.parent=bro['head_group']; cap.location=(0,0,0)
    for prefix in ('Brown cap dome','Red curved cap brim','DONKEY curved cap lettering','Red cap button'):
        obj=next(o for o in bro['head_group'].children if o.name.startswith(prefix))
        obj.parent=cap
    for frame,angle in ((1,0),(at(18.5),0),(at(21),2*math.pi),(total_frames,2*math.pi)):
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
    for frame,position in ((at(22),(-1.9,sidewalk+.8,hero_z)),(at(24),(-1.4,sidewalk+2.2,hero_z)),
                           (at(26),(-1.4,sidewalk+2.2,hero_z))):
        hero['root'].location=position; hero['root'].keyframe_insert(data_path='location',frame=frame)
    for curve in hero['root'].animation_data.action.fcurves:
        for key in curve.keyframe_points:
            if key.co.x==at(22): key.interpolation='LINEAR'
    # Turn and lean actors as a unit so the baked head and hair stay together.
    for i,hr,br,ht,bt in ((1,0,0,0,0),(3,math.pi/2,-math.pi/2,.08,-.10),
            (4,0,0,0,0),(5,.55,-.45,-.08,-.08),(6,0,0,0,0),
            (8,1.89,0,0,0),(9,0,0,0,0),(11,0,0,-.10,.06),
            (12,math.pi/4,0,0,0),(13,0,0,.12,.04),(14,0,0,0,0),
            (18,0,0,.16,.12),(19,0,0,0,0),(20,0,0,.12,-.10)):
        for actor,z,tilt in ((hero,hr,ht),(bro,br,bt)):
            actor['root'].rotation_euler=(tilt,0,z); actor['root'].keyframe_insert(data_path='rotation_euler',frame=start(i))
    constant(hero['root']); constant(bro['root'])
    for i,tilt in ((1,0),(3,-.14),(4,0),(5,.12),(6,0),(11,.12),(13,-.10),(14,0),(18,.16),(19,0),(20,-.16)):
        bro['head_group'].rotation_euler.y=tilt; bro['head_group'].keyframe_insert(data_path='rotation_euler',frame=start(i))
    constant(bro['head_group'])
    # GF stays at the door until 28 seconds, then descends the steps.
    gf_z=gf['root'].location.z
    for frame,position in ((1,(0,gf_start,gf_z+.18)),(at(28),(0,gf_start,gf_z+.18)),
                           (at(31),(0,gf_finish,gf_z)),(start(19),(1.15,sidewalk+3,gf_z)),
                           (start(20),(2.05,sidewalk+1.4,gf_z))):
        gf['root'].location=position; gf['root'].keyframe_insert(data_path='location',frame=frame)
    constant(gf['root'])
    for curve in gf['root'].animation_data.action.fcurves:
        for key in curve.keyframe_points:
            if key.co.x==at(28): key.interpolation='LINEAR'
    for i,position,rotation in ((1,(1.25,gf_finish,.06),0),(19,(-.45,sidewalk+2.65,.06),math.pi),
                                (20,(3.0,sidewalk+1.35,.06),0)):
        sign.location=position; sign.rotation_euler.z=rotation
        sign.keyframe_insert(data_path='location',frame=start(i)); sign.keyframe_insert(data_path='rotation_euler',frame=start(i))
    constant(sign)
    bag_parts=[o for o in gf['root'].children if o.name in ('Cream canvas tote','Curved shoulder strap','Tote inner')]
    bag_pivot=world.group('Tote swing'); bag_pivot.parent=gf['root']; bag_pivot.location=(.5,0,3.3)
    for obj in bag_parts: obj.parent=bag_pivot; obj.location=(-.5,0,-3.3)
    for frame,angle in ((1,0),(at(28),0),(at(28.5),math.radians(30)),(at(29.2),math.radians(-30)),(at(30),math.radians(30)),(at(31),0)):
        bag_pivot.rotation_euler.y=angle; bag_pivot.keyframe_insert(data_path='rotation_euler',frame=frame)
    # Remove off-camera players from solo closeups, including their face arcs.
    for actor,hidden_shots in ((hero,{2,3,7,10,14,15,16}),
                               (bro,{8,11,12,13,14,15,16,17})):
        for obj in actor['root'].children_recursive:
            if obj.type!='MESH': continue
            curve=None
            if obj.animation_data and obj.animation_data.action:
                curve=next((c for c in obj.animation_data.action.fcurves if c.data_path=='hide_render'),None)
            baseline=[bool(round(curve.evaluate(start(i)))) if curve else obj.hide_render for i in range(1,21)]
            for i,original in enumerate(baseline,1):
                obj.hide_render=original or i in hidden_shots
                obj.keyframe_insert(data_path='hide_render',frame=start(i))
            constant(obj)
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
        ((1.5,sidewalk+1.1,1.68),(-1.9,sidewalk,1.35),32),
        ((-6.5,-13.0,1.1),(0,house_y-3,4.0),26),
        ((2.6,sidewalk-4.5,1.1),(0,sidewalk,1.32),38),
        ((1.4,sidewalk-5.1,1.65),(-1.9,sidewalk+.8,1.27),36),
        ((-.2,sidewalk-3.4,1.70),(-1.4,sidewalk+2.0,1.35),27),
        ((-4.4,sidewalk-6.0,1.00),(-1.9,sidewalk+.8,1.30),40),
        ((-1.6,gf_start-4.8,1.8),(0,gf_mid,1.2),35),
        ((0,gf_mid-4.4,1.8),(0,gf_mid,1.25),40),
        ((.65,gf_finish-7.3,1.8),(.65,gf_finish,1.2),34),
        ((-4.4,sidewalk-4.0,3.6),(-1.9,sidewalk,1.2),38),
        ((2.8,sidewalk-4.5,3.6),(0,sidewalk,1.2),37),
        ((2.6,sidewalk-5.4,1.7),(-.3,sidewalk+.15,1.35),32),
        ((.6,sidewalk-11,1.65),(.8,sidewalk+1,1.35),26),
    )
    for index,(position,target,lens) in enumerate(cameras,1):
        frame=start(index); cam.location=position
        if index in (1,6,9):
            hp,bp=poses[index]; target=((hp[0]+bp[0])/2,(hp[1]+bp[1])/2,1.35)
        focus.location=(target[0],target[1],1.35); cam.data.lens=lens
        cam.keyframe_insert(data_path='location',frame=frame); focus.keyframe_insert(data_path='location',frame=frame)
        cam.data.keyframe_insert(data_path='lens',frame=frame)
    constant(cam); constant(focus); constant(cam.data)
    output=Path(opts.out_dir); output.mkdir(parents=True,exist_ok=True)
    for frame in selected:
        scene.frame_set(frame); scene.render.filepath=str(output/f'{frame:06d}.png'); bpy.ops.render.render(write_still=True)


if __name__=='__main__': main()
