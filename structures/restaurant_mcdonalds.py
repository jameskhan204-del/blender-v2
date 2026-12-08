"""McDonald's restaurant: Three.js reference geometry in Blender coordinates."""
import math
from PIL import Image, ImageDraw
import bpy
import world_base as wb
from structures.house_craftsman import _box, _group
from structures.house_colonial import _image_plane


def _texture(kind):
    if kind=='slat':
        im=Image.new('RGB',(512,256),'#484b50'); d=ImageDraw.Draw(im)
        for y in range(0,256,16):
            d.rectangle((0,y,511,y+9),fill='#55585e'); d.rectangle((0,y+10,511,y+15),fill='#26282c')
    elif kind=='panel':
        im=Image.new('RGB',(512,256),'#363a3f'); d=ImageDraw.Draw(im)
        for x in range(0,512,36):
            d.rectangle((x,0,x+29,255),fill='#3e4248'); d.rectangle((x+30,0,x+35,255),fill='#1e2024')
    elif kind=='wood':
        im=Image.new('RGB',(256,256),'#5e3d24'); d=ImageDraw.Draw(im)
        for y in range(0,256,20):
            d.rectangle((0,y,255,y+16),fill='#694529' if y%40==0 else '#56361f'); d.rectangle((0,y+17,255,y+19),fill='#321e10')
    elif kind=='stone':
        im=Image.new('RGB',(256,128),'#343230'); d=ImageDraw.Draw(im); colors=['#595550','#484542','#68635d','#3e3b38']
        for row in range(6):
            for col in range(-1,6):
                x=col*46+(row%2)*24+2; y=row*22+2
                d.rectangle((x,y,x+41,y+17),fill=colors[(row*3+col+10)%4])
    else:
        im=Image.new('RGB',(512,160),'#1b1d22'); d=ImageDraw.Draw(im)
        for i,x in enumerate((16,180,344)):
            d.rectangle((x,16,x+149,143),fill='#d42024' if i==1 else '#262930')
            d.rectangle((x+14,28,x+99,41),fill='#f8c01a')
            for r in range(4): d.rectangle((x+14,54+r*20,x+133,61+r*20),fill='#eef0f4')
    return im


def _emissive_texture(mat,strength):
    n=mat.node_tree.nodes; links=mat.node_tree.links
    mix=next(node for node in n if node.bl_idname=='ShaderNodeMixRGB')
    shader=n.get('Principled BSDF'); links.new(mix.outputs['Color'],shader.inputs['Emission Color'])
    shader.inputs['Emission Strength'].default_value=strength


