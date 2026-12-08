"""Clean suburban ground, street, lighting and shared scale helpers."""
import math
import random
import tempfile
from pathlib import Path

import bpy
from mathutils import Vector
from PIL import Image, ImageDraw

# Recomputed from actual Hero mesh vertices by lock_hero_scale before scene assembly.
HERO_H = 1.9
HOUSE_SCALE = 1.35 * HERO_H / 2.35
TREE_SCALE = 3.0 * HERO_H / 9.5


def lock_hero_scale(hero_root):
    """Measure the exact unposed, grounded Hero vertex bounds in Blender units."""
    global HERO_H, HOUSE_SCALE, TREE_SCALE
    bpy.context.view_layer.update()
    # Viewport-hidden expression decals are excluded from dependency-graph
    # evaluation, so their matrix_world can still be an untransformed identity.
    # They are not visible and must not be used to measure the rendered Hero.
    vertices = [(obj.matrix_world @ v.co).z
                for obj in hero_root.children_recursive
                if obj.type == 'MESH' and not obj.hide_viewport
                for v in obj.data.vertices]
    if not vertices:
        raise ValueError('Hero contains no mesh vertices')
    lo, hi = min(vertices), max(vertices)
    if abs(lo) > 1e-5:
        raise ValueError(f'Hero is not grounded: minimum z={lo}')
    HERO_H = hi - lo
    HOUSE_SCALE = 1.35 * HERO_H / 2.35
    TREE_SCALE = 3.0 * HERO_H / 9.5
    print(f'HERO_H={HERO_H:.9f} HOUSE_SCALE={HOUSE_SCALE:.9f} TREE_SCALE={TREE_SCALE:.9f}')
    return HERO_H


def rgb(hexcode):
    out=[]
    for i in (1,3,5):
        x=int(hexcode[i:i+2],16)/255
        out.append(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4)
    return (*out,1.0)


def material(name, color, roughness=.8):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    c=rgb(color) if isinstance(color,str) else (*color[:3],1)
    m.diffuse_color=c
    b=m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=c
    b.inputs['Roughness'].default_value=roughness
    return m


def image_material(name, image, roughness=.8, tint=(1,1,1), repeat=(1,1,1), use_uv=False):
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'texture.png'
        image.save(path)
        data=bpy.data.images.load(str(path),check_existing=False)
        data.name=name+' image'
        data.pack()
    m=material(name,(*tint,1),roughness)
    nodes=m.node_tree.nodes; links=m.node_tree.links
    tex=nodes.new('ShaderNodeTexImage'); tex.image=data; tex.extension='REPEAT'
    coord=nodes.new('ShaderNodeTexCoord')
    mapping=nodes.new('ShaderNodeVectorMath'); mapping.operation='MULTIPLY'
    mapping.inputs[1].default_value=repeat
    links.new(coord.outputs['UV' if use_uv else 'Generated'],mapping.inputs[0])
    links.new(mapping.outputs['Vector'],tex.inputs['Vector'])
    multiply=nodes.new('ShaderNodeMixRGB'); multiply.blend_type='MULTIPLY'; multiply.inputs[0].default_value=1
    multiply.inputs[2].default_value=(*tint,1)
    links.new(tex.outputs['Color'],multiply.inputs[1])
    links.new(multiply.outputs['Color'],nodes.get('Principled BSDF').inputs['Base Color'])
    return m


def group(name, location=(0,0,0), rotation=0, scale=1):
    obj=bpy.data.objects.new(name,None); bpy.context.collection.objects.link(obj)
    obj.location=location; obj.rotation_euler.z=rotation; obj.scale=(scale,scale,scale)
    return obj


