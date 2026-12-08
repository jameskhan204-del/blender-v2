"""Classic studded Roblox house, mapped from Three.js to Blender."""
import math
from PIL import Image, ImageDraw
import world_base as wb
from structures.house_craftsman import _box, _group, _gable


def _stud_texture(base,ring):
    image=Image.new('RGB',(64,64),base); d=ImageDraw.Draw(image)
    d.rectangle((1,1,62,62),outline=ring,width=1)
    d.ellipse((14,16,50,52),fill=ring)
    d.ellipse((16,15,48,47),fill=base)
    d.arc((18,17,46,45),start=198,end=342,fill='#ffffff',width=2)
    return image


def build_house_classic_roblox(location=(0,0,0),rot_z=0.0,include_baseplate=False,name='HouseClassicRoblox'):
    scale=1.35*wb.HERO_H/2.50
    root=wb.group(name,location,rot_z,scale)
    wall=wb.material(name+' beige wall','#c2b695',.62)
    red=wb.material(name+' roof red','#c8221d',.42)
    roof_top=wb.image_material(name+' red roof studs',_stud_texture('#c8221d','#9e1915'),.42,repeat=(1,18,1),use_uv=True)
    brown=wb.material(name+' wooden frame','#995a30',.58)
    brown_top=wb.image_material(name+' brown sill studs',_stud_texture('#995a30','#764321'),.58,repeat=(3,1,1),use_uv=True)
    blue=wb.image_material(name+' blue studded glass',_stud_texture('#7fb4eb','#6a9ed4'),.22,repeat=(3,4,1),use_uv=True)
    blue_bsdf=blue.node_tree.nodes.get('Principled BSDF'); blue_bsdf.inputs['Alpha'].default_value=.86; blue_bsdf.inputs['Metallic'].default_value=.08
    grey=wb.material(name+' staircase','#727478',.60)
    grey_top=wb.image_material(name+' grey stair studs',_stud_texture('#76787d','#5a5c60'),.60,repeat=(4,1,1),use_uv=True)
    cap=wb.material(name+' chimney cap','#8a827b',.65); flue=wb.material(name+' flue','#1b1c1f',.90)
    def box(title,w,h,d,mat,x,y,z,parent=None,top=None):
        obj=_box(root if parent is None else parent,title,w,h,d,mat,x,y,z)
        if top is not None:
            obj.data.materials.append(top)
            for poly in obj.data.polygons:
                if poly.normal.z>.5: poly.material_index=1
        return obj
    offset=.36 if include_baseplate else 0
    if include_baseplate:
        green=wb.material(name+' green baseplate edge','#2f8f44',.50)
        green_top=wb.image_material(name+' green baseplate studs',_stud_texture('#2f8f44','#226d33'),.48,repeat=(22,24,1),use_uv=True)
        box('Optional studded baseplate',13.2,.36,14.2,green,0,.18,.4,top=green_top)
    box('Classic beige walls',10.2,6.8,10.2,wall,0,offset+3.4,0)
    _gable(root,'Classic gable','z',0,0,offset+6.8-.02,10.2,10.2,4.18,wall)
    roof_z=11.65; peak=11.46-.36+offset; eave=7.06-.36+offset
    box('Studded ridge brick',.94,.56,roof_z,red,0,peak,0,top=roof_top)
    for i in range(1,12):
        t=i/11
        for side in (-1,1):
            box('Stepped studded roof brick',.76,.56,roof_z,red,side*t*(5.1+.82),peak-t*(peak-eave),0,top=roof_top)
    chim=_group('Classic chimney',root,(-3.25,offset,-1.65))
    box('Chimney shaft',1.85,5.8,1.85,wall,0,10-.36,0,parent=chim)
    box('Chimney cap',2.08,.38,2.08,cap,0,12.95-.36,0,parent=chim)
    box('Dark chimney flue',1.36,.08,1.36,flue,0,13.12-.36,0,parent=chim)
    def window(x,y,z,rotation=0):
        g=_group('Stepped arch window',root,(x,y-.36+offset,z),rotation)
        box('Studded brown sill',2.12,.32,.58,brown,0,-.82,.24,parent=g,top=brown_top)
        for xj in (-.82,.82): box('Brown jamb',.32,1.16,.36,brown,xj,-.08,.12,parent=g)
        for xj in (-.56,.56): box('Arch shoulder brick',.32,.36,.36,brown,xj,.62,.12,parent=g)
        box('Arch lintel',.86,.30,.36,brown,0,.90,.12,parent=g)
        box('Blue glass bottom',1.34,1.16,.12,blue,0,-.08,.04,parent=g)
        box('Blue glass top',.82,.36,.12,blue,0,.62,.04,parent=g)
    for x,y in ((-2.35,5.25),(2.35,5.25),(-2.35,2.20)): window(x,y,5.1)
    for x,rot in ((5.1,math.pi/2),(-5.1,-math.pi/2)):
        for y in (5.25,2.20): window(x,y,0,rot)
    for x,y in ((-2.35,5.25),(2.35,5.25),(0,2.20)): window(x,y,-5.1,math.pi)
    entry=_group('Front stepped arch doorway',root,(2.35,offset,5.1))
    for x in (-.84,.84): box('Door jamb',.32,2.08,.36,brown,x,1.04,.12,parent=entry)
    for x in (-.58,.58): box('Door arch shoulder',.32,.36,.36,brown,x,2.22,.12,parent=entry)
    box('Door arch top',.88,.30,.36,brown,0,2.50,.12,parent=entry)
    box('Doorway glass lower',1.38,2.08,.12,blue,0,1.04,.04,parent=entry)
    box('Doorway glass upper',.84,.36,.12,blue,0,2.22,.04,parent=entry)
    for i in range(4):
        h=1.24-i*.31
        box('Studded grey stair',1.66,h,.56,grey,0,h/2,.34+i*.54,parent=entry,top=grey_top)
    print(f'Classic HERO_H={wb.HERO_H:.9f}, scale={scale:.9f}, door={2.5*scale:.9f}')
    return root
