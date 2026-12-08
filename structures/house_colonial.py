"""Grounded Colonial house, ported from the supplied Three.js reference.

Three.js (x,y,z) maps to Blender (x,-z,y); +Z facade faces Blender -Y.
"""
import math

import bpy
from mathutils import Vector
from PIL import Image, ImageDraw
import world_base as wb


def _map(p):
    return Vector((p[0],-p[2],p[1]))


def _window_texture(warm):
    im=Image.new('RGB',(256,340)); px=im.load()
    colors=((194,152,124),(173,134,108),(122,100,86)) if warm else ((159,168,178),(134,143,153),(99,106,114))
    for y in range(340):
        t=y/339
        if t<=.55: a,b,u=colors[0],colors[1],t/.55
        else: a,b,u=colors[1],colors[2],(t-.55)/.45
        col=tuple(round(a[i]*(1-u)+b[i]*u) for i in range(3))
        for x in range(256): px[x,y]=col
    overlay=Image.new('RGBA',(256,340),(0,0,0,0)); od=ImageDraw.Draw(overlay)
    od.polygon([(0,80),(130,0),(195,0),(0,140)],fill=(255,255,255,41))
    im=Image.alpha_composite(im.convert('RGBA'),overlay).convert('RGB'); d=ImageDraw.Draw(im)
    for box in ((0,0,255,17),(0,322,255,339),(0,0,17,339),(238,0,255,339),
                (120,0,135,339),(0,108,255,121),(0,218,255,231)):
        d.rectangle(box,fill='#eceef2')
    return im


def _shutter_texture():
    # Neutral tones are multiplied by shutter_color in the material.
    im=Image.new('RGB',(128,340),'#e8e8e8'); d=ImageDraw.Draw(im)
    d.rectangle((8,8,120,332),outline='#888888',width=4)
    for y in range(20,320,16):
        d.rectangle((14,y,113,y+5),fill='#ffffff')
        d.rectangle((14,y+6,113,y+9),fill='#777777')
    return im


def _chimney_texture():
    im=Image.new('RGB',(256,512),'#8b6d65'); d=ImageDraw.Draw(im)
    for y in range(0,512,16):
        d.rectangle((0,y,255,y+13),fill='#90726a' if y%32==0 else '#856760')
    return im


def _door_texture():
    im=Image.new('RGB',(256,440),'#242d36'); d=ImageDraw.Draw(im)
    for x in (36,136): d.rectangle((x,36,x+83,107),fill='#a8b8c8')
    for x in (36,136):
        for y,h in ((148,110),(286,114)):
            d.rectangle((x,y,x+84,y+h),outline='#151b21',width=6)
    d.ellipse((206,230,226,250),fill='#d4b468')
    return im


def _group(name,parent,position=(0,0,0),rotation=0):
    obj=bpy.data.objects.new(name,None); bpy.context.collection.objects.link(obj)
    obj.parent=parent; obj.location=_map(position); obj.rotation_euler.z=rotation
    return obj


def _box(parent,name,w,h,d,mat,x,y,z,rx=0):
    obj=wb.box(name,_map((x,y,z)),(w,d,h),mat,parent)
    obj.rotation_euler.x=rx
    return obj


def _image_plane(parent,name,w,h,x,y,z,material):
    # UV v=1 is image top, the same left-to-right orientation on every facade.
    verts=[(x-w/2,-z,y-h/2),(x+w/2,-z,y-h/2),(x+w/2,-z,y+h/2),(x-w/2,-z,y+h/2)]
    mesh=bpy.data.meshes.new(name); mesh.from_pydata(verts,[],[(0,1,2,3)]); mesh.update()
    obj=bpy.data.objects.new(name,mesh); bpy.context.collection.objects.link(obj); obj.parent=parent; mesh.materials.append(material)
    uv=mesh.uv_layers.new(name='UVMap')
    for loop,coord in zip(mesh.polygons[0].loop_indices,((0,0),(1,0),(1,1),(0,1))): uv.data[loop].uv=coord
    return obj