def box(name, center, size, mat, parent=None, bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj=bpy.context.object; obj.name=name
    obj.scale=size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    if parent is not None: obj.parent=parent
    if bevel:
        mod=obj.modifiers.new('Clean beveled edges','BEVEL'); mod.width=bevel; mod.segments=2
    return obj


def ground_textures():
    grass=Image.new('RGB',(256,256),'#3a8f38'); d=ImageDraw.Draw(grass); rng=random.Random(117)
    for _ in range(4200):
        x=rng.randrange(256); y=rng.randrange(256); size=rng.choice((1,1,2,3))
        d.rectangle((x,y,x+size,y+size),fill=rng.choice(('#2f7d2e','#469e42','#3a8f38','#3a8f38')))
    road=Image.new('RGB',(256,256),'#2c2f34'); d=ImageDraw.Draw(road); rng=random.Random(228)
    for _ in range(5000):
        x=rng.randrange(256); y=rng.randrange(256); d.point((x,y),fill=rng.choice(('#35383d','#26292e','#303339')))
    return grass,road


def _sky_scenery(style):
    """Simple distant silhouette geometry, cloud puffs and emissive stars."""
    rng=random.Random(20261208)
    if style == 'day':
        pine=material('Distant pine silhouette','#153e2f',.95)
        for i in range(43):
            x=(i-21)*3.2; y=55+rng.uniform(-2,3); ht=rng.uniform(7,13)
            bpy.ops.mesh.primitive_cone_add(vertices=5,radius1=rng.uniform(2.2,3.4),radius2=0,depth=ht,location=(x,y,ht/2))
            obj=bpy.context.object; obj.name='Distant pine silhouette'; obj.data.materials.append(pine)
        cloud=material('Soft white cloud puffs','#f8fbff',.9)
        bsdf=cloud.node_tree.nodes.get('Principled BSDF'); bsdf.inputs['Emission Color'].default_value=rgb('#eaf5ff'); bsdf.inputs['Emission Strength'].default_value=.3
        for cx,cz in ((-35,34),(-12,43),(17,36),(45,46)):
            for i in range(7):
                bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,radius=1,location=(cx+(i-3)*2.8,67,cz+rng.uniform(-1,1)))
                obj=bpy.context.object; obj.name='Soft cloud puff'; obj.scale=(3.1,1.1,rng.uniform(1.3,2.5)); obj.data.materials.append(cloud)
    elif style == 'spooky_dusk':
        star=material('Bright twilight stars','#fffbe2',.4)
        bsdf=star.node_tree.nodes.get('Principled BSDF'); bsdf.inputs['Emission Color'].default_value=rgb('#fff4c5'); bsdf.inputs['Emission Strength'].default_value=5
        for i in range(95):
            x=rng.uniform(-90,90); z=rng.uniform(13,76); y=rng.uniform(72,85); r=rng.uniform(.15,.38)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=r,location=(x,y,z))
            obj=bpy.context.object; obj.name='Chunky bright star'; obj.data.materials.append(star)


def _street_props(road_y,road_width,walk_width):
    """Blocky streetlamps, yard fences, and a parked toy sedan."""
    metal=material('Streetlamp dark metal','#252a30',.58)
    lamp=material('Streetlamp warm glowing #ffe082','#ffe082',.35)
    shader=lamp.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Emission Color'].default_value=rgb('#ffe082'); shader.inputs['Emission Strength'].default_value=3.0
    y=road_y+road_width/2+walk_width*.20
    for x in range(-42,43,14):
        box('Lamp pedestal',(x,y,.13),(.32,.32,.26),metal)
        box('Lamp post',(x,y,2.0),(.14,.14,3.75),metal)
        box('Lamp overhanging arm',(x,y-.38,3.86),(.15,.85,.15),metal)
        box('Lamp head casing',(x,y-.75,3.86),(.62,.43,.24),metal)
        box('Warm luminous lamp',(x,y-.75,3.72),(.48,.32,.12),lamp)
        data=bpy.data.lights.new('Streetlamp warm point','POINT'); data.energy=180; data.color=(1,.72,.36); data.shadow_soft_size=.5
        obj=bpy.data.objects.new('Streetlamp warm point',data); bpy.context.collection.objects.link(obj); obj.location=(x,y-.75,3.55)
    fence=material('Picket fence white','#eeeae1',.8)
    for x in (-33,-11,11,33):
        for yy in (3.7,7.7,11.7,15.7):
            for z in (.42,.86): box('Picket fence rail',(x,yy,z),(.11,3.8,.09),fence)
            for i in range(8): box('White fence picket',(x,yy-1.75+i*.5,.67),(.12,.11,1.30),fence)
    body=material('Sedan cobalt body','#3275a3',.45); glass=material('Sedan blue glass','#8db7c7',.27)
    tire=material('Sedan tires','#202127',.9); trim=material('Sedan chrome','#d9dde0',.35)
    x=12; y=road_y+road_width/2-1.0
    box('Blocky sedan lower body',(x,y,.55),(4.0,1.75,.65),body,bevel=.06)
    box('Blocky sedan cabin',(x-.15,y,1.12),(2.15,1.60,.65),glass,bevel=.03)
    box('Sedan roof',(x-.15,y,1.47),(2.3,1.66,.12),body)
    box('Sedan front bumper',(x+2.03,y,.37),(.12,1.72,.16),trim)
    for dx in (-1.25,1.25):
        for dy in (-.89,.89):
            bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=.35,depth=.20,location=(x+dx,y+dy,.35),rotation=(math.pi/2,0,0))
            wheel=bpy.context.object; wheel.name='Sedan wheel'; wheel.data.materials.append(tire)