def build_restaurant_mcdonalds(location=(0,0,0),rot_z=0.0,name='McDonalds'):
    scale=1.35*wb.HERO_H/2.42; root=wb.group(name,location,rot_z,scale)
    def mat(label,color,rough=.7): return wb.material(name+' '+label,color,rough)
    white=mat('white wall','#e8eaee',.48); red=mat('red tower','#cc181c',.42)
    yellow=mat('golden arches','#fac014',.28); p=yellow.node_tree.nodes.get('Principled BSDF'); p.inputs['Emission Color'].default_value=wb.rgb('#3b2600'); p.inputs['Emission Strength'].default_value=.5
    slat=wb.image_material(name+' slatted roof',_texture('slat'),.62,repeat=(3,1,1),use_uv=True)
    panel=wb.image_material(name+' dark vertical panels',_texture('panel'),.58,repeat=(2,1,1),use_uv=True)
    wood=wb.image_material(name+' wood slats',_texture('wood'),.72,use_uv=True)
    stone=wb.image_material(name+' stacked stone',_texture('stone'),.88,use_uv=True)
    roof=mat('roof top','#383b40',.85); mullion=mat('mullions','#26282d',.45); silver=mat('silver door frame','#d0d5dd',.30)
    for m in (mullion,silver): m.node_tree.nodes.get('Principled BSDF').inputs['Metallic'].default_value=.45
    glass=mat('clear storefront glass','#dff2ff',.08)
    bsdf=glass.node_tree.nodes.get('Principled BSDF'); bsdf.inputs['Metallic'].default_value=.10
    nodes=glass.node_tree.nodes; links=glass.node_tree.links; out=nodes.get('Material Output'); transparent=nodes.new('ShaderNodeBsdfTransparent'); mix=nodes.new('ShaderNodeMixShader'); mix.inputs[0].default_value=.24
    links.new(transparent.outputs[0],mix.inputs[1]); links.new(bsdf.outputs[0],mix.inputs[2]); links.new(mix.outputs[0],out.inputs['Surface'])
    floor=mat('interior floor','#dcd8ce',.68); interior=mat('interior wall','#f4f1e8',.80)
    furniture=mat('wood furniture','#8b6240',.62); dark=mat('dark metal','#2a2d33',.45)
    menu=wb.image_material(name+' glowing three panel menu',_texture('menu'),.5,use_uv=True); _emissive_texture(menu,.45)
    def box(title,w,h,d,material,x,y,z,parent=None):
        return _box(root if parent is None else parent,title,w,h,d,material,x,y,z)
    box('Grounded base slab',16,.28,9,white,0,.14,0)
    box('Interior floor',15.4,.06,8.4,floor,0,.29,0)
    box('Interior back wall',15.8,3.2,.35,panel,0,1.8,-4.32)
    box('Interior left wall',.35,3.2,8.8,panel,-7.82,1.8,0)
    box('Dark ribbed right wall',.36,2.86,8.6,panel,7.82,1.74,0)
    box('Bright ceiling',15.6,.14,8.6,interior,0,3.25,0)
    # Pale inside surfaces, without changing the outside ribbed walls.
    box('Pale back interior finish',15.45,3.0,.025,interior,0,1.82,-4.13)
    box('Pale left interior finish',.025,3.0,8.4,interior,-7.63,1.82,0)
    for x,y,z,power in ((-4.2,2.9,1,65),(0,2.9,.5,75),(4.5,2.9,1,65)):
        data=bpy.data.lights.new(name+' warm interior light','POINT'); data.color=(1,.86,.68); data.energy=power; data.shadow_soft_size=.45
        obj=bpy.data.objects.new(name+' warm interior light',data); bpy.context.collection.objects.link(obj); obj.parent=root; obj.location=(x,-z,y)
    box('White canopy overhang',16.4,.44,9.4,white,0,3.44,.10)
    box('Slatted roof parapet',15.6,1.85,8.6,slat,0,4.58,-.05)
    box('Red tower',3.10,4.10,1,red,-.15,5.65,4.34)
    box('Red vertical entrance strip',.42,3.45,.42,red,1.19,1.92,4.62)
    def text(label,body,x,y,z,width,height,font_path):
        curve=bpy.data.curves.new(label,'FONT'); curve.body=body; curve.align_x='CENTER'; curve.align_y='CENTER'; curve.size=1; curve.extrude=.004
        if body == 'McCafé': curve.shear=.22
        if font_path:
            curve.font=bpy.data.fonts.load(font_path)
        obj=bpy.data.objects.new(label,curve); bpy.context.collection.objects.link(obj); obj.parent=root; obj.location=(x,-z,y); obj.rotation_euler.x=math.pi/2
        curve.materials.append(white); bpy.context.view_layer.update()
        if obj.dimensions.x: obj.scale.x=width/obj.dimensions.x
        if obj.dimensions.z: obj.scale.y=height/obj.dimensions.z
    text("McDonald's sign","McDonald's",-5.05,4.35,4.29,4.25,.68,'/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')
    text('McCafé italic sign','McCafé',-6.92,2.22,4.56,1.58,.36,'/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')
    for side in (-1,1):
        cv=bpy.data.curves.new('Sculpted golden arch','CURVE'); cv.dimensions='3D'; cv.resolution_u=24; cv.bevel_depth=.13; cv.bevel_resolution=4
        spline=cv.splines.new('POLY'); spline.points.add(28)
        for i,point in enumerate(spline.points):
            t=i/28; x=(1-t)**2*(side*.78)+2*(1-t)*t*(side*.44)
            y=(1-t)**2*(-.82)+2*(1-t)*t*1.88+t*t*(-.28)
            point.co=(x-.15,-4.88,y+6.08,1)
        obj=bpy.data.objects.new('Sculpted golden arch',cv); bpy.context.collection.objects.link(obj); obj.parent=root; cv.materials.append(yellow)
    box('McCafé wood corner',2.15,2.25,.36,wood,-6.92,2.12,4.36)
    box('McCafé stacked stone base',2.22,.85,.42,stone,-6.92,.56,4.38)
    def bay(start,end,panels):
        w=end-start; cx=(start+end)/2
        box('Storefront glass bay',w,2.86,.08,glass,cx,1.72,4.38)
        for y in (3.16,.34): box('Window horizontal mullion',w+.1,.14,.18,mullion,cx,y,4.4)
        for i in range(panels+1): box('Window vertical mullion',.14,2.88,.18,mullion,start+i*w/panels,1.74,4.4)
    bay(-5.82,-1.62,5); bay(1.56,7.62,4)
    box('Entrance header',3.22,.72,.42,white,-.10,2.94,4.42)
    for i,x in enumerate((-1.44,1.18)):
        if i==0: box('Entrance white column',.52,2.40,.40,white,x,1.85,4.42)
        box('Stone entrance column base',.56,.92,.46,stone,x,.48,4.44)
    box('Double glass doors',2.04,2.42,.06,glass,-.14,1.48,4.38)
    for x in (-1.12,-.14,.84): box('Silver vertical door frame',.09,2.48,.14,silver,x,1.48,4.4)
    for y in (.32,2.66): box('Silver horizontal door frame',2.06,.09,.14,silver,-.14,y,4.4)
    for x in (-.28,0):
        bpy.ops.mesh.primitive_cylinder_add(vertices=10,radius=.025,depth=.56,location=(x,-4.48,1.38)); obj=bpy.context.object; obj.name='Silver push handle'; obj.parent=root; obj.data.materials.append(silver)
    def table(x,z):
        g=_group('Dining table set',root,(x,.32,z))
        box('Wood dining table',1.15,.08,1.05,furniture,0,.82,0,parent=g)
        bpy.ops.mesh.primitive_cone_add(vertices=12,radius1=.12,radius2=.08,depth=.8,location=(0,0,.4)); obj=bpy.context.object; obj.name='Table pedestal'; obj.parent=g; obj.data.materials.append(dark)
        for cx in (-.78,.78):
            ch=_group('Wood chair',g,(cx,0,0))
            box('Chair seat',.46,.07,.46,furniture,0,.48,0,parent=ch)
            box('Chair high back',.07,.68,.44,furniture,-.20 if cx<0 else .20,.80,0,parent=ch)
            for lx in (-.18,.18):
                for lz in (-.18,.18): box('Chair leg',.05,.48,.05,furniture,lx,.24,lz,parent=ch)
    for x,z in ((-4.6,2.4),(-2.6,2.4),(-4.6,-.4),(5.4,2.4),(5.4,-.4)): table(x,z)
    box('Self-order kiosk',1.1,2.1,.7,dark,2.4,1.38,1.9)
    _image_plane(root,'Kiosk glowing screen',.75,1.15,2.4,1.65,2.26,menu)
    box('Service counter base',4.8,1.05,.9,furniture,-.2,.85,-1.2)
    box('Service counter top',4.95,.10,1.05,white,-.2,1.40,-1.2)
    for x in (-1.1,.7): box('POS register',.45,.34,.24,dark,x,1.62,-1.2)
    _image_plane(root,'Glowing rear three-panel menu',5.6,1.55,-.2,2.38,-4.12,menu)
    print(f'McDonalds HERO_H={wb.HERO_H:.9f}, scale={scale:.9f}, doors={2.42*scale:.9f}')
    return root
