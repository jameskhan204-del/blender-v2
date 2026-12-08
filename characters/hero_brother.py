"""Grounded R6 brother with the DONKEY cap, ported from the Three.js NPC."""
import math

import bpy
from PIL import Image, ImageDraw, ImageFont

from hero_red import Canvas, image_material, mesh_object, rounded_box, solid
from faces import attach_swappable_faces


def _hoodie_front():
    c=Canvas(512,512,'#0c0d10')
    c.rectangle((0,444,512,454),'#1f2228')
    c.rectangle((0,454,512,512),'#121317')
    c.line(c.quad((208,0),(196,98),(206,224)),'#c8ccd4',14)
    c.line(c.quad((304,0),(308,108),(304,232)),'#c8ccd4',14)
    for x,y in ((206,228),(304,236)):
        c.ellipse((x-11,y-11,x+11,y+11),'#dfe3ea')
    return c.result()


def _hoodie_back():
    c=Canvas(512,512,'#0c0d10')
    c.d.rounded_rectangle((128*c.s,-20*c.s,384*c.s,130*c.s),radius=40*c.s,outline='#1b1d23',width=8*c.s)
    c.rectangle((0,444,512,454),'#1f2228')
    return c.result()


def _arm(striped=False):
    c=Canvas(256,512,'#0c0d10')
    if striped:
        for y0,y1,col in ((422,433,'#b82e2e'),(433,444,'#e8eaef'),
                          (444,460,'#2a5da8'),(460,470,'#b83838')):
            c.rectangle((0,y0,256,y1),col)
    else:
        c.rectangle((0,464,256,470),'#1d2026')
    c.rectangle((0,470,256,512),'#d4a988')
    return c.result()


def _pants():
    c=Canvas(256,512,'#0a0b0e'); c.rectangle((0,466,256,480),'#202329')
    return c.result()


