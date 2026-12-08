"""Swappable, upright classic-style face decals for Hero Red."""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FACE_NAMES = ('smile', 'laugh', 'wink', 'smirk', 'cool', 'evil', 'stare',
              'disbelief', 'nervous', 'sad', 'surprised', 'shocked', 'angry', 'roar')
INK = '#151210'
WHITE = '#ffffff'


def make_face(name):
    """Return a supersampled 576x512 transparent RGBA decal."""
    from hero_red import Canvas, face_image
    if name not in FACE_NAMES:
        raise ValueError(f'Unknown face: {name}')
    if name == 'shocked':
        return face_image()  # exactly the original hero_red.py texture
    c = Canvas(576, 512)
    def oval(x, y=224, rx=12, ry=25):
        c.ellipse((x-rx, y-ry, x+rx, y+ry), INK)
    def eyes():
        oval(235); oval(341)
    def curve(a,b,d,width=10,color=INK):
        c.line(c.quad(a,b,d),color,width)
    def smile():
        curve((205,304),(288,387),(371,304),11)
    def mouth(points):
        c.polygon(points,INK)
    def brows_angry():
        c.line([(199,175),(254,194)],INK,11)
        c.line([(377,175),(322,194)],INK,11)
    if name == 'smile':
        eyes(); smile()
    elif name == 'laugh':
        curve((203,224),(235,193),(265,224),10)
        curve((311,224),(341,193),(373,224),10)
        mouth(c.quad((202,292),(288,320),(374,292)) + c.quad((374,292),(365,390),(288,392))[1:] + c.quad((288,392),(211,390),(202,292))[1:])
        c.polygon([(216,303),(360,303),(350,326),(226,326)],WHITE)
    elif name == 'wink':
        oval(235)
        curve((313,224),(343,200),(372,224),10)
        curve((209,309),(281,373),(365,302),11)
        curve((358,302),(370,300),(379,309),7)
    elif name == 'smirk':
        eyes()
        curve((202,175),(226,151),(256,169),9)
        curve((207,312),(298,366),(370,294),11)
        curve((361,295),(373,289),(381,300),8)
    elif name == 'cool':
        c.line([(185,205),(391,205)],INK,14)
        c.polygon([(191,204),(282,204),(274,248),(255,259),(219,258),(198,245)],INK)
        c.polygon([(294,204),(385,204),(378,245),(357,258),(321,259),(302,248)],INK)
        c.line([(209,216),(233,211)],WHITE,5)
        c.line([(315,216),(339,211)],WHITE,5)
        curve((213,320),(306,368),(367,302),10)
    elif name == 'evil':
        brows_angry(); eyes()
        mouth(c.quad((199,298),(288,348),(377,298)) + c.quad((377,298),(352,395),(288,396))[1:] + c.quad((288,396),(224,395),(199,298))[1:])
        c.polygon([(213,310),(235,317),(241,341),(251,322),(325,322),(335,341),(342,317),(363,310),(352,340),(224,340)],WHITE)
    elif name == 'stare':
        eyes(); c.line([(214,326),(362,326)],INK,12)
    elif name == 'disbelief':
        curve((198,176),(228,142),(258,176),10)
        curve((318,176),(348,142),(378,176),10)
        eyes()
        c.polygon([(218,350),(239,306),(337,306),(358,350)],INK)
        c.polygon([(241,313),(335,313),(345,333),(230,333)],WHITE)
    elif name == 'nervous':
        curve((201,178),(227,165),(255,186),9)
        curve((321,186),(349,165),(375,178),9)
        eyes()
        c.line(c.quad((216,331),(235,310),(251,331)) + c.quad((251,331),(269,349),(287,331))[1:] + c.quad((287,331),(305,313),(323,331))[1:] + c.quad((323,331),(340,346),(360,326))[1:],INK,9)
        c.polygon(c.quad((403,166),(377,205),(382,220)) + c.quad((382,220),(390,239),(405,226))[1:] + c.quad((405,226),(414,213),(403,166))[1:],'#8dd9f3')
    elif name == 'sad':
        curve((201,184),(225,163),(255,158),9)
        curve((321,158),(351,163),(375,184),9)
        eyes()
        curve((218,354),(288,293),(358,354),11)
    elif name == 'surprised':
        oval(235,222,13,29); oval(341,222,13,29)
        c.ellipse((267,301,309,365),None,INK,10)
    elif name == 'angry':
        brows_angry(); eyes()
        c.rectangle((219,306,357,355),WHITE,INK,10)
        c.line([(220,330),(356,330)],INK,6)
        for x in (246,273,300,327): c.line([(x,308),(x,354)],INK,5)
    elif name == 'roar':
        brows_angry(); oval(235,224,13,27); oval(341,224,13,27)
        c.ellipse((218,289,358,397),INK)
        c.polygon([(233,310),(343,310),(337,330),(239,330)],WHITE)
    return c.result()


