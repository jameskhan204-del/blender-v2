"""Procedural Blender port of the supplied Three.js R6 character."""
import io
import math
import tempfile
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFont
from faces import attach_swappable_faces

PI = math.pi


def mapped(p):
    """Three.js (x,y,z) -> Blender (x,-z,y), without changing proportions."""
    return Vector((p[0], -p[2], p[1]))


def rgb(value):
    values = [int(value[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in values) + (1,)


def solid(name, color, roughness, metallic=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = rgb(color)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = rgb(color)
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    return mat


class Canvas:
    """Pillow canvas, supersampled for smooth contours and legible text."""
    def __init__(self, w, h, color=(0, 0, 0, 0)):
        self.w, self.h, self.s = w, h, 3
        self.im = Image.new('RGBA', (w * self.s, h * self.s), color)
        self.d = ImageDraw.Draw(self.im, 'RGBA')

    def coords(self, seq):
        return [(round(x * self.s), round(y * self.s)) for x, y in seq]

    def rectangle(self, box, fill, outline=None, width=1):
        a, b = self.coords([(box[0], box[1]), (box[2], box[3])])
        self.d.rectangle((*a, *b), fill=fill, outline=outline, width=round(width * self.s))

    def ellipse(self, box, fill=None, outline=None, width=1):
        a, b = self.coords([(box[0], box[1]), (box[2], box[3])])
        self.d.ellipse((*a, *b), fill=fill, outline=outline, width=round(width * self.s))

    def line(self, pts, fill, width):
        self.d.line(self.coords(pts), fill=fill, width=round(width * self.s), joint='curve')
        radius = width / 2
        for x, y in (pts[0], pts[-1]):
            self.ellipse((x-radius, y-radius, x+radius, y+radius), fill)

    def polygon(self, pts, fill):
        self.d.polygon(self.coords(pts), fill=fill)

    def quad(self, a, b, c, n=32):
        return [((1-t)**2*a[0]+2*(1-t)*t*b[0]+t*t*c[0],
                 (1-t)**2*a[1]+2*(1-t)*t*b[1]+t*t*c[1]) for t in (i/n for i in range(n+1))]

    def arc(self, x, y, r, start, end, color, width):
        self.line([(x+r*math.cos(start+(end-start)*i/40), y+r*math.sin(start+(end-start)*i/40)) for i in range(41)], color, width)

    def text(self, xy, text, size, color, anchor):
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', size * self.s)
        self.d.text((round(xy[0]*self.s), round(xy[1]*self.s)), text, font=font, fill=color, anchor=anchor)

    def result(self):
        return self.im.resize((self.w, self.h), Image.Resampling.LANCZOS)


def face_image():
    c = Canvas(576, 512)
    c.line(c.quad((206,168),(234,162),(254,152)), '#3c1610', 5)
    c.line(c.quad((370,168),(342,162),(322,152)), '#3c1610', 5)
    for i, ex in enumerate((236, 340)):
        c.ellipse((ex-32,183,ex+32,265), '#ffffff', '#1b120e', 5.5)
        px = ex + (4 if i == 0 else -6)
        c.ellipse((px-7.5,218.5,px+7.5,237.5), '#140f0d')
        c.ellipse((px-4.5,221.7,px+.1,226.3), '#ffffff')
        c.arc(ex + (-12 if i == 0 else 12), 265, 9, 1.2 if i == 0 else .7, 2.4 if i == 0 else 1.9, (35,22,16,115), 2.8)
    outline = c.quad((234,360),(240,314),(288,314)) + c.quad((288,314),(336,314),(342,360))[1:] + c.quad((342,360),(288,367),(234,360))[1:]
    c.polygon(outline, '#5a1417')
    # Reproduce the canvas clipping path for the teeth and tongue.
    mask = Image.new('L', c.im.size, 0)
    ImageDraw.Draw(mask).polygon(c.coords(outline), fill=255)
    inside = Canvas(576, 512)
    inside.polygon([(232,314),(344,314),(344,330)] + inside.quad((344,330),(288,324),(232,330))[1:], '#ffffff')
    inside.ellipse((256,343,320,369), '#a82a2e')
    inside.rectangle((262,354,340,365), '#f2f2f2')
    c.im.paste(inside.im, (0,0), Image.composite(inside.im.getchannel('A'), Image.new('L', c.im.size, 0), mask))
    c.d = ImageDraw.Draw(c.im, 'RGBA')
    c.line(outline, '#1b120e', 6)
    return c.result()


def jacket_image():
    c = Canvas(512,512,'#111216')
    c.ellipse((184,-72,328,72), '#dcdfe5')
    c.arc(256,0,68,.1*PI,.9*PI,'#9ea4ae',8)
    c.text((256,204),'DONT MESS',66,'#cfd3da','mm')
    c.text((44,288),'WITH ME',66,'#cfd3da','lm')
    c.ellipse((370,246,450,326),'#a31419','#6b0a0e',4)
    for x in (396,424): c.ellipse((x-10.5,270.5,x+10.5,297.5),'#eef0f4')
    for x in (400,420): c.ellipse((x-5,277.5,x+5,292.5),'#180708')
    c.polygon([(382,264),(438,264),(410,284)],'#a31419')
    c.arc(410,309,11,1.18*PI,1.82*PI,'#4a080b',4.5)
    c.line([(56,360),(94,428)],'#adb2bc',12)
    c.line([(456,360),(418,428)],'#adb2bc',12)
    c.rectangle((0,454,512,512),'#0c0d10')
    for y in (466,486): c.rectangle((0,y,512,y+9),'#e4e7ec')
    return c.result()


def jacket_back_image():
    c = Canvas(256,512,'#111216')
    for y in (466,486): c.rectangle((0,y,256,y+9),'#e4e7ec')
    return c.result()


def sleeve_image():
    c = Canvas(256,512,'#e2e5ea')
    # The four translucent folds from the original canvas, composited over white.
    layer = Canvas(256,512)
    for a,b,d in [((0,120),(90,160),(0,220)),((256,170),(155,220),(256,285)),((0,290),(105,330),(0,390)),((256,330),(165,368),(256,412))]:
        layer.polygon(layer.quad(a,b,d),(130,138,150,71))
    c.im.alpha_composite(layer.im)
    c.d = ImageDraw.Draw(c.im,'RGBA')
    c.rectangle((0,422,256,468),'#121316')
    for y in (434,450): c.rectangle((0,y,256,y+8),'#eceef2')
    c.rectangle((0,468,256,512),'#dfa56f')
    return c.result()


def cargo_image(front=False, outer=False):
    c = Canvas(256,512,'#2d3037')
    # Canvas linear gradient: dark at edges, subtle highlight at center.
    pix = c.im.load()
    for x in range(256*c.s):
        t = x/(256*c.s-1)
        if t <= .5:
            a = t*2; col = tuple(round((1-a)*base*(1-.22) + a*(base*.94+255*.06)) for base in (45,48,55))
        else:
            a = (t-.5)*2; col = tuple(round((1-a)*(base*.94+255*.06) + a*base*(1-.22)) for base in (45,48,55))
        c.d.line([(x,0),(x,426*c.s)],fill=col+(255,))
    c.rectangle((4,4,252,422),None,'#121317',5)
    if front:
        c.line([(0,18),(256,18)],'#121317',5)
        c.arc(24,18,56,0,.48*PI,'#121317',5)
        c.arc(232,18,56,.52*PI,PI,'#121317',5)
        c.line(c.quad((22,342),(128,362),(234,342)),'#14161b',4)
    if outer:
        c.rectangle((54,152,202,286),'#262930','#121317',5)
        c.rectangle((48,146,208,186),'#2f333c','#121317',5)
    c.rectangle((0,426,256,488),'#121317')
    if front:
        for y in (442,458,474):
            c.line([(76,y),(180,y)],'#e8eaef',7)
            for x in (72,184): c.ellipse((x-4,y-4,x+4,y+4),'#ffffff')
    c.rectangle((0,488,256,512),'#eceef2')
    return c.result()


def image_material(name, image, roughness, transparent=False):
    # Load PNG to preserve Pillow's top-down sRGB pixels; Blender UV v=1 is top.
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / 'texture.png'
        image.save(file)
        teximage = bpy.data.images.load(str(file), check_existing=False)
        teximage.name = name
        teximage.pack()
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Roughness'].default_value = roughness
    tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = teximage
    mat.node_tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    if transparent:
        mat.node_tree.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
    return mat


def mesh_object(name, vertices, faces, mat, root, uvs=None, smooth=True):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = root
    if isinstance(mat, list):
        for m in mat: mesh.materials.append(m)
    else: mesh.materials.append(mat)
    for poly in mesh.polygons: poly.use_smooth = smooth
    if uvs is not None:
        uv = mesh.uv_layers.new(name='UVMap')
        for poly, coords in zip(mesh.polygons, uvs):
            for li, co in zip(poly.loop_indices, coords): uv.data[li].uv = co
    return obj


def rounded_box(name, size, center, mats, root):
    # Blender front is -Y: each vertical face maps image top to v=1.
    w, h, d = size
    x,y,z = mapped(center)
    x0,x1=x-w/2,x+w/2; y0,y1=y-d/2,y+d/2; z0,z1=z-h/2,z+h/2
    vs = [(x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1),
          (x0,y1,z0),(x1,y1,z0),(x1,y1,z1),(x0,y1,z1)]
    # front, back, left, right, top, bottom; each has its own material and UV.
    faces = [(0,1,2,3),(5,4,7,6),(4,0,3,7),(1,5,6,2),(3,2,6,7),(4,5,1,0)]
    uv = [[(0,0),(1,0),(1,1),(0,1)]] * 6
    obj = mesh_object(name,vs,faces,mats,root,uv,False)
    for i,p in enumerate(obj.data.polygons): p.material_index=i
    bevel=obj.modifiers.new('RoundedBox 0.032','BEVEL')
    bevel.width=.032; bevel.segments=3
    return obj


def r6_head(root, mat):
    profile = [(0.001,-0.58),(0.34,-0.58),(0.49,-0.53),(0.57,-0.40),
               (0.58,-0.26),(0.58,0.26),(0.57,0.40),(0.49,0.53),
               (0.34,0.58),(0.001,0.58)]
    verts=[]; faces=[]
    for radius, height in profile:
        for i in range(40):
            a=2*PI*i/40
            verts.append(mapped((radius*math.sin(a),height+4.58,radius*math.cos(a))))
    for j in range(len(profile)-1):
        for i in range(40):
            nxt=(i+1)%40
            faces.append((j*40+i,j*40+nxt,(j+1)*40+nxt,(j+1)*40+i))
    return mesh_object('R6 Head',verts,faces,mat,root)


def face_arc(root, mat):
    verts=[]; faces=[]; uvs=[]
    for i in range(37):
        a=-PI*.28 + PI*.56*i/36
        for z in (-.48,.44):
            verts.append(mapped((.585*math.sin(a),4.58+z,.585*math.cos(a))))
    for i in range(36):
        u0=i/36; u1=(i+1)/36
        faces.append((2*i,2*i+2,2*i+3,2*i+1))
        uvs.append([(u0,0),(u1,0),(u1,1),(u0,1)])
    return mesh_object('Face Arc',verts,faces,mat,root,uvs)


def catmull_point(points, t):
    """Three CatmullRomCurve3 default centripetal interpolation, endpoints included."""
    p=(len(points)-1)*t
    i=math.floor(p); weight=p-i
    if weight == 0 and i == len(points)-1: i-=1; weight=1
    p1=points[i]; p2=points[i+1]
    p0=points[i-1] if i>0 else 2*points[0]-points[1]
    p3=points[i+2] if i+2<len(points) else 2*points[-1]-points[-2]
    dt0=(p0-p1).length_squared**.25
    dt1=(p1-p2).length_squared**.25
    dt2=(p2-p3).length_squared**.25
    if dt1 < 1e-4: dt1=1
    if dt0 < 1e-4: dt0=dt1
    if dt2 < 1e-4: dt2=dt1
    m1=((p1-p0)/dt0-(p2-p0)/(dt0+dt1)+(p2-p1)/dt1)*dt1
    m2=((p2-p1)/dt1-(p3-p1)/(dt1+dt2)+(p3-p2)/dt2)*dt1
    w=weight; w2=w*w; w3=w2*w
    return (2*w3-3*w2+1)*p1 + (w3-2*w2+w)*m1 + (-2*w3+3*w2)*p2 + (w3-w2)*m2


def blade(root, points, width, thickness, mat, name):
    pts=[Vector(v) for v in points]; rings=[]; segs=16
    for i in range(segs+1):
        t=i/segs; p=catmull_point(pts,t)
        tan=(catmull_point(pts,min(1,t+.0001))-catmull_point(pts,max(0,t-.0001))).normalized()
        out=(p-Vector((0,.12,0))).normalized()
        side=tan.cross(out)
        if side.length_squared < .0004: side=Vector((1,0,0))
        side.normalize(); norm=side.cross(tan).normalized()
        prof=max(.002,(.55+.65*math.sin(t**.72*PI))*max(0,1-t)**.72)
        w=width*prof; th=thickness*prof
        rings.append([p+norm*th,p+side*w,p-norm*(th*.55),p-side*w])
    verts=[]; faces=[]
    for f in range(4):
        base=len(verts)
        for ring in rings:
            for v in (ring[f],ring[(f+1)%4]): verts.append(mapped((v.x,v.y+4.58,v.z)))
        for i in range(segs):
            a=base+i*2
            faces.extend([(a,a+1,a+2),(a+1,a+3,a+2)])
    return mesh_object(name,verts,faces,mat,root)


def rot_xyz(x,y,z):
    return Matrix.Rotation(x,3,'X') @ Matrix.Rotation(y,3,'Y') @ Matrix.Rotation(z,3,'Z')


def transformed_mesh(name, points, faces, mat, root, rotate, translate):
    return mesh_object(name,[mapped(rotate @ Vector(v)+Vector(translate)) for v in points],faces,mat,root)


def torus(name, major, minor, radial, tubular, arc, mat, root, rot, pos):
    vs=[]; fs=[]
    for i in range(tubular+1):
        u=arc*i/tubular
        for j in range(radial+1):
            v=2*PI*j/radial
            vs.append(((major+minor*math.cos(v))*math.cos(u),(major+minor*math.cos(v))*math.sin(u),minor*math.sin(v)))
    for i in range(tubular):
        for j in range(radial):
            a=i*(radial+1)+j; b=(i+1)*(radial+1)+j
            fs.append((a,b,b+1,a+1))
    return transformed_mesh(name,vs,fs,mat,root,rot,pos)


def cylinder(name, top, bottom, height, segs, mat, root, rot, pos):
    vs=[]; fs=[]
    for y,r in [(-height/2,bottom),(height/2,top)]:
        for i in range(segs):
            a=2*PI*i/segs; vs.append((r*math.sin(a),y,r*math.cos(a)))
    for i in range(segs):
        j=(i+1)%segs; fs.append((i,j,j+segs,i+segs))
    fs += [tuple(reversed(range(segs))),tuple(range(segs,segs*2))]
    return transformed_mesh(name,vs,fs,mat,root,rot,pos)


def build_hero_red():
    root=bpy.data.objects.new('Hero_Red',None)
    bpy.context.collection.objects.link(root)
    root.scale=(.35,.35,.35)
    # Source feet end at y=.005; move them exactly onto the ground.
    root.location.z=-.005*.35
    skin=solid('Skin #dfa56f','#dfa56f',.44)
    red=solid('Hair main #a2211a','#a2211a',.38)
    bright=solid('Hair bright #c22f24','#c22f24',.34)
    dark=solid('Hair dark #62120d','#62120d',.46)
    black=solid('Jacket black','#111216',.56)
    white=solid('Sleeve white','#e2e5ea',.52)
    sole=solid('Sole white','#eceef2',.55)
    matte=solid('Headphone matte','#1b1d22',.40,.16)
    pad=solid('Headphone pad','#101114',.72)
    accent=solid('Headphone accent','#3b404a',.28,.45)
    front=image_material('Jacket front',jacket_image(),.52)
    back=image_material('Jacket back',jacket_back_image(),.54)
    sleeve=image_material('Varsity sleeve',sleeve_image(),.52)
    legfront=image_material('Cargo front',cargo_image(True,False),.66)
    legouter=image_material('Cargo outer',cargo_image(False,True),.66)
    legplain=image_material('Cargo plain',cargo_image(False,False),.66)
    rounded_box('Left Leg',(.988,1.99,.988),(-.50,1,0),[legfront,legplain,legouter,legplain,black,sole],root)
    rounded_box('Right Leg',(.988,1.99,.988),(.50,1,0),[legfront,legplain,legplain,legouter,black,sole],root)
    rounded_box('Torso',(1.99,1.99,.99),(0,3,0),[front,back,back,back,black,black],root)
    rounded_box('Left Arm',(.99,1.99,.99),(-1.50,3,0),[sleeve,sleeve,sleeve,sleeve,white,skin],root)
    rounded_box('Right Arm',(.99,1.99,.99),(1.50,3,0),[sleeve,sleeve,sleeve,sleeve,white,skin],root)
    r6_head(root,skin)
    head_group=bpy.data.objects.new('headGroup',None)
    bpy.context.collection.objects.link(head_group)
    head_group.parent=root
    head_group.location=(0,0,4.58)
    face_map=attach_swappable_faces(head_group,default_face='shocked')
    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=20, location=mapped((0,4.78,-.10)))
    cap=bpy.context.object; cap.name='Inner Hair Skull Cap'; cap.scale=(.59*1.02,.59*.94,.59*.88); cap.parent=root; cap.data.materials.append(dark)
    for poly in cap.data.polygons: poly.use_smooth=True
    group_pos=Vector((0,4.02,.04))
    torus('Headphone Band',.56,.075,14,32,PI*1.12,matte,root,rot_xyz(PI/2+.14,0,PI-.19),group_pos+Vector((0,.06,-.02)))
    for side in (-1,1):
        cr=rot_xyz(.18,-side*.42,side*.22)
        cp=group_pos+Vector((side*.50,-.06,.36))
        cylinder('Ear Cup',.22,.24,.14,24,matte,root,cr @ rot_xyz(0,0,PI/2),cp)
        torus('Ear Accent',.16,.018,10,24,2*PI,accent,root,cr @ rot_xyz(0,PI/2,0),cp+cr@Vector((side*.072,0,0)))
        torus('Ear Pad',.17,.068,12,24,2*PI,pad,root,cr @ rot_xyz(0,PI/2,0),cp+cr@Vector((-side*.07,0,0)))
    def fluffy(angle,sweep,arch,drop,flare,width,thick,mat,crown=.64):
        ca=math.cos(angle); sa=math.sin(angle)
        ca2=math.cos(angle+sweep); sa2=math.sin(angle+sweep)
        ca3=math.cos(angle+sweep*1.35); sa3=math.sin(angle+sweep*1.35)
        pts=[(sa*.04,crown,ca*.04),
             (sa*(.44+arch*.35),crown+.05,ca*(.44+arch*.35)),
             (sa2*(.64+arch*.65),crown*.5+drop*.5+.06,ca2*(.64+arch*.65)),
             (sa3*(.60+flare),drop,ca3*(.60+flare))]
        blade(root,pts,width,thick,mat,'Hair Blade')
    for a,s,arch,drop,flare,w,t,m in [
        (.02,-.10,.06,.20,.06,.16,.045,bright),(-.26,-.14,.08,.18,.08,.17,.048,red),
        (.28,.14,.08,.18,.08,.17,.048,red),(-.56,-.18,.12,.08,.14,.19,.050,bright),
        (.58,.18,.12,.08,.14,.19,.050,dark),(-.88,-.16,.16,-.14,.22,.20,.052,red),
        (.90,.16,.16,-.14,.22,.20,.052,bright)]: fluffy(a,s,arch,drop,flare,w,t,m)
    outer=[-1.20,-1.52,-1.85,-2.18,-2.52,-2.86,3.14,2.84,2.50,2.16,1.82,1.50,1.18]
    for i,a in enumerate(outer):
        sign=-1 if a<0 else 1; is_side=abs(a)<2
        fluffy(a,sign*(.14 if is_side else .08),.26 if is_side else .20,-.12 if is_side else -.26,.30 if is_side else .24,.22,.055,[bright,red,dark][i%3],.65)
    inner=[-.72,-1.08,-1.42,-1.78,-2.14,-2.50,-2.90,2.88,2.48,2.12,1.76,1.40,1.06,.72]
    for i,a in enumerate(inner): fluffy(a,.08 if i%2==0 else -.08,.10,-.32,.12,.21,.050,dark,.60)
    for i,a in enumerate([-.42,.44,-1.10,1.15,-1.90,1.92]):
        fluffy(a,(-1 if a<0 else 1)*.24,.30,.24,.36,.17,.042,bright if i%2==0 else red,.67)
    blade(root,[(.02,.64,0),(.24,.74,-.02),(.50,.80,-.06),(.72,.88,-.08)],.11,.032,bright,'Crown Flick Right')
    blade(root,[(-.02,.64,.02),(-.26,.74,.04),(-.52,.76,.02),(-.72,.72,0)],.12,.035,red,'Crown Flick Left')
    return {'root': root, 'head_group': head_group, 'face_map': face_map}
