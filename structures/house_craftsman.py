"""Grounded Craftsman house, modeled from the supplied Three.js reference.

All component positions and dimensions are in Three.js units; the conversion to
Blender is (x, y, z) -> (x, -z, y). The house root supplies the Hero scale.
"""
import math
import random

import bpy
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw
import world_base as wb


def _map(p):
    return Vector((p[0],-p[2],p[1]))


def _shingle_texture():
    # Light neutral texture modulates the requested charcoal roof color once.
    image=Image.new('RGB',(512,512),'#d9d9d9'); d=ImageDraw.Draw(image); rng=random.Random(389)
    for row in range(16):
        offset=(row%2)*32
        for col in range(-1,9):
            shade=rng.randrange(185,246)
            d.rectangle((col*64+offset+1,row*32+1,col*64+offset+62,row*32+30),fill=(shade,shade,shade))
    return image


def _siding_texture(base='#ffffff',line='#c6c6c6'):
    image=Image.new('RGB',(256,256),base); d=ImageDraw.Draw(image)
    for i in range(12):
        y=round(i*256/12)
        d.rectangle((0,y,255,y+2),fill=line)
        # Same subtle highlights as the original canvas.
        d.line((0,y+4,255,y+4),fill='#f4f1ed' if base=='#ffffff' else base,width=2)
    return image


def _group(name,parent,position=(0,0,0),rotation=0):
    obj=bpy.data.objects.new(name,None); bpy.context.collection.objects.link(obj)
    obj.parent=parent; obj.location=_map(position); obj.rotation_euler.z=rotation
    return obj


def _box(parent,name,w,h,d,mat,x,y,z,rx=0,ry=0,rz=0):
    obj=wb.box(name,_map((x,y,z)),(w,d,h),mat,parent)
    # Conjugate Three.js XYZ Euler rotation by the exact axis conversion.
    mapping=Matrix(((1,0,0),(0,0,-1),(0,1,0)))
    r=Matrix.Rotation(rx,3,'X') @ Matrix.Rotation(ry,3,'Y') @ Matrix.Rotation(rz,3,'Z')
    obj.rotation_euler=(mapping@r@mapping.transposed()).to_euler()
    return obj


def _mesh(parent,name,vertices,faces,mat,uvs=None):
    mesh=bpy.data.meshes.new(name); mesh.from_pydata([_map(p) for p in vertices],[],faces); mesh.update()
    obj=bpy.data.objects.new(name,mesh); bpy.context.collection.objects.link(obj); obj.parent=parent; mesh.materials.append(mat)
    if uvs:
        layer=mesh.uv_layers.new(name='UVMap')
        for poly,coords in zip(mesh.polygons,uvs):
            for li,co in zip(poly.loop_indices,coords): layer.data[li].uv=co
    return obj


def _gable(parent,name,axis,cx,cz,base,width,depth,height,mat):
    w=width/2; d=depth/2
    if axis=='x':
        verts=[(cx-d,base,cz-w),(cx-d,base,cz+w),(cx-d,base+height,cz),
               (cx+d,base,cz-w),(cx+d,base,cz+w),(cx+d,base+height,cz)]
    else:
        verts=[(cx-w,base,cz-d),(cx+w,base,cz-d),(cx,base+height,cz-d),
               (cx-w,base,cz+d),(cx+w,base,cz+d),(cx,base+height,cz+d)]
    faces=[(0,2,1),(3,4,5),(0,1,4,3),(1,2,5,4),(2,0,3,5)]
    uvs=[[(0,0),(.5,1),(1,0)],[(0,0),(1,0),(.5,1)],
         [(0,0),(1,0),(1,1),(0,1)],[(0,0),(1,0),(1,1),(0,1)],[(0,0),(1,0),(1,1),(0,1)]]
    return _mesh(parent,name,verts,faces,mat,uvs)


