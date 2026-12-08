"""Reusable bright, cartoon comedy effects, in Blender coordinates."""
import math
import bpy
from PIL import Image, ImageDraw, ImageFont
import world_base as wb
from structures.house_colonial import _image_plane


def _glow(name,color,strength):
    material=wb.material(name,color,.4)
    shader=material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Emission Color'].default_value=wb.rgb(color)
    shader.inputs['Emission Strength'].default_value=strength
    return material


def build_smoke_poof(location=(0,0,0),scale=1.0,name='SmokePoof'):
    root=wb.group(name,location,scale=scale)
    cloud=wb.material(name+' white matte','#f7f9fc',1)
    gold=_glow(name+' yellow sparkles','#ffe047',.9)
    # 16 interlocking, staggered puffs form a broad 3-D burst silhouette.
    puffs=[(0,0,0,.78),(-.70,.1,.00,.69),(.70,.1,.00,.69),
           (-1.30,0,.05,.57),(1.30,0,.05,.57),
           (-.95,.1,.65,.64),(-.30,0,.78,.69),(.36,0,.80,.70),(.98,.1,.65,.64),
           (-.60,.1,-.65,.62),(.05,0,-.70,.65),(.70,.1,-.65,.62),
           (-1.42,.15,.60,.41),(1.42,.15,.60,.41),
           (-.58,.1,1.22,.46),(.57,.1,1.24,.46)]
    for x,y,z,r in puffs:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=r,location=(x,y,z))
        obj=bpy.context.object; obj.name='White cartoon smoke'; obj.parent=root; obj.data.materials.append(cloud)
        for poly in obj.data.polygons: poly.use_smooth=True
    for x,y,z in ((-1.95,-.15,1.15),(1.95,-.15,1.15),(-1.95,-.15,-.45),(1.95,-.15,-.45),
                  (-1.25,-.15,1.72),(1.25,-.15,1.72),(-.90,-.15,-1.18),(.90,-.15,-1.18)):
        obj=wb.box('Yellow sparkle',(x,y,z),(.15,.15,.15),gold,root); obj.rotation_euler.y=math.pi/4
    return root


def build_roast_rings(location=(0,0,0),name='RoastRings'):
    root=wb.group(name,location)
    cyan=_glow(name+' cyan','#7dfaff',3)
    white=_glow(name+' white','#f7ffff',3)
    # +Y points from the sidewalk toward the house; each ring is perpendicular to the ray.
    for i,(distance,radius) in enumerate(((.5,.14),(1.2,.24),(2.0,.38))):
        bpy.ops.mesh.primitive_torus_add(major_segments=48,minor_segments=8,major_radius=radius,minor_radius=.012,
                                        location=(0,distance,0),rotation=(math.pi/2,0,0))
        obj=bpy.context.object; obj.name='Roast soundwave ring'; obj.parent=root; obj.data.materials.append(cyan if i!=1 else white)
    return root


def build_wooden_sign(text='RENT:\n$5,000',location=(0,0,0),scale=1.0,name='RentSign'):
    root=wb.group(name,location,scale=scale)
    wood=wb.material(name+' wooden post','#80502e',.8)
    edge=wb.material(name+' wooden frame','#684128',.8)
    wb.box('Chunky wooden post',(0,.14,.65),(.16,.16,1.30),wood,root)
    wb.box('Wooden board frame',(0,0,1.43),(1.24,.13,.66),edge,root)
    im=Image.new('RGB',(512,256),'#fffefa'); d=ImageDraw.Draw(im)
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',88)
    lines=text.split('\n')
    for i,line in enumerate(lines):
        box=d.textbbox((0,0),line,font=font); w=box[2]-box[0]
        d.text(((512-w)/2,16+i*107),line,font=font,fill='#bd1824' if i==0 else '#131313')
    sign=wb.image_material(name+' upright sign text',im,.7,use_uv=True)
    _image_plane(root,'RENT sign text',1.14,.56,0,1.43,.071,sign)
    return root
