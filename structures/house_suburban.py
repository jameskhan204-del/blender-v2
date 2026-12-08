"""Grounded suburban house ported from the supplied Three.js reference."""
import math
from PIL import Image, ImageDraw
import bpy
from mathutils import Vector
import world_base as wb


def _shingles():
    im=Image.new('RGB',(256,256),'#f2eae0'); d=ImageDraw.Draw(im); s=31
    shades=['#e8dac8','#f6f0e7','#dfceb9','#efe5d7']
    for row in range(16):
        for x in range(-16,272,28):
            s=s*16807%2147483647; shade=shades[int((s-1)/2147483646*len(shades))]
            xx=x+(row%2)*14; y=row*16
            d.rectangle((xx,y,xx+25,y+13),fill=shade); d.rectangle((xx,y+14,xx+27,y+15),fill='#d4c3b0')
    return im


def _window(cols,rows):
    im=Image.new('RGB',(256,256)); px=im.load()
    for y in range(256):
        for x in range(256):
            v=(x+y)/510
            if v<.45:
                t=v/.45; a=(90,97,104); b=(59,64,70)
            else:
                t=(v-.45)/.55; a=(59,64,70); b=(38,42,47)
            px[x,y]=tuple(int(a[i]*(1-t)+b[i]*t) for i in range(3))
    layer=Image.new('RGBA',(256,256)); d=ImageDraw.Draw(layer)
    d.polygon([(0,70),(130,0),(190,0),(0,120)],fill=(255,255,255,46))
    im=Image.alpha_composite(im.convert('RGBA'),layer).convert('RGB'); d=ImageDraw.Draw(im)
    for rect in [(0,0,255,15),(0,240,255,255),(0,0,15,255),(240,0,255,255)]: d.rectangle(rect,fill='#25282c')
    for i in range(1,cols): d.rectangle((256*i/cols-5,0,256*i/cols+4,255),fill='#25282c')
    for i in range(1,rows): d.rectangle((0,256*i/rows-5,255,256*i/rows+4),fill='#25282c')
    return im


def _mesh(name, verts, faces, material, parent):
    mesh=bpy.data.meshes.new(name); mesh.from_pydata(verts,[],faces); mesh.update()
    obj=bpy.data.objects.new(name,mesh); bpy.context.collection.objects.link(obj); obj.parent=parent; mesh.materials.append(material)
    return obj


def _roof(parent,name,cx,cy,z,w,d,h,ridge,mat,turn=False):
    hw=w/2; hd=d/2; hr=ridge/2
    p=[(-hw,hd,0),(hw,hd,0),(hw,-hd,0),(-hw,-hd,0),(-hr,0,h),(hr,0,h)]
    if turn: p=[(-y,x,z0) for x,y,z0 in p]
    verts=[(cx+x,cy+y,z+z0) for x,y,z0 in p]
    mesh=_mesh(name,verts,[(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4),(3,2,1,0)],mat,parent)
    return mesh


def _gable(parent,name,center,axis,width,depth,base,height,mat):
    # Triangular prism; axis determines roof ridge direction.
    cx,cy=center; w=width/2; d=depth/2
    if axis=='x':
        verts=[(cx-d,cy-w,base),(cx-d,cy+w,base),(cx-d,cy,base+height),
               (cx+d,cy-w,base),(cx+d,cy+w,base),(cx+d,cy,base+height)]
    else:
        verts=[(cx-w,cy-d,base),(cx+w,cy-d,base),(cx,cy-d,base+height),
               (cx-w,cy+d,base),(cx+w,cy+d,base),(cx,cy+d,base+height)]
    return _mesh(name,verts,[(0,2,1),(3,4,5),(0,1,4,3),(1,2,5,4),(2,0,3,5)],mat,parent)