def build_suburban_world(style='day'):
    if style not in ('day','sunset','night','spooky_dusk'):
        raise ValueError(f'Unknown sky preset: {style}')
    presets={
        'day':('#4db8ff','#1b75d0',3.0,(1.0,.97,.91),1.25),
        'sunset':('#ffca9c','#8c7ab1',1.7,(1.0,.65,.39),.55),
        'night':('#273d63','#0a1028',.35,(.48,.60,1.0),.25),
        'spooky_dusk':('#1b2345','#0c1024',1.0,(1.0,.73,.49),.76),
    }
    horizon,zenith,sun_power,sun_color,world_power=presets[style]
    world=bpy.data.worlds.new('Suburban Sky '+style); bpy.context.scene.world=world; world.use_nodes=True
    n=world.node_tree.nodes; l=world.node_tree.links
    coord=n.new('ShaderNodeTexCoord'); sep=n.new('ShaderNodeSeparateXYZ')
    mapper=n.new('ShaderNodeMapRange'); mapper.inputs['From Min'].default_value=-.04; mapper.inputs['From Max'].default_value=1
    ramp=n.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position=0; ramp.color_ramp.elements[0].color=rgb(horizon)
    ramp.color_ramp.elements[1].position=1; ramp.color_ramp.elements[1].color=rgb(zenith)
    bg=n.get('Background'); bg.inputs['Strength'].default_value=world_power
    l.new(coord.outputs['Normal'],sep.inputs[0]); l.new(sep.outputs['Z'],mapper.inputs['Value'])
    l.new(mapper.outputs['Result'],ramp.inputs['Fac']); l.new(ramp.outputs['Color'],bg.inputs['Color'])
    bpy.ops.object.light_add(type='SUN', location=(0,0,20))
    sun=bpy.context.object; sun.name='Daylight Sun'; sun.data.energy=sun_power; sun.data.color=sun_color
    sun.data.angle=math.radians(2); sun.rotation_euler=(math.radians(25),math.radians(-30),math.radians(-28))
    bpy.ops.object.light_add(type='AREA',location=(-10,-14,18))
    fill=bpy.context.object; fill.name='Soft Cool Fill'; fill.data.energy=1100 if style in ('night','spooky_dusk') else 1800; fill.data.color=(.78,.87,1); fill.data.size=20
    fill.rotation_euler=(Vector((0,0,1))-fill.location).to_track_quat('-Z','Y').to_euler()
    if style == 'spooky_dusk':
        bpy.context.scene.view_settings.view_transform = 'AgX'
        bpy.context.scene.view_settings.look = 'AgX - Medium High Contrast'
        # Gentle warm key and rim on the camera-side sidewalk.
        for label,position,target,energy,size,color in (
            ('Warm character key',(-4,-14,7),(0,-9,1),850,7,(1,.72,.48)),
            ('Warm character rim',(4,-4,6),(0,-9,1),1100,5,(1,.53,.25))):
            bpy.ops.object.light_add(type='AREA',location=position)
            lamp=bpy.context.object; lamp.name=label; lamp.data.energy=energy; lamp.data.size=size; lamp.data.color=color
            lamp.rotation_euler=(Vector(target)-lamp.location).to_track_quat('-Z','Y').to_euler()
    _sky_scenery(style)
    grass,asphalt=ground_textures()
    grass_mat=image_material('Grass tiled #3a8f38',grass,.88,repeat=(60,60,1))
    road_mat=image_material('Asphalt tiled #2c2f34',asphalt,.92,repeat=(35,3,1))
    pavement=material('Warm concrete #c7cacd','#c7cacd',.87)
    curb=material('Curb #aeb2b6','#aeb2b6',.88)
    seam=material('Concrete seams','#a0a5a8',.9)
    yellow=material('Center stripe #f2c94c','#f2c94c',.85)
    white=material('White road edge','#eeeeea',.9)
    bpy.ops.mesh.primitive_plane_add(size=120*HERO_H, location=(0,0,0))
    bpy.context.object.name='Lush Grass Ground'; bpy.context.object.data.materials.append(grass_mat)
    road_y=-3*HERO_H; road_width=3.8*HERO_H; walk_width=1.3*HERO_H
    box('Asphalt Road',(0,road_y,.0075),(120*HERO_H,road_width,.015),road_mat)
    for side in (-1,1):
        center=road_y+side*(road_width/2+walk_width/2)
        box('Sidewalk',(0,center,.03),(120*HERO_H,walk_width,.06),pavement)
        edge=road_y+side*road_width/2
        box('Curved Curb',(0,edge+side*.045*HERO_H,.042),(120*HERO_H,.09*HERO_H,.084),curb,bevel=.018)
        box('White edge line',(0,edge-side*.10*HERO_H,.017),(120*HERO_H,.055*HERO_H,.003),white)
        for i in range(-50,51):
            box('Sidewalk seam',(i*2*HERO_H,center,.0606),(.018*HERO_H,walk_width,.0012),seam)
    for i in range(-30,31):
        box('Yellow dashed stripe',(i*3*HERO_H,road_y,.017),(1.35*HERO_H,.085*HERO_H,.003),yellow)
    _street_props(road_y,road_width,walk_width)
    # Main entrance of the house is at x=-0.3 source units; house root is y=6H.
    house_y=6*HERO_H
    porch_front=house_y-5.2*HOUSE_SCALE
    walk_end=road_y+road_width/2+walk_width
    length=porch_front-walk_end
    if length > 0:
        box('Straight entrance walkway',(-.30*HOUSE_SCALE,(walk_end+porch_front)/2,.019),(1.5*HERO_H,length,.038),pavement)
    return {'road_y':road_y,'road_width':road_width,'sidewalk_width':walk_width,
            'near_sidewalk_y':road_y-(road_width/2+walk_width/2),'house_y':house_y}
