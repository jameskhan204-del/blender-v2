"""Stone-and-timber village house, built in the reference's Three.js coordinates."""
import math
import random
from PIL import Image, ImageDraw
import bpy
import world_base as wb
from structures.house_craftsman import _box, _group, _gable
from structures.house_colonial import _image_plane


def _cobble():
    im=Image.new('RGB',(512,512),'#504b46'); d=ImageDraw.Draw(im); rng=random.Random(17)
    tones=['#8f8780','#7e766f','#9c948c','#726a63','#877f78','#a39b92']
    for row in range(10):
        x=-20+(row%2)*28; y=row*52
        while x<530:
            w=44+rng.random()*38; h=42+rng.random()*8
            d.rounded_rectangle((x+3,y+3,x+w-3,y+h-1),radius=10,fill=rng.choice(tones),outline='#aaa39c',width=1)
            x+=w
    for _ in range(1400):
        x=rng.randrange(512); y=rng.randrange(512)
        d.rectangle((x,y,x+2,y+2),fill=rng.choice(('#817b74','#8a837d','#77716a')))
    return im


def _roof_planks():
    im=Image.new('RGB',(512,512),'#684732'); d=ImageDraw.Draw(im)
    colors=['#6f4b35','#63432e','#76513a','#5d3e2b']
    for row in range(16):
        y=row*32; d.rectangle((0,y,511,y+28),fill=colors[row%4]); d.rectangle((0,y+29,511,y+31),fill='#3b2619')
        x=(row*137)%440+36; d.rectangle((x,y,x+2,y+28),fill='#3b2619')
        for dy in (9,19): d.line((0,y+dy,511,y+dy),fill='#583923',width=2)
    return im


def _timber():
    im=Image.new('RGB',(256,256),'#482e1c'); d=ImageDraw.Draw(im)
    for y in range(0,256,8): d.rectangle((0,y,255,y+3),fill='#4d3220' if y%16==0 else '#402718')
    return im


def _window():
    im=Image.new('RGB',(256,320)); px=im.load()
    for y in range(320):
        for x in range(256):
            t=min(1,max(0,(math.hypot(x-128,y-160)-20)/160))
            a,b,u=((255,247,122),(247,223,62),t/.65) if t<.65 else ((247,223,62),(217,181,38),(t-.65)/.35)
            px[x,y]=tuple(round(a[i]*(1-u)+b[i]*u) for i in range(3))
    d=ImageDraw.Draw(im)
    for r in ((0,0,255,11),(0,308,255,319),(0,0,11,319),(244,0,255,319),
              (82,0,91,319),(164,0,173,319),(0,76,255,85),(0,154,255,163),(0,232,255,241)):
        d.rectangle(r,fill='#301d11')
    return im


def _door():
    im=Image.new('RGB',(256,384),'#523420'); d=ImageDraw.Draw(im)
    for x in range(0,256,52):
        d.rectangle((x,0,x+47,383),fill='#5a3a24' if x%104==0 else '#4a2f1d')
        d.rectangle((x+48,0,x+51,383),fill='#2b1a0e')
    for y in (68,292): d.rectangle((0,y,255,y+19),fill='#24262b')
    d.ellipse((200,192,224,216),fill='#b09858')
    return im


def _emit(mat,strength):
    n=mat.node_tree.nodes; l=mat.node_tree.links
    mix=next(node for node in n if node.bl_idname=='ShaderNodeMixRGB')
    shader=n.get('Principled BSDF')
    l.new(mix.outputs['Color'],shader.inputs['Emission Color']); shader.inputs['Emission Strength'].default_value=strength


