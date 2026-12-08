"""Low-poly oak tree, ported from the supplied Three.js reference."""
import itertools
import math
from mathutils import Vector, Matrix
import bpy
from PIL import Image, ImageDraw
import world_base as wb


def _map(p):
    return Vector((p[0],-p[2],p[1]))


def _rng(seed):
    while True:
        seed=(seed*16807)%2147483647
        yield (seed-1)/2147483646


def _textures():
    rng=_rng(42); foliage=Image.new('RGB',(256,256),'#245d2f'); d=ImageDraw.Draw(foliage)
    greens=['#17401f','#1d4f27','#2b6b37','#357a40','#123318']
    for _ in range(4200):
        col=greens[int(next(rng)*5)]; sz=2+next(rng)*5; x=next(rng)*256; y=next(rng)*256
        d.rectangle((x,y,x+sz,y+sz),fill=col)
    rng=_rng(99); bark=Image.new('RGBA',(256,256),'#564236')
    layer=Image.new('RGBA',(256,256),(0,0,0,0)); d=ImageDraw.Draw(layer)
    for _ in range(900):
        col=(32,20,14,71) if next(rng)>.45 else (130,104,88,56)
        x=next(rng)*256; y=next(rng)*256; w=3+next(rng)*4; h=14+next(rng)*34
        d.rectangle((x,y,x+w,y+h),fill=col)
    bark=Image.alpha_composite(bark,layer).convert('RGB')
    return bark,foliage


def _branch_path(parent, points, r0, r1, bark, clamp=False):
    n=len(points)-1
    for i in range(n):
        a=_map(points[i]); b=_map(points[i+1]); delta=b-a
        ra=r0+(r1-r0)*i/n; rb=r0+(r1-r0)*(i+1)/n
        mid=(a+b)*.5
        bpy.ops.mesh.primitive_cone_add(vertices=6,radius1=ra,radius2=rb,depth=delta.length,location=mid)
        obj=bpy.context.object; obj.name='Oak branch'
        rot=Vector((0,0,1)).rotation_difference(delta.normalized())
        # Bake into root-local coordinates, keeping root tips above the ground.
        for v in obj.data.vertices:
            v.co=rot @ v.co+mid
            if clamp: v.co.z=max(0,v.co.z)
        obj.location=(0,0,0); obj.parent=parent; obj.data.materials.append(bark)
        if i>0:
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=ra*.98,location=a)
            joint=bpy.context.object; joint.name='Oak branch joint'; joint.parent=parent; joint.data.materials.append(bark)


def _dodecahedron():
    phi=(1+math.sqrt(5))/2; a=1/phi; b=phi
    pts=[Vector(p) for p in itertools.product((-1,1),repeat=3)]
    pts += [Vector((0,s*a,t*b)) for s in (-1,1) for t in (-1,1)]
    pts += [Vector((s*a,t*b,0)) for s in (-1,1) for t in (-1,1)]
    pts += [Vector((s*b,0,t*a)) for s in (-1,1) for t in (-1,1)]
    faces=set()
    for i,j,k in itertools.combinations(range(20),3):
        normal=(pts[j]-pts[i]).cross(pts[k]-pts[i])
        if normal.length<1e-8: continue
        normal.normalize(); h=normal.dot(pts[i])
        d=[normal.dot(p)-h for p in pts]
        if max(d)>1e-6 and min(d)<-1e-6: continue
        ids=tuple(q for q,v in enumerate(d) if abs(v)<1e-6)
        if len(ids)==5: faces.add(ids)
    result=[]
    for ids in sorted(faces):
        center=sum((pts[i] for i in ids),Vector())/5
        norm=center.normalized(); axis=(pts[ids[0]]-center).normalized(); other=norm.cross(axis)
        order=sorted(ids,key=lambda i: math.atan2((pts[i]-center).dot(other),(pts[i]-center).dot(axis)))
        result.extend((order[0],order[i],order[i+1]) for i in range(1,4))
    if len(result)!=36: raise ValueError('Dodecahedron construction failed')
    return [v.normalized() for v in pts],result


def _rotation(rx,ry,rz):
    return Matrix.Rotation(rx,3,'X') @ Matrix.Rotation(ry,3,'Y') @ Matrix.Rotation(rz,3,'Z')


def _leaf(parent,data,mat,base,faces):
    x,y,z,r,sx,sy,sz,rx,ry,rz,seed=data
    rotate=_rotation(rx,ry,rz); verts=[]
    for v in base:
        v=v*r; n=1+.10*math.sin(v.x*3.1+seed)*math.cos(v.y*2.7-seed)
        warped=Vector((v.x*sx*n,v.y*sy*n,v.z*sz*n))
        verts.append(_map(rotate@warped+Vector((x,y,z))))
    mesh=bpy.data.meshes.new('Oak faceted foliage'); mesh.from_pydata(verts,[],faces); mesh.update()
    obj=bpy.data.objects.new('Oak leaf cluster',mesh); bpy.context.collection.objects.link(obj); obj.parent=parent; mesh.materials.append(mat)


