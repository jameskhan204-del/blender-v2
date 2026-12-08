"""R15 Woman avatar with clean pink-and-denim outfit and swappable faces.

Source coordinates use Three.js (x,y,z); map them to Blender (x,-z,y).
"""
import math

import bpy
from mathutils import Matrix, Vector

from faces import FACE_NAMES, attach_swappable_faces
from hero_red import Canvas, catmull_point, image_material, mesh_object, rounded_box, solid
import world_base as world


def _map(p):
    return Vector((p[0],-p[2],p[1]))


def _sphere(parent,name,center,scale,material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=16,location=_map(center))
    obj=bpy.context.object; obj.name=name; obj.scale=(scale[0],scale[2],scale[1]); obj.parent=parent
    obj.data.materials.append(material)
    for poly in obj.data.polygons: poly.use_smooth=True
    return obj


def _limb(parent,a,b,ra,rb,material):
    a=_map(a); b=_map(b); direction=b-a
    bpy.ops.mesh.primitive_cone_add(vertices=20,radius1=ra,radius2=rb,depth=direction.length,location=(a+b)*.5)
    obj=bpy.context.object; obj.name='Tapered arm'; obj.rotation_euler=direction.to_track_quat('Z','Y').to_euler()
    obj.parent=parent; obj.data.materials.append(material)
    for poly in obj.data.polygons: poly.use_smooth=True
    return obj


def _torus(parent,name,center,major,minor,material,rotation=None,arc=math.tau):
    verts=[]; faces=[]; steps=32; cross=10
    for i in range(steps+1):
        a=arc*i/steps
        for j in range(cross):
            b=math.tau*j/cross
            v=Vector(((major+minor*math.cos(b))*math.cos(a),
                      (major+minor*math.cos(b))*math.sin(a),minor*math.sin(b)))
            if rotation is not None: v=rotation@v
            verts.append(tuple(v+Vector(center)))
    for i in range(steps):
        for j in range(cross):
            k=(j+1)%cross; faces.append((i*cross+j,i*cross+k,(i+1)*cross+k,(i+1)*cross+j))
    return mesh_object(name,verts,faces,material,parent,smooth=True)


def _head(parent,material):
    profile=[(.001,-.50),(.29,-.50),(.43,-.45),(.50,-.33),(.51,-.22),
             (.51,.22),(.50,.33),(.43,.45),(.29,.50),(.001,.50)]
    vertices=[]; faces=[]
    for r,z in profile:
        for i in range(40):
            a=math.tau*i/40; vertices.append((r*math.sin(a),-r*math.cos(a),z))
    for j in range(len(profile)-1):
        for i in range(40):
            k=(i+1)%40; faces.append((j*40+i,j*40+k,(j+1)*40+k,(j+1)*40+i))
    return mesh_object('Woman head',vertices,faces,material,parent,smooth=True)


def _wavy_lock(parent,points,width,thickness,material):
    points=[Vector(p) for p in points]; verts=[]; faces=[]; segs=26; radial=12
    for i in range(segs+1):
        t=i/segs; p=catmull_point(points,t)
        tan=(catmull_point(points,min(1,t+.0001))-catmull_point(points,max(0,t-.0001))).normalized()
        out=Vector((p.x,0,p.z))
        if out.length_squared<.0005: out=Vector((0,0,-1))
        out.normalize(); side=tan.cross(out)
        if side.length_squared<.0005: side=Vector((1,0,0))
        side.normalize(); normal=side.cross(tan).normalized()
        root=min(1,.52+.48*(t/.14)**.55); tip=max(.001,1-t)**.44
        prof=max(.015,root*tip)
        for j in range(radial):
            a=math.tau*j/radial; ridge=1+.08*math.cos(a*3)
            v=p+(normal*(math.cos(a)*thickness*prof)+side*(math.sin(a)*width*prof))*ridge
            verts.append(_map(v))
    for i in range(segs):
        for j in range(radial):
            k=(j+1)%radial
            faces.append((i*radial+j,i*radial+k,(i+1)*radial+k,(i+1)*radial+j))
    return mesh_object('Wavy hair lock',verts,faces,material,parent,smooth=True)