def _gable(parent,mat):
    # Prism along X, both gable ends rise 3.05 above the eaves.
    v=[(-6.6,.46+6.2-.02,-4.3),(-6.6,.46+6.2-.02,4.3),(-6.6,.46+6.2-.02+3.05,0),
       (6.6,.46+6.2-.02,-4.3),(6.6,.46+6.2-.02,4.3),(6.6,.46+6.2-.02+3.05,0)]
    mesh=bpy.data.meshes.new('Colonial gable mesh')
    mesh.from_pydata([_map(p) for p in v],[],[(0,2,1),(3,4,5),(0,1,4,3),(1,2,5,4),(2,0,3,5)]); mesh.update()
    obj=bpy.data.objects.new('Colonial gable triangles',mesh); bpy.context.collection.objects.link(obj); obj.parent=parent; mesh.materials.append(mat)


def build_house_colonial(location=(0,0,0),rot_z=0.0,wall_color=(.87,.87,.89),roof_color=(.20,.24,.27),shutter_color=(.11,.13,.16),name='HouseColonial'):
    scale=(1.35*wb.HERO_H)/2.42
    root=wb.group(name,location,rot_z,scale)
    wall=wb.material(name+' white walls',wall_color,.62)
    white=wb.material(name+' white trim','#eceef2',.50)
    concrete=wb.material(name+' concrete','#93969c',.85)
    slate=wb.material(name+' slate roof',roof_color,.72)
    fascia=wb.material(name+' dark fascia','#222930',.72)
    chimney=wb.image_material(name+' chimney brick',_chimney_texture(),.82,(1,1,1),(1,1,1),True)
    stone=wb.material(name+' chimney stone','#c2c5ca',.75)
    flue=wb.material(name+' dark flue','#18191c',.95)
    shutter=wb.image_material(name+' louvered shutters',_shutter_texture(),.65,shutter_color,(1,1,1),True)
    warm=wb.image_material(name+' warm six pane',_window_texture(True),.26,(1,1,1),(1,1,1),True)
    cool=wb.image_material(name+' cool six pane',_window_texture(False),.26,(1,1,1),(1,1,1),True)
    door=wb.image_material(name+' navy door',_door_texture(),.55,(1,1,1),(1,1,1),True)
    for mat in (warm,cool): mat.node_tree.nodes.get('Principled BSDF').inputs['Metallic'].default_value=.12
    def box(name,w,h,d,mat,x,y,z,rx=0,parent=None):
        return _box(root if parent is None else parent,name,w,h,d,mat,x,y,z,rx)
    # Concrete foundation starts precisely at z=0. No surrounding pedestal.
    box('Grounded concrete foundation',13.44,.46,8.84,concrete,0,.23,0)
    box('Two story colonial walls',13.2,6.2,8.6,wall,0,.46+3.1,0)
    _gable(root,wall)
    peak=.46+6.2+3.05; angle=math.atan2(3.05,4.3)
    slope=(4.3+.52)/math.cos(angle); length=13.2+.85
    for side in (-1,1):
        offset=side*(slope/2-.04)
        roof=box('Slate roof slope',length,.26,slope,fascia,0,peak+.06-offset*math.sin(side*angle),offset*math.cos(angle),side*angle)
        roof.data.materials.append(slate)
        for face in roof.data.polygons:
            if face.normal.z>.5: face.material_index=1
    box('Slate ridge cap',length+.02,.24,.36,slate,0,peak+.14,0)

    # Chimney is anchored to the left gable and all pieces are grounded or above ground.
    chim=_group('Exterior chimney',root,(-6.6,0,0))
    for title,w,h,d,mat,x,y in [
        ('Brick hearth base',1.55,1.85,2.25,chimney,-.55,.925),
        ('Brick shoulder ledge',1.38,.24,1.86,chimney,-.52,1.96),
        ('Tall brick shaft',1.18,8.65,1.44,chimney,-.46,6.25),
        ('Stone accent band',1.26,.12,1.52,stone,-.46,10.32),
        ('Brick chimney crown',1.30,.26,1.56,chimney,-.46,10.52),
        ('Dark chimney flue',.86,.06,1.08,flue,-.46,10.65)]:
        box(title,w,h,d,mat,x,y,0,parent=chim)

    def window(x,y,z,rotation=0,is_warm=False):
        g=_group('Colonial window assembly',root,(x,y,z),rotation)
        box('Colonial window backing',1.24,1.66,.10,white,0,0,.04,parent=g)
        _image_plane(g,'Six pane window',1.24,1.66,0,0,.091,warm if is_warm else cool)
        box('White window sill',1.34,.10,.18,white,0,-.84,.07,parent=g)
        for sx in (-.89,.89):
            box('Louvered shutter backing',.48,1.72,.08,fascia,sx,0,.04,parent=g)
            _image_plane(g,'Louvered shutter texture',.48,1.72,sx,0,.081,shutter)
    floor1=.46+1.65; floor2=.46+4.35
    for x,rotation in ((-6.6,-math.pi/2),(6.6,math.pi/2)):
        for z in (-2.55,2.55):
            for floor in (floor1,floor2):
                window(x,floor,z,rotation,(floor==floor2) if x<0 else ((floor==floor1)==(z>0)))
    for i,x in enumerate((-4.8,-2.4,0,2.4,4.8)):
        window(x,floor2,4.3,0,i%2==0)
        if x!=0: window(x,floor1,4.3,0,i%2==1)
        window(x,floor2,-4.3,math.pi,i%2==1)
        if x!=0: window(x,floor1,-4.3,math.pi,i%2==0)

    porch=_group('Front entry porch',root,(0,0,4.3))
    box('Concrete porch landing',3.35,.72,2.15,concrete,0,.36,1.08,parent=porch)
    for step in range(3):
        height=.56-step*.18
        box('Concrete front step',2.10,height,.36,concrete,0,height/2,2.30+step*.34,parent=porch)
    for x in (-1.42,1.42):
        bpy.ops.mesh.primitive_cone_add(vertices=16,radius1=.11,radius2=.10,depth=2.52,location=_map((x,1.98,1.92)))
        col=bpy.context.object; col.name='White colonial column'; col.parent=porch; col.data.materials.append(white)
        for poly in col.data.polygons: poly.use_smooth=True
        box('Column square base',.28,.14,.28,white,x,.78,1.92,parent=porch)
        box('Column square cap',.28,.14,.28,white,x,3.22,1.92,parent=porch)
    box('Sloped porch canopy',3.65,.20,2.50,slate,0,3.44,1.12,.16,parent=porch)
    # Underside follows canopy's rotation and local -Y offset.
    box('White canopy underside',3.52,.12,2.36,white,0,3.44-.14*math.cos(.16),1.12-.14*math.sin(.16),.16,parent=porch)
    box('White front door frame',1.56,2.58,.12,white,0,2.00,.04,parent=porch)
    box('Front door leaf',1.30,2.42,.14,fascia,0,1.94,.06,parent=porch)
    _image_plane(porch,'Front door detailed texture',1.30,2.42,0,1.94,.131,door)
    back=_group('Back door',root,(0,.46+1.20,-4.3),math.pi)
    box('White back door frame',1.48,2.48,.12,white,0,.04,.04,parent=back)
    box('Back door leaf',1.24,2.34,.14,fascia,0,0,.06,parent=back)
    _image_plane(back,'Back door detailed texture',1.24,2.34,0,0,.131,door)
    print(f'Colonial HERO_H={wb.HERO_H:.9f} HOUSE_SCALE={scale:.9f} door leaf={2.42*scale:.9f}')
    return root