def build_house_village(location=(0,0,0),rot_z=0.0,name='HouseVillage'):
    scale=1.35*wb.HERO_H/2.52; root=wb.group(name,location,rot_z,scale)
    cobble=wb.image_material(name+' cobble',_cobble(),.90,repeat=(3,1.5,1),use_uv=True)
    side=wb.image_material(name+' side cobble',_cobble(),.90,repeat=(2,1.5,1),use_uv=True)
    timber=wb.image_material(name+' dark timber',_timber(),.78,use_uv=True)
    planks=wb.image_material(name+' roof planks',_roof_planks(),.76,repeat=(3,1.2,1),use_uv=True)
    stone=wb.image_material(name+' stone trim',_cobble(),.88,tint=(.5,.49,.48),repeat=(4,.5,1),use_uv=True)
    frame=wb.material(name+' dark window frame','#331f12',.75)
    glow=wb.image_material(name+' warm glowing 3x4 windows',_window(),.25,use_uv=True); _emit(glow,.95)
    lantern=wb.material(name+' lantern glass','#fff05a',.2)
    bsdf=lantern.node_tree.nodes.get('Principled BSDF'); bsdf.inputs['Emission Color'].default_value=wb.rgb('#ffd226'); bsdf.inputs['Emission Strength'].default_value=1.8
    iron=wb.material(name+' lantern iron','#26282e',.45); iron.node_tree.nodes.get('Principled BSDF').inputs['Metallic'].default_value=.55
    door=wb.image_material(name+' rustic door',_door(),.78,use_uv=True)
    def box(title,w,h,d,mat,x,y,z,parent=None,top=None):
        obj=_box(root if parent is None else parent,title,w,h,d,mat,x,y,z)
        if top is not None:
            obj.data.materials.append(top)
            for p in obj.data.polygons:
                if p.normal.z>.5: p.material_index=1
        return obj
    W,D,H=10.6,6.4,3.85
    box('Cobblestone walls',W-.16,H,D-.16,cobble,0,H/2,0)
    _gable(root,'Cobblestone gable walls','x',0,0,H-.02,D-.16,W-.22,3.18,side)
    box('Grounded timber foundation sill',W+.24,.36,D+.24,timber,0,.18,0)
    for z in (-D/2,D/2):
        box('Front back lower rail',W+.12,.26,.24,timber,0,.86,z)
        box('Front back eave beam',W+.16,.28,.26,timber,0,H-.14,z)
    for x in (-W/2,W/2):
        box('Side lower rail',.24,.26,D+.12,timber,x,.86,0)
        box('Side eave beam',.26,.28,D+.16,timber,x,H-.14,0)
        for z in (-D/2,D/2): box('Corner timber post',.42,H,.42,timber,x,H/2,z)
    box('Front divider post',.42,H,.30,timber,.35,H/2,D/2)
    box('Back divider post',.42,H,.30,timber,0,H/2,-D/2)
    def window(x,y,z,w,h,rotation=0):
        g=_group('Village glowing window',root,(x,y,z),rotation)
        box('Window frame',w+.26,h+.26,.18,frame,0,0,0,parent=g)
        _image_plane(g,'Glowing window panes',w,h,0,0,.095,glow)
        box('Window ledge',w+.34,.12,.26,timber,0,-(h+.22)/2,.04,parent=g)
    for x,w,h in ((-3.55,1.32,1.48),(-1.55,1.32,1.48),(2.85,1.48,1.56)):
        window(x,2.02,D/2,w,h)
    for x in (-3.1,3.1): window(x,2.10,-D/2,1.36,1.48,math.pi)
    window(W/2,2.06,0,1.42,1.48,math.pi/2)
    back=_group('Rustic wooden back door',root,(0,1.58,-D/2-.10),math.pi)
    box('Rustic door frame',1.76,2.75,.24,frame,0,.07,-.08,parent=back)
    box('Rustic door leaf',1.46,2.52,.12,timber,0,0,0,parent=back)
    _image_plane(back,'Rustic door iron straps texture',1.46,2.52,0,0,.061,door)
    lg=_group('Hanging lantern',root,(.35,3.36,D/2+.28))
    box('Lantern bracket',.08,.08,.34,iron,0,.22,-.14,parent=lg)
    def cyl(title,r1,r2,h,y,mat):
        bpy.ops.mesh.primitive_cone_add(vertices=8,radius1=r1,radius2=r2,depth=h,location=(0,0,y))
        obj=bpy.context.object; obj.name=title; obj.parent=lg; obj.data.materials.append(mat)
    cyl('Lantern cap',.20,.14,.10,.14,iron)
    cyl('Lantern glowing glass',.12,.14,.26,0,lantern)
    cyl('Lantern bottom',0,.12,.12,-.18,iron)
    light=bpy.data.lights.new(name+' lantern light','POINT'); light.color=(1,.67,.22); light.energy=25
    obj=bpy.data.objects.new(name+' lantern light',light); bpy.context.collection.objects.link(obj); obj.parent=lg; obj.location=(0,-.18,-.05)
    roof_w=W+1.3; peak=7.05; eave=3.55; eavez=D/2+.92
    angle=math.atan2(peak-eave,eavez); total=math.hypot(peak-eave,eavez)
    for side_sign in (-1,1):
        group=_group('Stepped roof slope',root,(0,peak,0)); group.rotation_euler.x=side_sign*angle
        for idx,(start,length,lift,thick) in enumerate(((0,total*.48,.34,.24),(total*.45,total*.29,.19,.24),(total*.72,total*.30,.04,.24))):
            box('Plank roof tier',roof_w,thick,length,stone,0,lift,side_sign*(start+length/2),parent=group,top=planks)
            if idx<2: box('Roof step lip',roof_w+.04,.12,.08,timber,0,lift-.06,side_sign*(start+length),parent=group)
        box('Stone eave fascia',roof_w+.08,.26,.18,stone,0,.04,side_sign*(total+.04),parent=group)
        for x in (-roof_w/2-.02,roof_w/2+.02):
            box('Stone gable bargeboard',.16,.36,total+.15,stone,x,.16,side_sign*total/2,parent=group)
    box('Stone ridge beam',roof_w+.14,.34,.48,stone,0,peak+.36,0)
    print(f'Village HERO_H={wb.HERO_H:.9f}, scale={scale:.9f}, door={2.52*scale:.9f}')
    return root