def _heart_clip(parent,position,rotation,material):
    # Extruded-looking hollow heart: rounded tubular rim follows a classic heart curve.
    verts=[]; faces=[]; samples=64; sides=8
    rx,ry,rz=rotation
    rot=Matrix.Rotation(rx,3,'X')@Matrix.Rotation(ry,3,'Y')@Matrix.Rotation(rz,3,'Z')
    center=Vector(position)
    def p(t):
        return Vector((.00625*16*math.sin(t)**3,
                       .00625*(13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t)),0))
    for i in range(samples):
        t=math.tau*i/samples; q=p(t); tan=(p(t+.001)-p(t-.001)).normalized()
        n=Vector((-tan.y,tan.x,0))
        for j in range(sides):
            a=math.tau*j/sides
            v=q+n*(.012*math.cos(a))+Vector((0,0,.012*math.sin(a)))
            verts.append(_map(rot@v+center))
    for i in range(samples):
        for j in range(sides):
            ni=(i+1)%samples; nj=(j+1)%sides
            faces.append((i*sides+j,ni*sides+j,ni*sides+nj,i*sides+nj))
    return mesh_object('Hollow white heart clip',verts,faces,material,parent,smooth=True)


def _tube(parent,points,r,material,name):
    points=[Vector(p) for p in points]; verts=[]; faces=[]; segments=32; sides=8
    for i in range(segments+1):
        t=i/segments; p=catmull_point(points,t)
        tan=(catmull_point(points,min(1,t+.0001))-catmull_point(points,max(0,t-.0001))).normalized()
        ref=Vector((0,0,1)); side=tan.cross(ref)
        if side.length_squared<1e-6: side=tan.cross(Vector((1,0,0)))
        side.normalize(); other=tan.cross(side).normalized()
        for j in range(sides):
            a=math.tau*j/sides; verts.append(_map(p+r*(side*math.cos(a)+other*math.sin(a))))
    for i in range(segments):
        for j in range(sides):
            k=(j+1)%sides; faces.append((i*sides+j,i*sides+k,(i+1)*sides+k,(i+1)*sides+j))
    return mesh_object(name,verts,faces,material,parent,smooth=True)


def _heart_eyes():
    c=Canvas(512,512); color='#111113'
    def bez(a,b,d,e,n=16):
        return [((1-t)**3*a[0]+3*(1-t)**2*t*b[0]+3*(1-t)*t*t*d[0]+t**3*e[0],
                 (1-t)**3*a[1]+3*(1-t)**2*t*b[1]+3*(1-t)*t*t*d[1]+t**3*e[1]) for t in (i/n for i in range(n+1))]
    for cx in (220,292):
        cy=198; s=.96
        def tr(p): return (cx+s*p[0],cy+s*p[1])
        pieces=[((0,26),(32,0),(34,-28),(13,-28)),((13,-28),(4,-28),(0,-18),(0,-13)),
                ((0,-13),(0,-18),(-4,-28),(-13,-28)),((-13,-28),(-34,-28),(-32,0),(0,26))]
        c.polygon([tr(p) for part in pieces for p in bez(*part)],color)
    smile=(c.quad((182,298),(256,428),(330,298))+
           c.quad((330,298),(334,290),(323,290))[1:]+
           c.quad((323,290),(256,398),(189,290))[1:]+
           c.quad((189,290),(178,290),(182,298))[1:])
    c.polygon(smile,color)
    return c.result()


def _face_arc(parent,material):
    verts=[]; faces=[]; uv=[]
    for i in range(37):
        a=-math.pi*.28+math.pi*.56*i/36
        x=.516*math.sin(a); y=-.516*math.cos(a)
        verts.extend([(x,y,-.42),(x,y,.38)])
    for i in range(36):
        faces.append((2*i,2*i+2,2*i+3,2*i+1))
        uv.append([(i/36,0),((i+1)/36,0),((i+1)/36,1),(i/36,1)])
    return mesh_object('faceArc_heart_eyes',verts,faces,material,parent,uv)


