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
    """Seven small matte white puffs, to be animated for eight frames."""
    root=wb.group(name,location,scale=scale)
    cloud=wb.material(name+' white matte','#f7f9fc',1)
    offsets=((-2.1,0,.35),(-1.4,-.2,.45),(-.7,.15,.35),(0,0,.45),
             (.7,.15,.35),(1.4,-.2,.45),(2.1,0,.35))
    for x,y,z in offsets:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=.35,location=(x,y,z))
        puff=bpy.context.object; puff.name='White cartoon smoke'; puff.parent=root
        puff.data.materials.append(cloud)
        for poly in puff.data.polygons: poly.use_smooth=True
    return root


def build_cartoon_ghost(location=(0,0,0),name='Cartoon ghost'):
    """Simple rounded sheet with a scalloped hem and two black oval eyes."""
    root=wb.group(name,location)
    white=wb.material(name+' white matte','#f6f8fc',.9)
    black=wb.material(name+' black eyes','#141820',.85)
    verts=[]; faces=[]; count=16
    for row in range(3):
        for i in range(count):
            angle=math.tau*i/count
            x=.46*math.sin(angle); y=.29*math.cos(angle)
            if row==0: z=.12+(.11 if i%2 else 0)
            elif row==1: z=.9
            else: x*=.70; y*=.70; z=1.25
            verts.append((x,y,z))
    for row in range(2):
        for i in range(count):
            j=(i+1)%count
            faces.append((row*count+i,row*count+j,(row+1)*count+j,(row+1)*count+i))
    faces.append(tuple(2*count+i for i in range(count)))
    mesh=bpy.data.meshes.new(name+' sheet'); mesh.from_pydata(verts,[],faces); mesh.update()
    body=bpy.data.objects.new(name+' sheet',mesh); bpy.context.collection.objects.link(body)
    body.parent=root; body.data.materials.append(white)
    bevel=body.modifiers.new('Soft cartoon edges','BEVEL'); bevel.width=.075; bevel.segments=3
    for x in (-.17,.17):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=1,location=(x,-.28,.87))
        eye=bpy.context.object; eye.name='Ghost oval eye'; eye.parent=root; eye.scale=(.065,.035,.105)
        eye.data.materials.append(black)
        for poly in eye.data.polygons: poly.use_smooth=True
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