def build_house_suburban(location=(0,0,0),rot_z=0.0,wall_color=(.94,.95,.96),roof_color=(.95,.92,.88),trim_color=(.37,.38,.41),include_fence=False,name='HouseSuburban'):
    root=wb.group(name,location,rot_z,wb.HOUSE_SCALE)
    wall=wb.material(name+' White wall',wall_color,.56); trim=wb.material(name+' Trim',trim_color,.62)
    slab=wb.material('Porch slab','#c8ccd0',.78); wood=wb.material('Porch furniture wood','#705844',.72)
    shingles=wb.image_material('Cream shingle roof',_shingles(),.72,roof_color,(4,4,4))
    win2=wb.image_material('Dark 2x2 glass',_window(2,2),.25,use_uv=True)
    win3=wb.image_material('Dark 3x2 glass',_window(3,2),.25,use_uv=True)
    def box(name,xyz,size,mat,bevel=0): return wb.box(name,xyz,size,mat,root,bevel)
    # Source map (x,y,z) -> (x,-z,y).
    box('Main walls',(-1.5,2.9,2.5),(10.6,5.4,5),wall)
    _gable(root,'Main gable',(-1.5,2.9),'x',5.4,10.6,4.98,3.2,wall)
    _roof(root,'Main shingle roof',-1.5,2.9,4.92,11.5,6.4,3.45,11.4,shingles)
    _roof(root,'Back left dormer',-3.9,3.5,5.1,3.6,5.2,3.85,.2,shingles)
    box('Right wing walls',(4.8,1.9,2.5),(5.4,7.4,5),wall)
    _gable(root,'Right wing gable',(4.8,1.9),'y',5.4,7.4,4.98,3.9,wall)
    _roof(root,'Right cross-gable shingle roof',4.8,1.9,4.92,8.5,6.5,4.15,8.3,shingles,True)
    # Surface-mounted panes are UV-mapped planes, just above the wall with no overlap.
    def window(x,y,z,w,h,side='front',wide=False):
        # Input y is source vertical, z is source depth.
        if side=='front': verts=[(x-w/2,-z-.003,y-h/2),(x+w/2,-z-.003,y-h/2),(x+w/2,-z-.003,y+h/2),(x-w/2,-z-.003,y+h/2)]
        elif side=='back': verts=[(x+w/2,-z+.003,y-h/2),(x-w/2,-z+.003,y-h/2),(x-w/2,-z+.003,y+h/2),(x+w/2,-z+.003,y+h/2)]
        else: verts=[(x+.003,-z-w/2,y-h/2),(x+.003,-z+w/2,y-h/2),(x+.003,-z+w/2,y+h/2),(x+.003,-z-w/2,y+h/2)]
        obj=_mesh('Framed window',verts,[(0,1,2,3)],win3 if wide else win2,root)
        uv=obj.data.uv_layers.new(name='UVMap')
        for loop,co in zip(obj.data.polygons[0].loop_indices,[(0,0),(1,0),(1,1),(0,1)]): uv.data[loop].uv=co
    for x in (-5.5,-4.4,-3.3): window(x,4.05,-.2,.92,.82)
    window(-3.3,2.15,-.2,1.05,1.35)
    for x in (-.7,.25,1.2): window(x,4.32,-.2,.82,.62)
    window(5.05,4.15,1.8,1.85,1.35,wide=True)
    for x in (3.05,4.15,5.25): window(x,2,1.8,.96,.92)
    for x in (-4.5,-1.5,1.5,4.8):
        for z in (4,2): window(x,z,-5.6,1.35,1.15,'back',True)
    for z in (4,2): window(7.5,z,-1.8,1.35,1.15,'side',True)
    box('Porch deck',(-.2,-2.5,.11),(5,5.4,.22),slab)
    for x in (-2.15,2.15):
        for z in (2.35,.1): box('Porch pillar',(-.2+x,-2.5-z,1.55),(.24,.24,2.75),trim)
    _roof(root,'Porch hipped roof',-.2,-2.65,2.88,6.1,5.9,2.65,2.6,shingles)
    def cylinder(name,center,r1,r2,depth,verts,mat):
        bpy.ops.mesh.primitive_cone_add(vertices=verts,radius1=r1,radius2=r2,depth=depth,location=center)
        obj=bpy.context.object; obj.name=name; obj.parent=root; obj.data.materials.append(mat)
    cylinder('Round white table',(-1.1,-3.1,.92),.68,.68,.10,18,wall)
    cylinder('Wood table leg',(-1.1,-3.1,.54),.14,.10,.72,12,wood)
    box('Bench',(1.15,-3.4,.44),(.75,1.75,.45),trim)
    box('Bench back',(1.48,-3.4,.84),(.14,1.75,.52),trim)
    box('Wooden front door',(-.3,.154,1.38),(1.25,.14,2.35),wood)
    flower=wb.material('White flowers','#f8f8e8',.65)
    for i,ox in enumerate((-.14,.14,0)):
        petal=box('Flower tuft',(-5.65+ox,-(5.2+(-.12 if i==2 else .08)),.22),(.22,.16,.42),flower)
        petal.rotation_euler.y=-ox*2.2
    if include_fence:
        fence=wb.material('Fence','#565a5e',.72)
        for x1,y1,x2,y2,count in [(-8.86,-6.86,8.86,-6.86,12),(-8.86,6.86,8.86,6.86,12),(-8.86,-6.86,-8.86,6.86,9),(8.86,-6.86,8.86,6.86,9)]:
            for i in range(count+1):
                t=i/count; box('Fence post',(x1+(x2-x1)*t,y1+(y2-y1)*t,.39),(.14,.14,.78),fence)
            for h in (.32,.66):
                box('Fence rail',((x1+x2)/2,(y1+y2)/2,h),(abs(x2-x1)+.1,abs(y2-y1)+.1,.08),fence)
    return root