def build_tree_oak(location=(0,0,0),rot_z=0.0,scale_mult=1.0,leaf_tint=(1.0,1.0,1.0),name='TreeOak'):
    root=wb.group(name,location,rot_z,wb.TREE_SCALE*scale_mult)
    bark_image,leaf_image=_textures()
    bark=wb.image_material(name+' Bark',bark_image,.88)
    tiers=[(1,1,1),(220/255,232/255,220/255),(194/255,214/255,196/255)]
    leaves=[wb.image_material(name+' Foliage '+str(i),leaf_image,.87,tuple(a*b for a,b in zip(t,leaf_tint)),(2,2,2)) for i,t in enumerate(tiers)]
    roots=[[(0,1.05,0),(-.75,.35,.42),(-1.55,0,.62)],[(0,1.05,0),(.78,.36,.45),(1.65,0,.70)],
           [(0,1.05,0),(-.15,.42,.72),(-.28,0,1.28)],[(0,1.05,0),(-.72,.38,-.52),(-1.48,0,-.82)],
           [(0,1.05,0),(.74,.38,-.58),(1.45,0,-.92)],[(0,1.05,0),(.12,.42,-.78),(.20,0,-1.35)]]
    for path in roots: _branch_path(root,path,.44,.06,bark,True)
    paths=[
      ([(0,.20,0),(.14,1.45,.04),(-.08,2.75,-.02),(-.36,3.85,.06),(.18,5.15,-.05),(-.22,6.25,-.10)],.56,.18),
      ([(.02,2.35,.02),(1.15,3.05,.14),(2.35,4.15,.18),(3.15,4.85,.05)],.30,.08),
      ([(1.15,3.05,.14),(2.02,2.86,.26),(2.68,3.35,.32)],.16,.05),
      ([(-.24,3.45,.04),(-1.32,4.35,.14),(-2.35,5.10,.10)],.24,.07),
      ([(-1.08,4.15,.12),(-1.92,4.78,.34)],.12,.04),
      ([(-.36,3.85,.06),(-.95,5.15,.16),(-1.95,5.95,.08)],.22,.07),
      ([(.18,5.15,-.05),(.45,6.25,.12),(1.65,6.80,-.08)],.20,.07),
      ([(-.08,2.75,-.02),(-.95,4.25,-1.25),(-1.75,5.35,-1.95)],.24,.08),
      ([(.04,3.35,-.04),(1.15,4.75,-1.35),(2.05,5.75,-1.85)],.22,.08)]
    for path,ra,rb in paths: _branch_path(root,path,ra,rb,bark)
    clusters=[
      (-1.55,8.05,.25,1.55,1.15,.95,1.05,.2,.4,.1,1,0),(.15,8.35,-.15,1.62,1.12,.92,1.08,-.1,.9,-.2,2,0),
      (1.65,7.60,-.20,1.50,1.08,.95,1.04,.3,-.5,.2,3,1),(-.45,6.75,.95,1.48,1.18,.92,.95,.4,.2,-.3,4,0),
      (1.40,6.40,.78,1.46,1.10,.98,.96,-.2,.7,.1,5,0),(-2.95,6.45,.15,1.52,1.14,.96,1.02,.2,-.4,.3,6,1),
      (-3.45,4.80,-.35,1.38,1.05,.96,1.08,-.3,.8,-.2,7,2),(-2.55,3.85,-.85,1.15,1.04,.92,1.02,.1,1.2,.2,8,2),
      (2.95,6.10,-.10,1.52,1.10,.96,1.04,.1,.5,-.2,9,1),(3.55,4.55,.25,1.42,1.08,.94,1.02,-.2,-.6,.3,10,0),
      (2.90,3.15,-.45,1.18,1.02,.96,1.04,.3,.4,-.1,11,2),(-1.85,6.85,-1.65,1.58,1.12,.98,1.06,-.2,1.1,.2,12,1),
      (.20,7.15,-1.85,1.65,1.15,.96,1.08,.3,-.8,-.1,13,0),(2.05,6.35,-1.65,1.52,1.10,.96,1.05,-.1,.6,.3,14,1),
      (-1.55,5.05,-2.15,1.40,1.08,.96,1.02,.2,-.9,-.2,15,2),(.45,5.15,-2.25,1.45,1.12,.94,1.06,-.3,.3,.1,16,1),
      (2.25,4.45,-1.75,1.35,1.06,.95,1.02,.1,1.4,-.2,17,2)]
    base,faces=_dodecahedron()
    for chunk in clusters: _leaf(root,chunk[:-1],leaves[chunk[-1]],base,faces)
    return root