def build_house_craftsman(location=(0,0,0),rot_z=0.0,siding_color=(.52,.36,.26),roof_color=(.20,.21,.22),trim_color=(.95,.93,.88),name='HouseCraftsman'):
    house_scale=(1.35*wb.HERO_H)/2.22
    root=wb.group(name,location,rot_z,house_scale)
    # Textures are generated in PIL, packed by world_base, and tiled in UV space.
    roof=wb.image_material(name+' dark roof shingles',_shingle_texture(),.90,roof_color,(4,2.5,1),True)
    siding=wb.image_material(name+' horizontal lap siding',_siding_texture(),.85,siding_color,(4,2.2,1),True)
    gable=wb.image_material(name+' light gable siding',_siding_texture('#b99474','#8e6c4e'),.85,(1,1,1),(2,1.5,1),True)
    chimney=wb.image_material(name+' chimney siding',_siding_texture('#9f7254','#724f38'),.88,(1,1,1),(1.2,4,1),True)
    trim=wb.material(name+' cream trim',trim_color,.85)
    stone=wb.material(name+' stone','#b8a388',.85)
    concrete=wb.material(name+' concrete','#bec7cd',.90)
    porch=wb.material(name+' porch floor','#d6cab7',.85)
    wood=wb.material(name+' warm wood','#c26c31',.55)
    wood_dark=wb.material(name+' dark wood','#995020',.6)
    glass=wb.material(name+' glass','#4b6a7d',.15)
    glass.node_tree.nodes.get('Principled BSDF').inputs['Metallic'].default_value=.35
    dark=wb.material(name+' window frame','#22262a',.5)
    metal=wb.material(name+' handle','#d8d8d8',.25)
    metal.node_tree.nodes.get('Principled BSDF').inputs['Metallic'].default_value=.8
    def box(name,w,h,d,mat,x,y,z,rx=0,ry=0,rz=0,parent=None):
        return _box(root if parent is None else parent,name,w,h,d,mat,x,y,z,rx,ry,rz)
    def window(w,h,cols,rows,x,y,z,outer=trim,parent=None,rot_z=0):
        group=_group('Window assembly',root if parent is None else parent,(x,y,z),rot_z)
        box('Window cream surround',w+.18,h+.18,.08,outer,0,0,0,parent=group)
        box('Window dark border',w+.04,h+.04,.10,dark,0,0,.01,parent=group)
        box('Window glass',w-.06,h-.06,.06,glass,0,0,.04,parent=group)
        for c in range(1,cols): box('Window vertical mullion',.045,h,.09,dark,-w/2+w*c/cols,0,.045,parent=group)
        for r in range(1,rows): box('Window horizontal mullion',w,.045,.09,dark,0,-h/2+h*r/rows,.045,parent=group)
        return group
    def column(x,z,upper=True):
        # Square tapered stone lower plinth and upper cream pillar.
        def taper(name,bottom,top,height,base,mat):
            verts=[]
            for y,width in ((base,bottom),(base+height,top)):
                for px,pz in ((-1,-1),(1,-1),(1,1),(-1,1)):
                    verts.append((x+px*width/2,y,z+pz*width/2))
            _mesh(root,name,verts,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],mat)
        # Three.js four-sided cylinders rotate 45 degrees: axis-aligned square widths sqrt(2)*r.
        taper('Stone tapered pedestal',.34*math.sqrt(2),.28*math.sqrt(2),1.35,0,stone)
        box('Stone pedestal cream cap',.56,.10,.56,trim,x,1.38,z)
        if upper:
            taper('Tapered porch pillar',.23*math.sqrt(2),.18*math.sqrt(2),1.65,1.415,trim)
            box('Column top cap',.42,.12,.42,trim,x,3.06,z)

    # No raised lawn base: concrete is 0.04 thick with its bottom at ground zero.
    box('Grounded concrete driveway',5.1,.04,3.0,concrete,4.05,.02,4.9)
    box('Grounded concrete front walkway',3.4,.04,1.25,concrete,-.1,.02,4.15)
    box('Main horizontal siding walls',12.5,3.6,5.2,siding,.35,1.8,-2.0)
    _gable(root,'Main gable','x',.35,-2,3.6,5.2,12.5,3.45,siding)
    main_angle=math.atan2(3.55,2.75); main_len=math.hypot(2.75,3.55)+.35
    box('Main front roof slope',13.1,.22,main_len,roof,.35,5.32,-.58,rx=main_angle)
    box('Main rear roof slope',13.1,.22,main_len,roof,.35,5.32,-3.42,rx=-main_angle)
    box('Main roof ridge cap',13.15,.20,.28,roof,.35,7.12,-2.0)

    box('Raised porch deck',7.6,.42,2.35,porch,-2.15,.21,1.75)
    box('Porch first step',2.2,.28,.55,porch,-.05,.14,3.10)
    box('Porch lower step',2.2,.14,.45,porch,-.05,.07,3.55)
    pangle=math.atan2(.75,2.5)
    box('Porch sloped roof',8.2,.18,2.75,roof,-2.2,3.50,1.78,rx=pangle)
    box('Porch front fascia',8.22,.24,.16,trim,-2.2,3.12,3.08)
    box('Porch side fascia',.16,.24,2.65,trim,-6.22,3.48,1.80,rx=pangle)
    box('Porch roof soffit',7.9,.08,2.5,trim,-2.15,3.14,1.8)
    column(-5.85,2.75); column(-1.25,2.75)
    window(2.55,1.38,6,3,-3.55,1.85,.62)

    door=_group('Front door assembly',root,(.05,1.50,.62))
    box('Cream 2.22 unit door frame',1.50,2.22,.08,trim,0,0,0,parent=door)
    box('Wood front door',.95,2.08,.10,wood,-.20,-.02,.02,parent=door)
    for y in (.45,-.48): box('Dark door panel',.68,.72,.12,wood_dark,-.20,y,.03,parent=door)
    box('Metal front door handle',.05,.14,.08,metal,.18,-.05,.09,parent=door)
    box('Sidelight wood surround',.32,2.04,.09,wood,.48,-.02,.02,parent=door)
    box('Glass sidelight',.22,1.65,.10,glass,.48,.05,.03,parent=door)

    dormer=_group('Shed dormer',root,(-3.45,4.75,-.45))
    box('Dormer walls',3.4,1.45,2.2,siding,0,0,0,parent=dormer)
    box('Dormer pitched roof',3.85,.16,2.65,roof,0,.80,.10,rx=.14,parent=dormer)
    box('Dormer front trim',3.88,.18,.12,trim,0,.62,1.40,parent=dormer)
    for x in (-1.88,1.88): box('Dormer side trim',.12,.18,2.65,trim,x,.78,.10,rx=.14,parent=dormer)
    for x in (-1.02,0,1.02): window(.68,.78,2,2,x,-.02,1.12,parent=dormer)

    chim=_group('Craftsman chimney',root,(-5.95,0,-.45))
    box('Tall chimney',.95,7.35,1.05,chimney,0,3.675,0,parent=chim)
    for x in (-.45,.45):
        for z in (-.50,.50): box('Chimney corner strip',.14,7.35,.14,trim,x,3.675,z,parent=chim)
    box('Chimney first crown',1.18,.22,1.26,trim,0,7.38,0,parent=chim)
    box('Chimney upper crown',1.30,.16,1.38,trim,0,7.56,0,parent=chim)
    box('Chimney dark flue',.75,.18,.85,dark,0,7.66,0,parent=chim)

    box('Attached garage walls',5.1,3.25,6.2,siding,4.05,1.625,.3)
    _gable(root,'Garage front gable','z',4.05,.70,3.25,5.1,5.4,2.55,gable)
    box('Garage gable cross trim',5.26,.16,.16,trim,4.05,3.22,3.42)
    angle=math.atan2(2.55,2.55); slope=math.hypot(2.55,2.55)+.55
    box('Garage left roof slope',slope,.22,5.85,roof,2.68,4.50,.82,rz=angle)
    box('Garage right roof slope',slope,.22,5.85,roof,5.42,4.50,.82,rz=-angle)
    box('Garage roof ridge',.28,.20,5.88,roof,4.05,5.92,.82)
    box('Garage left gable trim',slope+.04,.24,.16,trim,2.68,4.44,3.74,rz=angle)
    box('Garage right gable trim',slope+.04,.24,.16,trim,5.42,4.44,3.74,rz=-angle)
    column(1.62,3.40,False); column(6.48,3.40,False)
    garage_door=_group('Garage door assembly',root,(4.05,1.32,3.42))
    box('Garage door cream frame',3.92,2.64,.10,trim,0,0,0,parent=garage_door)
    box('Wood garage door',3.64,2.50,.12,wood,0,-.05,.02,parent=garage_door)
    for y in (-.8,-.32,.16,.64): box('Garage horizontal seam',3.62,.03,.14,wood_dark,0,y,.03,parent=garage_door)
    box('Garage windows cream surround',3.48,.42,.13,trim,0,.86,.03,parent=garage_door)
    for i in range(4):
        x=-1.26+i*.84
        box('Garage window frame',.76,.34,.14,dark,x,.86,.04,parent=garage_door)
        box('Garage window glass',.70,.28,.15,glass,x,.86,.045,parent=garage_door)
        box('Garage window mullion',.035,.32,.16,dark,x,.86,.05,parent=garage_door)
    window(1.18,.72,2,1,4.05,4.25,3.44,wood)
    for x in (-2.5,1.5): window(1.2,1.3,2,2,x,1.85,-4.62,rot_z=math.pi)
    window(1.1,1.2,2,2,6.62,1.85,.3,rot_z=math.pi/2)
    print(f'Craftsman HERO_H={wb.HERO_H:.9f} HOUSE_SCALE={house_scale:.9f} door frame height={2.22*house_scale:.9f}')
    return root