def attach_swappable_faces(head_group, default_face='smile', radius=0.585, height=0.92):
    """Create one identical front cylinder segment per expression, initially exclusive."""
    from hero_red import image_material, mesh_object
    if default_face not in FACE_NAMES:
        raise ValueError(f'Unknown default face: {default_face}')
    vertices=[]
    faces=[]
    uvs=[]
    for i in range(37):
        angle=-math.pi*.28 + math.pi*.56*i/36
        x=radius*math.sin(angle)
        y=-radius*math.cos(angle)
        vertices.extend([(x,y,-.02-height/2),(x,y,-.02+height/2)])
    for i in range(36):
        u0=i/36; u1=(i+1)/36
        faces.append((2*i,2*i+2,2*i+3,2*i+1))
        uvs.append([(u0,0),(u1,0),(u1,1),(u0,1)])
    face_map={}
    for name in FACE_NAMES:
        mat=image_material('Face '+name,make_face(name),.36,True)
        obj=mesh_object('faceArc_'+name,vertices,faces,mat,head_group,uvs)
        obj.hide_render=name!=default_face
        obj.hide_viewport=name!=default_face
        face_map[name]=obj
    return face_map


def set_face_timeline(face_map, timeline):
    """Animate both visibility flags with constant transitions at global frame numbers."""
    if not timeline:
        raise ValueError('Face timeline must not be empty')
    frames=[frame for frame, _ in timeline]
    if frames != sorted(set(frames)) or frames[0] < 1:
        raise ValueError('Face timeline frames must be distinct, increasing, and positive')
    for frame, name in timeline:
        if name not in face_map:
            raise ValueError(f'Unknown timeline face: {name}')
        for expression, obj in face_map.items():
            hidden=expression != name
            obj.hide_render=hidden
            obj.hide_viewport=hidden
            obj.keyframe_insert(data_path='hide_render', frame=frame)
            obj.keyframe_insert(data_path='hide_viewport', frame=frame)
    for obj in face_map.values():
        for curve in obj.animation_data.action.fcurves:
            for point in curve.keyframe_points:
                point.interpolation='CONSTANT'


def save_contact_sheet(out_path):
    """Composite 14 transparent faces onto a labeled 5x3 light-grey sheet."""
    width,height=320,324
    sheet=Image.new('RGBA',(5*width,3*height),'#d8dce2')
    draw=ImageDraw.Draw(sheet)
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',22)
    for i,name in enumerate(FACE_NAMES):
        x=(i%5)*width; y=(i//5)*height
        image=make_face(name).resize((300,267),Image.Resampling.LANCZOS)
        sheet.alpha_composite(image,(x+10,y+6))
        draw.text((x+width//2,y+293),name,font=font,fill=INK,anchor='mm')
    Path(out_path).parent.mkdir(parents=True,exist_ok=True)
    sheet.convert('RGB').save(out_path)