def _logo():
    scale=3
    image=Image.new('RGBA',(512*scale,128*scale),(0,0,0,0))
    draw=ImageDraw.Draw(image)
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',84*scale)
    # Uniform compression makes the entire word fit while retaining the source type weight.
    box=draw.textbbox((0,0),'DONKEY',font=font,stroke_width=6*scale)
    layer=Image.new('RGBA',(box[2]-box[0]+12*scale,128*scale),(0,0,0,0))
    ld=ImageDraw.Draw(layer)
    ld.text((6*scale-box[0],68*scale), 'DONKEY', font=font, anchor='lm',
            fill='#f4f6f8',stroke_width=6*scale,stroke_fill='#8a1b18')
    if layer.width>500*scale:
        layer=layer.resize((500*scale,128*scale),Image.Resampling.LANCZOS)
    image.alpha_composite(layer,((512*scale-layer.width)//2,0))
    return image.resize((512,128),Image.Resampling.LANCZOS)


def _head(parent,material):
    profile=[(.001,-.58),(.34,-.58),(.49,-.53),(.57,-.40),(.58,-.26),
             (.58,.26),(.57,.40),(.49,.53),(.34,.58),(.001,.58)]
    verts=[]; faces=[]
    for radius,z in profile:
        for i in range(40):
            a=2*math.pi*i/40
            verts.append((radius*math.sin(a),-radius*math.cos(a),z))
    for j in range(len(profile)-1):
        for i in range(40):
            k=(i+1)%40; faces.append((j*40+i,j*40+k,(j+1)*40+k,(j+1)*40+i))
    return mesh_object('Brother R6 Head',verts,faces,material,parent)


def _dome(parent,material):
    # Three.js hemisphere: phi 0..pi*.54; source scales x=1.02, y=.78, z=1.04.
    verts=[]; faces=[]; rings=20; sides=36
    for j in range(rings+1):
        phi=math.pi*.54*j/rings
        for i in range(sides):
            a=2*math.pi*i/sides
            verts.append((.60*1.02*math.sin(phi)*math.sin(a),
                          -.60*1.04*math.sin(phi)*math.cos(a),
                          .25+.60*.78*math.cos(phi)))
    for j in range(rings):
        for i in range(sides):
            k=(i+1)%sides; faces.append((j*sides+i,(j+1)*sides+i,(j+1)*sides+k,j*sides+k))
    return mesh_object('Brown cap dome',verts,faces,material,parent,smooth=True)


def _brim(parent,material):
    # Source BoxGeometry(1.14,.06,.50,16,1,8), explicitly curve each vertex.
    verts=[]; faces=[]; nx=16; ny=8
    for side in (-1,1):
        for j in range(ny+1):
            z=-.25+.50*j/ny; t=(z+.25)/.50
            for i in range(nx+1):
                x=-.57+1.14*i/nx
                xw=x*(1-.14*t); front=z-.36*x*x*t
                height=.25+.02+side*.03-.20*x*x-.07*t*t
                verts.append((xw,-(.55+front),height))
    layer=(nx+1)*(ny+1)
    for j in range(ny):
        for i in range(nx):
            a=j*(nx+1)+i; b=a+1; c=a+nx+2; d=a+nx+1
            faces.extend([(a,d,c,b),(a+layer,b+layer,c+layer,d+layer)])
    for i in range(nx):
        for row in (0,ny):
            a=row*(nx+1)+i; b=a+1; faces.append((a,b,b+layer,a+layer))
    for j in range(ny):
        for col in (0,nx):
            a=j*(nx+1)+col; b=a+nx+1; faces.append((a,b,b+layer,a+layer))
    return mesh_object('Red curved cap brim',verts,faces,material,parent,smooth=True)


def _logo_mesh(parent,material):
    # Wrapped over the crown's true elliptical surface, offset to avoid clipping.
    # The crown's natural slope tilts the decal back; its front is -Y.
    verts=[]; faces=[]; uv=[]; segments=32; rows=4
    for row in range(rows+1):
        t=row/rows; z=.10+.24*t
        radius=math.sqrt(max(0,1-(z/.468)**2))
        for i in range(segments+1):
            a=-math.pi*.26+math.pi*.52*i/segments
            verts.append(((.612*radius+.012)*math.sin(a),
                          -(.624*radius+.012)*math.cos(a),.25+z))
    for j in range(rows):
        for i in range(segments):
            a=j*(segments+1)+i; b=a+1; d=(j+1)*(segments+1)+i
            faces.append((a,b,d+1,d))
            uv.append([(i/segments,j/rows),((i+1)/segments,j/rows),
                       ((i+1)/segments,(j+1)/rows),(i/segments,(j+1)/rows)])
    return mesh_object('DONKEY curved cap lettering',verts,faces,material,parent,uv,smooth=True)


def build_hero_brother(location=(0,0,0),rot_z=0.0,default_face='smile',name='HeroBrother'):
    root=bpy.data.objects.new(name,None); bpy.context.collection.objects.link(root)
    root.scale=(.35,.35,.35); root.location=(location[0],location[1],location[2]-.005*.35)
    root.rotation_euler.z=rot_z
    black=solid(name+' black','#0c0d10',.48)
    hands=solid(name+' tan hands','#d4a988',.44)
    head=solid(name+' off-white head','#e5e7eb',.36,.02)
    brown=solid(name+' cap brown','#3c3026',.66)
    red=solid(name+' cap red','#a42622',.58)
    front=image_material(name+' hoodie front',_hoodie_front(),.50)
    back=image_material(name+' hoodie back',_hoodie_back(),.50)
    plain=image_material(name+' plain sleeve',_arm(),.50)
    striped=image_material(name+' striped sleeve',_arm(True),.50)
    pants=image_material(name+' black pants',_pants(),.50)
    label=image_material(name+' DONKEY label',_logo(),.45,True)
    for x in (-.5,.5):
        rounded_box('Brother leg',(.988,1.99,.988),(x,1,0),[pants,pants,pants,pants,black,black],root)
    rounded_box('Brother hoodie',(1.99,1.99,.99),(0,3,0),[front,back,black,black,black,black],root)
    for x,mat,side in ((-1.5,plain,'Right'),(1.5,striped,'Left')):
        rounded_box('Brother '+side+' arm',(.99,1.99,.99),(x,3,0),[mat,mat,mat,mat,black,hands],root)
    head_group=bpy.data.objects.new(name+' headGroup',None)
    bpy.context.collection.objects.link(head_group); head_group.parent=root; head_group.location=(0,0,4.58)
    _head(head_group,head)
    face_map=attach_swappable_faces(head_group,default_face=default_face)
    _dome(head_group,brown); _brim(head_group,red); _logo_mesh(head_group,label)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=.06,depth=.035,location=(0,0,.25+.47))
    button=bpy.context.object; button.name='Red cap button'; button.parent=head_group; button.data.materials.append(red)
    return {'root':root,'head_group':head_group,'face_map':face_map}