def build_hero_gf(location=(0,0,0),rot_z=0.0,default_face='heart_eyes',name='HeroGF'):
    if default_face not in (*FACE_NAMES,'heart_eyes'):
        raise ValueError(f'Unknown default face: {default_face}')
    root=bpy.data.objects.new(name,None); bpy.context.collection.objects.link(root)
    skin=solid(name+' tan skin','#b78462',.42)
    pink=solid(name+' pastel knit top','#e8a8b4',.62)
    denim=solid(name+' denim jeans','#6b8bb3',.72)
    white=solid(name+' white sneakers','#f2f4f7',.45)
    main=solid(name+' ash blonde','#d9cbb8',.40)
    light=solid(name+' light blonde','#ede4d7',.38)
    dark=solid(name+' dark blonde','#b9a68f',.46)
    clip=solid(name+' white heart clips','#e6ebf2',.28,.25)
    choker=solid(name+' white choker','#eaf0f6',.35)
    tote=solid(name+' canvas tote','#dcd6cb',.80)
    inner=solid(name+' tote inner','#b5aea2',.90)

    # Separate tilted leg groups preserve the source Woman's cute asymmetrical stance.
    for x,zoff,tx,tz in ((-.32,-.02,-.04,-.03),(.32,.06,.06,.04)):
        leg=bpy.data.objects.new('Woman leg group',None); bpy.context.collection.objects.link(leg)
        leg.parent=root; leg.location=_map((x,1.84,zoff)); leg.rotation_euler=(tx,-tz,0)
        rounded_box('Jeans upper leg',(.50,.86,.52),(0,-.43,0),[denim]*6,leg)
        rounded_box('Jeans lower leg',(.45,.84,.48),(0,-1.26,0),[denim]*6,leg)
        _sphere(leg,'Rounded white sneaker',(0,-1.72,.14),(.27*.84,.27*.56,.27*1.24),white)
    rounded_box('Denim hips',(1.08,.42,.58),(0,1.98,.02),[denim]*6,root)
    torso=rounded_box('Sculpted pink knit torso',(1.06,1.38,.58),(0,2.86,0),[pink]*6,root)
    for v in torso.data.vertices:
        t=(v.co.z-2.86+.69)/1.38
        v.co.x *= .84+.22*max(0,t)**.85
        v.co.y *= .90+.12*math.sin(t*math.pi)
    bpy.ops.mesh.primitive_cone_add(vertices=22,radius1=.22,radius2=.20,depth=.28,location=_map((0,3.64,0)))
    neck=bpy.context.object; neck.name='Neck'; neck.parent=root; neck.data.materials.append(skin)
    for p in neck.data.polygons: p.use_smooth=True

    for sh,el,wr in [((-.60,3.36,0),(-.72,2.66,-.02),(-.84,1.96,.04)),
                      ((.60,3.36,0),(1.24,2.74,.06),(.74,2.04,.12))]:
        _sphere(root,'Shoulder joint',sh,(.185,.185,.185),skin)
        _limb(root,sh,el,.18,.155,skin)
        _sphere(root,'Elbow joint',el,(.155,.155,.155),skin)
        _limb(root,el,wr,.155,.135,skin)
        # Open torus is a characteristic Roblox C-grip hand.
        hand=_map((wr[0]-(.02 if sh[0]<0 else .06),wr[1]-(.14 if sh[0]<0 else .06),wr[2]+(0 if sh[0]<0 else .02)))
        rotation=Matrix.Rotation(math.pi/2,3,'X')@Matrix.Rotation(-math.pi*.24,3,'Z')
        _torus(root,'C-grip hand',hand,.145,.072,skin,rotation,math.pi*1.48)

    _torus(root,'White choker',(0,0,3.63),.23,.036,choker)
    for sign in (-1,1):
        _sphere(root,'Butterfly wing',(sign*.08,3.62,.25),(.102,.064,.030),choker)
    _sphere(root,'Butterfly center',(0,3.60,.27),(.035,.09,.03),choker)

    _tube(root,[(.62,2.54,.24),(.56,3.16,.26),(.50,3.57,0),(.56,3.14,-.26),(.62,2.54,-.20)],.036,tote,'Curved shoulder strap')
    bag=rounded_box('Cream canvas tote',(.20,.96,.70),(.66,2.08,.02),[tote]*6,root)
    bag.rotation_euler.y=-.08
    rounded_box('Tote inner',(.14,.04,.62),(.62,2.55,.02),[inner]*6,root)

    head_group=bpy.data.objects.new(name+' headGroup',None); bpy.context.collection.objects.link(head_group)
    head_group.parent=root; head_group.location=(0,0,4.22)
    _head(head_group,skin)
    face_map=attach_swappable_faces(head_group,default_face=default_face if default_face!='heart_eyes' else 'smile',radius=.516,height=.80)
    heart=_face_arc(head_group,image_material(name+' Heart eyes',_heart_eyes(),.34,True))
    face_map['heart_eyes']=heart
    for expression,obj in face_map.items():
        obj.hide_render=expression!=default_face; obj.hide_viewport=expression!=default_face

    _sphere(head_group,'Inner hair skull cap',(0,.17,-.09),(.525*1.03,.525*.90,.525*.94),dark)
    for s in (-1,1):
        _wavy_lock(head_group,[(s*.03,.54,.24),(s*.24,.50,.46),(s*.44,.18,.46),(s*.58,-.14,.34),(s*.64,-.44,.18)],.20,.11,light)
        _wavy_lock(head_group,[(s*.05,.57,.12),(s*.38,.46,.32),(s*.60,.06,.24),(s*.54,-.36,.10),(s*.68,-.82,-.08),(s*.62,-1.32,-.40)],.21,.12,main)
        _wavy_lock(head_group,[(s*.14,.58,-.08),(s*.56,.34,-.10),(s*.66,-.12,-.24),(s*.58,-.60,-.40),(s*.72,-1.10,-.52),(s*.62,-1.60,-.55)],.22,.13,light)
    for i,bx in enumerate((-.46,-.28,-.10,.10,.28,.46)):
        w=.06 if i%2==0 else -.06
        _wavy_lock(head_group,[(bx*.42,.56,-.12),(bx*.90,.24,-.52),(bx*1.04,-.24,-.56+w),
                               (bx*.98,-.76,-.60-w),(bx*1.08,-1.26,-.62+w),(bx*.96,-1.72,-.60)],
                   .22,.13,(light,main,dark)[i%3])
    _heart_clip(head_group,(.36,.44,.44),(-.28,.56,-.34),clip)
    _heart_clip(head_group,(-.46,.46,.26),(-.22,-.92,.30),clip)

    # Evaluate only visible meshes: hidden decal matrices may be unevaluated.
    bpy.context.view_layer.update()
    heights=[(obj.matrix_world@v.co).z for obj in root.children_recursive
             if obj.type=='MESH' and not obj.hide_viewport for v in obj.data.vertices]
    if not heights: raise ValueError('GF contains no visible mesh vertices')
    low,high=min(heights),max(heights)
    if high<=low: raise ValueError('GF has invalid height')
    factor=.94*world.HERO_H/(high-low)
    root.scale=(factor,factor,factor)
    root.rotation_euler.z=rot_z
    root.location=(location[0],location[1],location[2]-low*factor)
    print(f'GF raw height={high-low:.9f}, scale={factor:.9f}, target height={.94*world.HERO_H:.9f}, foot z={location[2]:.9f}')
    return {'root':root,'head_group':head_group,'face_map':face_map}
