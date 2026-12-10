import argparse
import json
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFont

REPO_DIR = os.path.dirname(os.path.abspath(__file__))
if REPO_DIR not in sys.path:
    sys.path.insert(0, REPO_DIR)

# HERO = Exact Roblox Boy 3D Model (ai_studio_code_(13).html -> hero_red.py in repo)
from hero_red import build_hero_red
# GIRLFRIEND = Detailed Roblox Girlfriend model from repo
from characters.hero_gf import build_hero_gf

FPS = 30
TEX_DIR = "/tmp/ep7_v5_tex"
os.makedirs(TEX_DIR, exist_ok=True)


def sec(s):
    return max(1, int(round(s * FPS)) + 1)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def shade_smooth(obj):
    if obj and obj.type == "MESH" and obj.data:
        for poly in obj.data.polygons:
            poly.use_smooth = True


def make_mat(name, rgba, rough=0.40, metallic=0.0, emit=0.0, use_ao=False):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if use_ao:
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 8
        ao.inputs["Distance"].default_value = 0.8
        ao.inputs["Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 0.45
        mix.inputs["A"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
        nt.links.new(ao.outputs["AO"], mix.inputs["B"])
        nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
    if emit > 0.0:
        bsdf.inputs["Emission Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_image_mat(name, img_path, emit=0.40, rough=0.36, metallic=0.05, alpha_blend=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(img_path)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if emit > 0.0:
        bsdf.inputs["Emission Strength"].default_value = emit
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    if alpha_blend:
        nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_gym_floor_mat(name="GymHardwoodFloor"):
    """Xenost Floor Upgrade: Glossy staggered wood planks, roughness=0.25, crisp dark plank lines, soft reflection."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Staggered hardwood plank grid (long planks along X, narrow plank strips along Y)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.75, 4.2, 1.0)

    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.5
    brick.offset_frequency = 2
    brick.squash = 1.0
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.024
    brick.inputs["Mortar Smooth"].default_value = 0.12
    brick.inputs["Bias"].default_value = 0.0
    brick.inputs["Brick Width"].default_value = 1.0
    brick.inputs["Row Height"].default_value = 0.25
    brick.inputs["Color1"].default_value = (0.88, 0.56, 0.23, 1.0)
    brick.inputs["Color2"].default_value = (0.74, 0.43, 0.15, 1.0)
    brick.inputs["Mortar"].default_value = (0.24, 0.11, 0.03, 1.0)

    # Subtle longitudinal wood grain variation
    mp_grain = nt.nodes.new("ShaderNodeMapping")
    mp_grain.inputs["Scale"].default_value = (1.5, 28.0, 1.0)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 6.0
    noise.inputs["Detail"].default_value = 4.0

    mix_grain = nt.nodes.new("ShaderNodeMix")
    mix_grain.data_type = "RGBA"
    mix_grain.blend_type = "MULTIPLY"
    mix_grain.inputs["Factor"].default_value = 0.16

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.9
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.52

    # Glossy gymnasium varnish (roughness 0.25 + clearcoat sheen for soft player reflections!)
    bsdf.inputs["Roughness"].default_value = 0.25
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.72
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.35
        bsdf.inputs["Coat Roughness"].default_value = 0.14

    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], brick.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], mp_grain.inputs["Vector"])
    nt.links.new(mp_grain.outputs["Vector"], noise.inputs["Vector"])

    nt.links.new(brick.outputs["Color"], mix_grain.inputs["A"])
    nt.links.new(noise.outputs["Color"], mix_grain.inputs["B"])
    nt.links.new(mix_grain.outputs["Result"], mix_ao.inputs["A"])
    nt.links.new(ao.outputs["AO"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def load_font(size):
    for p in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def render_sign_png(filename, lines, bg=(18, 24, 38), border=(245, 195, 42), colors=None, size=(1024, 512), glossy_grad=True):
    path = os.path.join(TEX_DIR, filename)
    img = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(img)
    W, H = size
    if glossy_grad:
        for y in range(H):
            t = y / max(1, H - 1)
            boost = int(28 * math.sin(t * math.pi))
            col_row = tuple(min(255, c + boost) for c in bg)
            d.line([(0, y), (W, y)], fill=col_row)
    d.rectangle([10, 10, W - 10, H - 10], outline=border, width=22)
    d.rectangle([36, 36, W - 36, H - 36], outline=border, width=5)
    n = len(lines)
    y_step = (H - 92) // max(1, n)
    for i, (txt, fsize) in enumerate(lines):
        font = load_font(fsize)
        col = colors[i] if (colors and i < len(colors)) else (255, 255, 255)
        bbox = d.textbbox((0, 0), txt, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x = (W - tw) // 2
        y = 46 + i * y_step + max(0, (y_step - th) // 2)
        d.text((x + 5, y + 5), txt, font=font, fill=(10, 12, 18))
        d.text((x, y), txt, font=font, fill=col)
    img.save(path)
    return path


def add_box(name, loc, scale, mat, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj


def add_rounded_box(name, loc, dims, mats, rot=(0, 0, 0), parent=None, radius=0.022):
    """Exact RoundedBoxGeometry equivalent (with per-face UV mapping for front/back/side textures)."""
    dx, dy, dz = dims
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= dx
        v.co.y *= dy
        v.co.z *= dz

    # Assign face material slots: 0=+X(left), 1=-X(right), 2=+Z(top), 3=-Z(bot), 4=-Y(front), 5=+Y(back)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        n = f.normal
        if n.x > 0.5:
            f.material_index = 0
        elif n.x < -0.5:
            f.material_index = 1
        elif n.z > 0.5:
            f.material_index = 2
        elif n.z < -0.5:
            f.material_index = 3
        elif n.y < -0.5:
            f.material_index = 4
        else:
            f.material_index = 5

        for loop in f.loops:
            co = loop.vert.co
            if abs(n.y) > 0.5:
                u = (co.x / dx) + 0.5
                if n.y > 0.5:
                    u = 1.0 - u
                v_c = (co.z / dz) + 0.5
            elif abs(n.x) > 0.5:
                u = (co.y / dy) + 0.5
                v_c = (co.z / dz) + 0.5
            else:
                u = (co.x / dx) + 0.5
                v_c = (co.y / dy) + 0.5
            loop[uv_layer].uv = (u, v_c)

    if radius > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(radius, min(dims) * 0.15), segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = rot
    if isinstance(mats, (list, tuple)):
        for m in mats:
            obj.data.materials.append(m)
    else:
        for _ in range(6):
            obj.data.materials.append(mats)
    shade_smooth(obj)
    if parent:
        obj.parent = parent
    return obj


def add_r6_head(name, loc, mat, scale=1.0, parent=None):
    """Exact 1:1 LatheGeometry R6 Roblox head profile from ai_studio_code (11).html."""
    pts = [
        (0.001, -0.58), (0.34, -0.58), (0.49, -0.53), (0.57, -0.40),
        (0.58, -0.26),  (0.58,  0.26), (0.57,  0.40), (0.49,  0.53),
        (0.34,  0.58),  (0.001, 0.58)
    ]
    segs = 36
    bm = bmesh.new()
    rings = []
    for r, z in pts:
        ring = []
        for s_i in range(segs):
            ang = 2.0 * math.pi * s_i / segs
            v = bm.verts.new((r * scale * math.cos(ang), r * scale * math.sin(ang), z * scale))
            ring.append(v)
        rings.append(ring)
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for s_i in range(segs):
            sn = (s_i + 1) % segs
            bm.faces.new((r0[s_i], r0[sn], r1[sn], r1[s_i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = loc
    obj.data.materials.append(mat)
    shade_smooth(obj)
    if parent:
        obj.parent = parent
    return obj


def add_curved_decal_arc(name, loc, radius, height, span_rad, img_path, rot=(0, 0, 0), parent=None, emit=0.05):
    """Exact curved CylinderGeometry decal facing -Y (for R6 faces and curved DONKEY cap logo)."""
    segs = 28
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    bot_v, top_v = [], []
    for i in range(segs + 1):
        u = i / segs
        # Facing -Y: angle centered at -pi/2
        ang = -math.pi * 0.5 - span_rad * 0.5 + u * span_rad
        x = radius * math.cos(ang)
        y = radius * math.sin(ang)
        bot_v.append(bm.verts.new((x, y, -height * 0.5)))
        top_v.append(bm.verts.new((x, y,  height * 0.5)))
    for i in range(segs):
        f = bm.faces.new((bot_v[i], bot_v[i + 1], top_v[i + 1], top_v[i]))
        u0, u1 = i / segs, (i + 1) / segs
        uvs = [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)]
        for lp, uv in zip(f.loops, uvs):
            lp[uv_layer].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(make_image_mat(name + "_Mat", img_path, emit=emit, rough=0.34, alpha_blend=True))
    shade_smooth(obj)
    if parent:
        obj.parent = parent
    return obj


def add_cyl(name, loc, rad, depth, mat, rot=(0, 0, 0), verts=28, parent=None, smooth=True):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=rad, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    if smooth:
        shade_smooth(obj)
    if parent:
        obj.parent = parent
    return obj


def add_cone(name, loc, r1, r2, depth, mat, rot=(0, 0, 0), verts=28, parent=None):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    shade_smooth(obj)
    if parent:
        obj.parent = parent
    return obj


def add_sphere(name, loc, rad, mat, scale=(1, 1, 1), parent=None, smooth=True):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=rad, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    if smooth:
        shade_smooth(obj)
    if parent:
        obj.parent = parent
    return obj


def add_torus(name, loc, major_r, minor_r, mat, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=major_r, minor_radius=minor_r, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    shade_smooth(obj)
    if parent:
        obj.parent = parent
    return obj


def add_sign_panel(name, loc, width, height, img_path, rot=(0, 0, 0), parent=None, backing_mat=None, emit=0.55):
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    root.location = loc
    root.rotation_euler = rot
    if parent:
        root.parent = parent
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, -0.022, 0), rotation=(math.pi / 2, 0, 0))
    pl = bpy.context.active_object
    pl.name = name + "_Face"
    pl.scale = (width, height, 1.0)
    pl.data.materials.append(make_image_mat(name + "_Mat", img_path, emit=emit))
    pl.parent = root
    if backing_mat:
        add_box(name + "_Back", (0, 0.024, 0), (width + 0.08, 0.05, height + 0.08), backing_mat, parent=root)
    return root


# =============================================================================
# EXACT 1:1 BLENDER PORT OF ai_studio_code (11).html ("Roblox Donkey Cap NPC")
# =============================================================================
def render_roblox_face_png(filename, style="smile"):
    path = os.path.join(TEX_DIR, filename)
    img = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ink = (20, 20, 22, 255)
    white = (252, 252, 255, 255)
    mouth_bg = (36, 12, 16, 255)
    tongue = (224, 68, 86, 255)

    if style == "smile":
        # Exact classic Roblox smile from ai_studio_code (11).html
        d.ellipse([211, 164, 237, 224], fill=ink)
        d.ellipse([275, 164, 301, 224], fill=ink)
        d.arc([192, 240, 320, 368], start=12, end=168, fill=ink, width=18)
    elif style == "smug":
        d.ellipse([210, 174, 238, 224], fill=ink)
        d.ellipse([274, 174, 302, 224], fill=ink)
        d.line([(196, 152), (244, 166)], fill=ink, width=14)
        d.line([(268, 166), (316, 152)], fill=ink, width=14)
        d.arc([205, 256, 322, 344], start=18, end=142, fill=ink, width=16)
    elif style == "roar":
        # Open-mouth yell for PA mic beat (M4: stays open mouth for whole yell!)
        d.ellipse([206, 158, 240, 222], fill=ink)
        d.ellipse([272, 158, 306, 222], fill=ink)
        d.line([(194, 136), (242, 152)], fill=ink, width=14)
        d.line([(318, 136), (270, 152)], fill=ink, width=14)
        d.rounded_rectangle([196, 266, 316, 376], radius=36, fill=mouth_bg, outline=ink, width=10)
        d.rectangle([212, 274, 300, 300], fill=white)
        d.ellipse([222, 328, 290, 370], fill=tongue)
    elif style == "laugh":
        # Happy squinting laughing eyes + wide open grin
        d.arc([196, 172, 246, 222], start=195, end=345, fill=ink, width=14)
        d.arc([266, 172, 316, 222], start=195, end=345, fill=ink, width=14)
        d.chord([184, 248, 328, 376], start=0, end=180, fill=mouth_bg, outline=ink, width=10)
        d.rectangle([198, 268, 314, 296], fill=white)
        d.ellipse([222, 326, 290, 368], fill=tongue)
    img.save(path)
    return path


def build_donkey_cap_brother(name="BrotherDonkeyCap"):
    """Exact 1:1 bpy port of ai_studio_code (11).html (Roblox Donkey Cap NPC 3D Model)."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)

    # 1. Hoodie front texture (black #0c0d10 + waist hem + two white drawstrings with aglet tips)
    p_hf = os.path.join(TEX_DIR, "donkey_hoodie_front.png")
    img = Image.new("RGB", (512, 512), (12, 13, 16))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 444, 512, 454], fill=(31, 34, 40))
    d.rectangle([0, 454, 512, 512], fill=(18, 19, 23))
    d.line([(208, 0), (200, 110), (206, 224)], fill=(200, 204, 212), width=14)
    d.line([(304, 0), (308, 115), (304, 232)], fill=(200, 204, 212), width=14)
    d.ellipse([195, 217, 217, 239], fill=(223, 227, 234))
    d.ellipse([293, 225, 315, 247], fill=(223, 227, 234))
    img.save(p_hf)

    # 2. Hoodie back texture
    p_hb = os.path.join(TEX_DIR, "donkey_hoodie_back.png")
    img = Image.new("RGB", (512, 512), (12, 13, 16))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([128, -20, 384, 130], radius=40, outline=(27, 29, 35), width=8)
    d.rectangle([0, 444, 512, 454], fill=(31, 34, 40))
    img.save(p_hb)

    # 3. Plain right arm texture (black sleeve + tan hand #d4a988)
    p_ap = os.path.join(TEX_DIR, "donkey_arm_plain.png")
    img = Image.new("RGB", (256, 512), (12, 13, 16))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 464, 256, 470], fill=(29, 32, 38))
    d.rectangle([0, 470, 256, 512], fill=(212, 169, 136))
    img.save(p_ap)

    # 4. Striped left arm texture (black sleeve + red/white/blue/red cuff + tan hand)
    p_as = os.path.join(TEX_DIR, "donkey_arm_striped.png")
    img = Image.new("RGB", (256, 512), (12, 13, 16))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 422, 256, 433], fill=(184, 46, 46))
    d.rectangle([0, 433, 256, 444], fill=(232, 234, 239))
    d.rectangle([0, 444, 256, 460], fill=(42, 93, 168))
    d.rectangle([0, 460, 256, 470], fill=(184, 56, 56))
    d.rectangle([0, 470, 256, 512], fill=(212, 169, 136))
    img.save(p_as)

    # 5. Black pants + sneaker trim texture
    p_pt = os.path.join(TEX_DIR, "donkey_pants.png")
    img = Image.new("RGB", (256, 512), (10, 11, 14))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 466, 256, 480], fill=(32, 35, 41))
    d.rectangle([0, 480, 256, 512], fill=(24, 26, 32))
    img.save(p_pt)

    # 6. Custom "DONKEY" cap front logo (red stroke #8a1b18 + white fill #f4f6f8)
    p_dk = os.path.join(TEX_DIR, "donkey_cap_logo.png")
    img = Image.new("RGBA", (512, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = load_font(82)
    bbox = d.textbbox((0, 0), "DONKEY", font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx, ty = (512 - tw) // 2, (128 - th) // 2 - 4
    for ox in range(-6, 7, 2):
        for oy in range(-6, 7, 2):
            d.text((tx + ox, ty + oy), "DONKEY", font=font, fill=(138, 27, 24, 255))
    d.text((tx, ty), "DONKEY", font=font, fill=(244, 246, 248, 255))
    img.save(p_dk)

    # Materials matching ai_studio_code (11).html
    m_head_w = make_mat("DonkeyHeadWhite", (0.90, 0.91, 0.92), rough=0.36)
    m_hand_t = make_mat("DonkeyHandTan", (0.83, 0.66, 0.53), rough=0.44)
    m_black = make_mat("DonkeyBlack", (0.047, 0.051, 0.063), rough=0.48)
    m_hf = make_image_mat("DonkeyHoodieFront", p_hf, emit=0.0, rough=0.50)
    m_hb = make_image_mat("DonkeyHoodieBack", p_hb, emit=0.0, rough=0.50)
    m_ap = make_image_mat("DonkeyPlainArm", p_ap, emit=0.0, rough=0.50)
    m_as = make_image_mat("DonkeyStripedArm", p_as, emit=0.0, rough=0.50)
    m_pt = make_image_mat("DonkeyPants", p_pt, emit=0.0, rough=0.50)
    m_cap_br = make_mat("DonkeyCapBrown", (0.235, 0.188, 0.149), rough=0.64)
    m_cap_rd = make_mat("DonkeyCapRed", (0.643, 0.149, 0.133), rough=0.55)

    # Build R6 parts in HTML units (height ~5.2u; ActorRig scales cleanly to target_height=1.88m!)
    # Facing -Y: viewer's left = -X (character's right arm/leg), viewer's right = +X (character's left arm/leg)
    add_rounded_box("Donkey_LegR", (-0.50, 0, 1.00), (0.988, 0.988, 1.99), [m_pt, m_pt, m_black, m_black, m_pt, m_pt], parent=root)
    add_rounded_box("Donkey_LegL", ( 0.50, 0, 1.00), (0.988, 0.988, 1.99), [m_pt, m_pt, m_black, m_black, m_pt, m_pt], parent=root)
    add_rounded_box("Donkey_Torso", (0.0, 0, 3.00), (1.99, 0.99, 1.99), [m_black, m_black, m_black, m_black, m_hf, m_hb], parent=root)
    add_rounded_box("Donkey_ArmR", (-1.50, 0, 3.00), (0.99, 0.99, 1.99), [m_ap, m_ap, m_black, m_hand_t, m_ap, m_ap], parent=root)
    add_rounded_box("Donkey_ArmL", ( 1.50, 0, 3.00), (0.99, 0.99, 1.99), [m_as, m_as, m_black, m_hand_t, m_as, m_as], parent=root)

    # Head Group (z = 4.58)
    head_group = bpy.data.objects.new("Donkey_HeadGroup", None)
    bpy.context.scene.collection.objects.link(head_group)
    head_group.parent = root
    head_group.location = (0.0, 0.0, 4.58)

    add_r6_head("Donkey_R6Head", (0, 0, 0), m_head_w, scale=1.0, parent=head_group)

    # Multi-expression faces mapped onto curved front arc (radius=0.59, facing -Y)
    face_map = {}
    for fname in ("smile", "smug", "roar", "laugh"):
        f_png = render_roblox_face_png(f"donkey_face_{fname}.png", style=fname)
        arc = add_curved_decal_arc(f"Donkey_Face_{fname}", (0, 0, -0.04), 0.592, 0.90, math.pi * 0.56, f_png, parent=head_group)
        face_map[fname] = arc

    # Exact Dark-Brown & Red-Brim "DONKEY" Cap (z = +0.25 on head_group)
    cap_group = bpy.data.objects.new("Donkey_CapGroup", None)
    bpy.context.scene.collection.objects.link(cap_group)
    cap_group.parent = head_group
    cap_group.location = (0.0, 0.0, 0.25)

    # Hemisphere dome (radius=0.60, scale=(1.02, 1.04, 0.78))
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=18, radius=0.60)
    del_verts = [v for v in bm.verts if v.co.z < -0.06]
    bmesh.ops.delete(bm, geom=del_verts, context="VERTS")
    for v in bm.verts:
        v.co.x *= 1.02
        v.co.y *= 1.04
        v.co.z *= 0.78
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_dome = bpy.data.meshes.new("DonkeyCapDomeMesh")
    bm.to_mesh(m_dome)
    bm.free()
    dome_obj = bpy.data.objects.new("Donkey_CapDome", m_dome)
    bpy.context.scene.collection.objects.link(dome_obj)
    dome_obj.data.materials.append(m_cap_br)
    shade_smooth(dome_obj)
    dome_obj.parent = cap_group

    # Red top button
    add_cyl("Donkey_CapButton", (0, 0, 0.47), 0.06, 0.035, m_cap_rd, parent=cap_group)

    # Exact Curved Red Visor/Brim facing -Y (matching vertex deformation formula from ai_studio_code (11).html!)
    bm = bmesh.new()
    nx, ny = 16, 8
    verts_top, verts_bot = [], []
    for iy in range(ny + 1):
        row_t, row_b = [], []
        tz = iy / ny  # 0 = back against cap, 1 = front tip (-Y)
        z_local = (tz - 0.5) * 0.50
        for ix in range(nx + 1):
            tx = (ix / nx - 0.5) * 1.14
            curve_z = -0.20 * tx * tx - 0.07 * tz * tz
            round_y = -(z_local - 0.36 * tx * tx * tz)  # -Y is front!
            xw = tx * (1.0 - 0.14 * tz)
            row_t.append(bm.verts.new((xw, round_y - 0.55, 0.05 + curve_z)))
            row_b.append(bm.verts.new((xw, round_y - 0.55, -0.01 + curve_z)))
        verts_top.append(row_t)
        verts_bot.append(row_b)
    for iy in range(ny):
        for ix in range(nx):
            bm.faces.new((verts_top[iy][ix], verts_top[iy][ix + 1], verts_top[iy + 1][ix + 1], verts_top[iy + 1][ix]))
            bm.faces.new((verts_bot[iy][ix], verts_bot[iy + 1][ix], verts_bot[iy + 1][ix + 1], verts_bot[iy][ix + 1]))
    # Stitch rim sides
    for ix in range(nx):
        bm.faces.new((verts_top[ny][ix], verts_bot[ny][ix], verts_bot[ny][ix + 1], verts_top[ny][ix + 1]))
        bm.faces.new((verts_top[0][ix + 1], verts_bot[0][ix + 1], verts_bot[0][ix], verts_top[0][ix]))
    for iy in range(ny):
        bm.faces.new((verts_top[iy][0], verts_top[iy + 1][0], verts_bot[iy + 1][0], verts_bot[iy][0]))
        bm.faces.new((verts_top[iy + 1][nx], verts_top[iy][nx], verts_bot[iy][nx], verts_bot[iy + 1][nx]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_brim = bpy.data.meshes.new("DonkeyCapBrimMesh")
    bm.to_mesh(m_brim)
    bm.free()
    brim_obj = bpy.data.objects.new("Donkey_CapBrim", m_brim)
    bpy.context.scene.collection.objects.link(brim_obj)
    brim_obj.data.materials.append(m_cap_rd)
    shade_smooth(brim_obj)
    brim_obj.parent = cap_group

    # Curved "DONKEY" text decal across front of brown dome
    add_curved_decal_arc("Donkey_CapLogo", (0, -0.02, 0.22), 0.625, 0.24, math.pi * 0.54, p_dk, rot=(0.20, 0, 0), parent=cap_group, emit=0.12)

    return {"root": root, "head_group": head_group, "face_map": face_map}


def set_key(obj, data_path, frame, interp="BEZIER"):
    obj.keyframe_insert(data_path=data_path, frame=frame)
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            if fc.data_path == data_path:
                for kp in fc.keyframe_points:
                    if int(round(kp.co.x)) == frame:
                        kp.interpolation = interp


def key_pose_loc_rot(obj, frame, loc=None, rot=None, scale=None, interp="BEZIER"):
    if loc is not None:
        obj.location = loc
        set_key(obj, "location", frame, interp)
    if rot is not None:
        obj.rotation_euler = rot
        set_key(obj, "rotation_euler", frame, interp)
    if scale is not None:
        obj.scale = scale
        set_key(obj, "scale", frame, interp)


def walk_descendants(obj):
    out = []
    for c in obj.children:
        out.append(c)
        out.extend(walk_descendants(c))
    return out


def set_hierarchy_hidden(obj, frame, hidden):
    for o in [obj] + walk_descendants(obj):
        o.hide_viewport = hidden
        o.hide_render = hidden
        o.keyframe_insert(data_path="hide_viewport", frame=frame)
        o.keyframe_insert(data_path="hide_render", frame=frame)


def pop_visible(obj, frame_on, frame_off=None, target_scale=(1, 1, 1)):
    if frame_on > 1:
        set_hierarchy_hidden(obj, 1, True)
        set_hierarchy_hidden(obj, frame_on - 1, True)
    set_hierarchy_hidden(obj, frame_on, False)
    key_pose_loc_rot(obj, max(1, frame_on - 1), scale=(0.001, 0.001, 0.001), interp="CONSTANT")
    key_pose_loc_rot(obj, frame_on, scale=target_scale, interp="CONSTANT")
    if frame_off is not None:
        set_hierarchy_hidden(obj, frame_off - 1, False)
        set_hierarchy_hidden(obj, frame_off, True)
        key_pose_loc_rot(obj, frame_off - 1, scale=target_scale, interp="CONSTANT")
        key_pose_loc_rot(obj, frame_off, scale=(0.001, 0.001, 0.001), interp="CONSTANT")


def world_bbox(obj):
    meshes = [obj] if obj.type == "MESH" else []
    meshes.extend([o for o in walk_descendants(obj) if o.type == "MESH"])
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for m in meshes:
        for v in m.bound_box:
            wv = m.matrix_world @ Vector(v)
            mn.x = min(mn.x, wv.x)
            mn.y = min(mn.y, wv.y)
            mn.z = min(mn.z, wv.z)
            mx.x = max(mx.x, wv.x)
            mx.y = max(mx.y, wv.y)
            mx.z = max(mx.z, wv.z)
    return mn, mx


def ensure_closed_hands(rig):
    """Rule 10: Guarantee every hand/arm mesh is 100% closed."""
    for k in ("l_arm", "r_arm"):
        pv = rig.pivots.get(k)
        if not pv:
            continue
        for obj in walk_descendants(pv):
            if obj.type != "MESH" or not obj.data:
                continue
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            boundary = [e for e in bm.edges if e.is_boundary]
            if boundary:
                bmesh.ops.holes_fill(bm, edges=boundary, sides=0)
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                bm.to_mesh(obj.data)
                obj.data.update()
            bm.free()


class ActorRig:
    def __init__(self, name, builder_dict, target_height=1.85):
        self.name = name
        self.raw_root = builder_dict["root"]
        self.head_group = builder_dict.get("head_group")
        self.face_map = builder_dict.get("face_map", {})

        self.root = bpy.data.objects.new(f"Actor_{name}", None)
        bpy.context.scene.collection.objects.link(self.root)
        self.raw_root.parent = self.root
        self.raw_root.location = (0, 0, 0)
        self.raw_root.rotation_euler = (0, 0, 0)

        bpy.context.view_layer.update()
        mn, mx = world_bbox(self.raw_root)
        h = max(0.5, mx.z - mn.z)
        s = target_height / h
        old_s = self.raw_root.scale
        self.raw_root.scale = (old_s.x * s, old_s.y * s, old_s.z * s)
        bpy.context.view_layer.update()

        mn2, _ = world_bbox(self.raw_root)
        if mn2.z < 1e8:
            self.raw_root.location.z -= mn2.z
        bpy.context.view_layer.update()

        face_y = -1.0
        for fv in self.face_map.values():
            fobj = fv[0] if isinstance(fv, (list, tuple)) else fv
            if fobj and fobj.type == "MESH" and len(fobj.data.vertices) > 0:
                avg = Vector((0, 0, 0))
                for v in fobj.data.vertices:
                    avg += fobj.matrix_world @ v.co
                avg /= len(fobj.data.vertices)
                hc = self.head_group.matrix_world.translation if self.head_group else Vector((0, 0, target_height * 0.85))
                face_y = avg.y - hc.y
                break
        if face_y > 0.01:
            self.raw_root.rotation_euler.z = math.pi
            bpy.context.view_layer.update()

        self.height = target_height
        self.limb_groups = {"l_arm": [], "r_arm": [], "l_leg": [], "r_leg": []}
        self._discover_limbs()

        self.pivots = {}
        self.hand_sockets = {}
        for k, objs in self.limb_groups.items():
            if objs:
                pv, hand_local = self._make_multi_joint_pivot(k, objs)
                self.pivots[k] = pv
                if "arm" in k and pv is not None:
                    sock = bpy.data.objects.new(f"{self.name}_{k}_HandSocket", None)
                    bpy.context.scene.collection.objects.link(sock)
                    sock.parent = pv
                    sock.location = hand_local
                    self.hand_sockets[k] = sock

        if self.head_group is not None:
            self.pivots["head"] = self._make_head_pivot(self.head_group)

        # Exact shoe grounding so feet plant dead flat on z = 0.000
        bpy.context.view_layer.update()
        leg_meshes = []
        for lk in ("l_leg", "r_leg"):
            pv = self.pivots.get(lk)
            if pv is not None:
                leg_meshes.extend([o for o in walk_descendants(pv) if o.type == "MESH" and not o.hide_render])
        if not leg_meshes:
            leg_meshes = [o for o in walk_descendants(self.root) if o.type == "MESH" and not o.hide_render]
        lowest_z = 1e9
        for m in leg_meshes:
            mw = m.matrix_world
            for v in m.data.vertices:
                vz = (mw @ v.co).z
                if vz < lowest_z:
                    lowest_z = vz
        if lowest_z < 1e8 and abs(lowest_z) > 1e-4:
            self.raw_root.location.z -= lowest_z
            for pv in self.pivots.values():
                if pv is not None:
                    pv.location.z -= lowest_z
            bpy.context.view_layer.update()

        ensure_closed_hands(self)

    def _discover_limbs(self):
        for o in list(self.raw_root.children):
            if o == self.head_group:
                continue
            mn, mx = world_bbox(o)
            if mn.x > 1e8:
                continue
            cx = (mn.x + mx.x) * 0.5
            cz = (mn.z + mx.z) * 0.5
            if cz > self.height * 0.43:
                if abs(cx) < 0.14:
                    continue
                key = "r_arm" if cx < 0 else "l_arm"
            else:
                if abs(cx) < 0.06:
                    continue
                key = "r_leg" if cx < 0 else "l_leg"
            self.limb_groups[key].append(o)

    def _make_multi_joint_pivot(self, key, objs):
        bpy.context.view_layer.update()
        mn = Vector((1e9, 1e9, 1e9))
        mx = Vector((-1e9, -1e9, -1e9))
        for o in objs:
            b0, b1 = world_bbox(o)
            if b0.x < 1e8:
                mn.x, mn.y, mn.z = min(mn.x, b0.x), min(mn.y, b0.y), min(mn.z, b0.z)
                mx.x, mx.y, mx.z = max(mx.x, b1.x), max(mx.y, b1.y), max(mx.z, b1.z)
        if mn.x > 1e8:
            return None, (0, 0, -0.5)

        cx = (mn.x + mx.x) * 0.5
        cy = (mn.y + mx.y) * 0.5
        jz = mx.z - (mx.z - mn.z) * 0.14

        pivot = bpy.data.objects.new(f"{self.name}_{key}_Pivot", None)
        bpy.context.scene.collection.objects.link(pivot)
        pivot.parent = self.root
        pivot.location = (cx, cy, jz)
        pivot.rotation_euler = (0.0, 0.0, 0.0)
        bpy.context.view_layer.update()

        for o in objs:
            mw = o.matrix_world.copy()
            o.parent = pivot
            o.matrix_parent_inverse = pivot.matrix_world.inverted()
            o.matrix_world = mw
        bpy.context.view_layer.update()

        hand_local = (0.0, -0.04, -(jz - mn.z) + 0.05)
        return pivot, hand_local

    def _make_head_pivot(self, obj):
        bpy.context.view_layer.update()
        mn, mx = world_bbox(obj)
        cx = (mn.x + mx.x) * 0.5 if mn.x < 1e8 else 0.0
        cy = (mn.y + mx.y) * 0.5 if mn.y < 1e8 else 0.0
        jz = mn.z if mn.z < 1e8 else self.height * 0.72

        pivot = bpy.data.objects.new(f"{self.name}_head_Pivot", None)
        bpy.context.scene.collection.objects.link(pivot)
        pivot.parent = self.root
        pivot.location = (cx, cy, jz)
        pivot.rotation_euler = (0.0, 0.0, 0.0)
        bpy.context.view_layer.update()

        mw = obj.matrix_world.copy()
        obj.parent = pivot
        obj.matrix_parent_inverse = pivot.matrix_world.inverted()
        obj.matrix_world = mw
        bpy.context.view_layer.update()
        return pivot

    def set_faces(self, events):
        valid_keys = list(self.face_map.keys())
        if not valid_keys:
            return
        aliases = {
            "smug":     ["smug", "cool", "smirk", "wink", "smile"],
            "disgust":  ["disgust", "cringe", "disbelief", "angry", "mad", "shocked", "sad"],
            "shocked":  ["shocked", "shock", "surprised", "panic", "roar", "angry", "sad"],
            "horror":   ["shocked", "roar", "panic", "scared", "sad", "nervous"],
            "laugh":    ["laugh", "happy", "smile"],
        }
        fallback = "smile" if "smile" in valid_keys else valid_keys[0]
        for frame, fname in events:
            if fname in self.face_map:
                chosen = fname
            else:
                chosen = None
                for cand in aliases.get(fname, []):
                    if cand in self.face_map:
                        chosen = cand
                        break
                    for vk in valid_keys:
                        if cand in vk.lower():
                            chosen = vk
                            break
                    if chosen:
                        break
                if not chosen:
                    chosen = fallback
            for k, v in self.face_map.items():
                objs = v if isinstance(v, (list, tuple)) else [v]
                hide = (k != chosen)
                for obj in objs:
                    if obj is None:
                        continue
                    obj.hide_viewport = hide
                    obj.hide_render = hide
                    obj.keyframe_insert(data_path="hide_viewport", frame=frame)
                    obj.keyframe_insert(data_path="hide_render", frame=frame)

    def place(self, frame, loc, rot_z=0.0, lean_x=0.0, interp="CONSTANT"):
        key_pose_loc_rot(self.root, frame, loc=loc, rot=(lean_x, 0.0, rot_z), interp=interp)

    def add_idle_alive(self, f0, f1, base_loc, rot_z, base_yaw=0.0, base_lean=0.0, period=26):
        """M1: NO STATUES — subtle body sway + breathing + head micro-turn (ends CONSTANT so cuts never overshoot!)."""
        hp = self.pivots.get("head")
        step = 0
        f = f0
        while f < f1:
            sway_y = 0.022 * (1 if (step % 2 == 1) else -1) if (f0 < f < f1) else 0.0
            dz = 0.008 if (step % 2 == 1) else 0.0
            key_pose_loc_rot(
                self.root, f,
                loc=(base_loc[0], base_loc[1], base_loc[2] + dz),
                rot=(base_lean, sway_y, rot_z),
                interp="BEZIER"
            )
            if hp is not None:
                yaw_off = 0.055 * (1 if (step % 2 == 1) else -1) if (f0 < f < f1) else 0.0
                pitch_nod = 0.035 if (step % 2 == 1) else 0.0
                key_pose_loc_rot(hp, f, rot=(pitch_nod, 0.0, base_yaw + yaw_off), interp="BEZIER")
            f += period
            step += 1
        # Lock final frame of beat with CONSTANT so next shot's position never Bezier-overshoots!
        key_pose_loc_rot(self.root, f1, loc=base_loc, rot=(base_lean, 0.0, rot_z), interp="CONSTANT")
        if hp is not None:
            key_pose_loc_rot(hp, f1, rot=(0.0, 0.0, base_yaw), interp="CONSTANT")

    def pose(self, frame, style="idle", head_yaw=0.0, snap=True):
        """M2 & M6: Clean action poses; idle = arms straight down at 0 deg; zero empty flexing."""
        if snap and frame > 1:
            for k in ("l_arm", "r_arm", "l_leg", "r_leg", "head"):
                pv = self.pivots.get(k)
                if pv:
                    set_key(pv, "rotation_euler", frame - 1, interp="CONSTANT")

        presets = {
            "idle":            {"l_arm": (0.0, 0.0, 0.0),      "r_arm": (0.0, 0.0, 0.0),      "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "seated_idle":     {"l_arm": (-0.28, 0.08, 0.0),   "r_arm": (-0.28, -0.08, 0.0),  "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "hold_ball":       {"l_arm": (-0.65, 0.18, 0.0),   "r_arm": (-0.65, -0.18, 0.0),  "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            # Fix 1: Arms spread cleanly wide on dunk jump so Hero's excited upward-looking face is NEVER hidden by his arm!
            "dunk_jump":       {"l_arm": (-2.22, -0.36, 0.0),  "r_arm": (-2.22, 0.36, 0.0),   "l_leg": (-0.32, 0, 0),"r_leg": (0.42, 0, 0)},
            # Fix 3: Brother holds BLACK PA MIC in RIGHT hand near his mouth for whole yell beat (never on desk!)
            "hold_mic":        {"l_arm": (0.0, 0.0, 0.0),      "r_arm": (-1.62, -0.38, 0.0),  "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "show_baby":       {"l_arm": (-1.32, 0.14, 0.0),   "r_arm": (-1.35, 0.16, 0.0),   "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "hold_juice_only": {"l_arm": (-1.28, 0.14, 0.0),   "r_arm": (0.0, 0.0, 0.0),      "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            # Fix 5: Rotate both arm/hand bones up & inward so hands physically touch her face/eyes!
            "hands_face":      {"l_arm": (-2.48, 0.62, -0.34), "r_arm": (-2.48, -0.62, 0.34), "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "shock":           {"l_arm": (-1.05, -0.38, 0.0),  "r_arm": (-1.05, 0.38, 0.0),   "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "shrug":           {"l_arm": (-0.45, -0.34, 0.0),  "r_arm": (-0.45, 0.34, 0.0),   "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
        }
        p = presets.get(style, presets["idle"])
        for k in ("l_arm", "r_arm", "l_leg", "r_leg"):
            pv = self.pivots.get(k)
            if pv:
                key_pose_loc_rot(pv, frame, rot=p[k], interp="CONSTANT" if snap else "BEZIER")

        hp = self.pivots.get("head")
        if hp:
            key_pose_loc_rot(hp, frame, rot=(0.0, 0.0, head_yaw), interp="CONSTANT" if snap else "BEZIER")

    def walk_cycle(self, f0, f1, p0, p1, rot_z=None, keep_arms=False):
        """M7 & Fix 1: Hips & feet ALWAYS face exact travel direction (atan2(dy, dx) + pi/2 so local -Y forward aligns with velocity!)."""
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        dist = math.hypot(dx, dy)
        if rot_z is None:
            rot_z = (math.atan2(dy, dx) + math.pi * 0.5) if dist > 1e-4 else 0.0
        total = max(1, f1 - f0)
        leg_len = self.height * 0.38
        swing_amp = 0.68
        step_len = max(0.28, 2.0 * leg_len * math.sin(swing_amp))
        num_steps = max(2.0, dist / step_len)
        total_phase = num_steps * math.pi

        for f in range(f0, f1 + 1, 2):
            t = (f - f0) / total
            x = p0[0] + dx * t
            y = p0[1] + dy * t
            if f >= f1 - 1:
                self.place(f, (p1[0], p1[1], 0.0), rot_z=rot_z, lean_x=0.0, interp="CONSTANT")
                for k in ("l_leg", "r_leg"):
                    pv = self.pivots.get(k)
                    if pv:
                        key_pose_loc_rot(pv, f, rot=(0.0, 0.0, 0.0), interp="CONSTANT")
                if not keep_arms:
                    for k in ("l_arm", "r_arm"):
                        pv = self.pivots.get(k)
                        if pv:
                            key_pose_loc_rot(pv, f, rot=(0.0, 0.0, 0.0), interp="CONSTANT")
            else:
                phase = t * total_phase
                bob = max(0.0, (1.0 - abs(math.sin(phase))) * 0.025)
                leg_sw = math.sin(phase) * swing_amp
                arm_sw = -math.sin(phase) * 0.58
                self.place(f, (x, y, bob), rot_z=rot_z, lean_x=0.08, interp="LINEAR")
                for k, val in (("l_leg", leg_sw), ("r_leg", -leg_sw)):
                    pv = self.pivots.get(k)
                    if pv:
                        key_pose_loc_rot(pv, f, rot=(val, 0.0, 0.0), interp="LINEAR")
                if not keep_arms:
                    for k, val in (("l_arm", arm_sw), ("r_arm", -arm_sw)):
                        pv = self.pivots.get(k)
                        if pv:
                            key_pose_loc_rot(pv, f, rot=(val, 0.0, 0.0), interp="LINEAR")

    def sprint(self, f0, f1, p0, p1, rot_z, keep_arms=False):
        """M7: Calibrated high-stride SPRINT cycle — opposite arm/leg swing + forward lean + zero foot sliding."""
        total = max(1, f1 - f0)
        dist = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        leg_len = self.height * 0.38
        swing_amp = 1.05
        step_len = max(0.45, 2.0 * leg_len * math.sin(swing_amp))
        num_steps = max(2.5, dist / step_len)
        total_phase = num_steps * math.pi

        for f in range(f0, f1 + 1, 2):
            t = (f - f0) / total
            x = p0[0] + (p1[0] - p0[0]) * t
            y = p0[1] + (p1[1] - p0[1]) * t
            phase = t * total_phase
            bob = abs(math.sin(phase)) * 0.08
            leg_sw = math.sin(phase) * swing_amp
            arm_sw = -math.sin(phase) * 1.12
            self.place(f, (x, y, bob), rot_z=rot_z, lean_x=0.22, interp="LINEAR")
            for k, val in (("l_leg", leg_sw), ("r_leg", -leg_sw)):
                pv = self.pivots.get(k)
                if pv:
                    key_pose_loc_rot(pv, f, rot=(val, 0.0, 0.0), interp="LINEAR")
            if not keep_arms:
                for k, val in (("l_arm", arm_sw), ("r_arm", -arm_sw)):
                    pv = self.pivots.get(k)
                    if pv:
                        key_pose_loc_rot(pv, f, rot=(val, 0.0, 0.0), interp="LINEAR")


# =============================================================================
# FIX 1: DETAILED ROBLOX-STYLE R6 NPC BUILDER (Jock & Bleacher Fans — NO PLAIN BRICKS!)
# =============================================================================
def make_detailed_shirt_tex(filename, base_rgb, accent_rgb, logo_text="", style="hoodie"):
    path = os.path.join(TEX_DIR, filename)
    bc = tuple(int(c * 255) for c in base_rgb)
    ac = tuple(int(c * 255) for c in accent_rgb)
    img = Image.new("RGB", (512, 512), bc)
    d = ImageDraw.Draw(img)
    # Neck collar & bottom hem seam
    d.arc([168, -42, 344, 68], start=0, end=180, fill=ac, width=18)
    d.rectangle([0, 456, 512, 466], fill=tuple(max(0, c - 38) for c in bc))
    if style == "jersey":
        # Varsity basketball jersey V-neck, side stripes & bold player number
        d.polygon([(168, 0), (256, 98), (344, 0)], outline=ac, width=16)
        d.rectangle([0, 0, 44, 512], fill=ac)
        d.rectangle([468, 0, 512, 512], fill=ac)
        if logo_text:
            f_sm = load_font(56)
            tb = d.textbbox((0, 0), "TIGERS", font=f_sm)
            d.text(((512 - (tb[2] - tb[0])) // 2, 108), "TIGERS", font=f_sm, fill=ac)
            f_num = load_font(210)
            nb = d.textbbox((0, 0), logo_text, font=f_num)
            nx = (512 - (nb[2] - nb[0])) // 2
            d.text((nx + 6, 186), logo_text, font=f_num, fill=(14, 18, 30))
            d.text((nx, 180), logo_text, font=f_num, fill=(255, 255, 255))
    elif style == "hoodie":
        # Drawstrings + kangaroo pocket + chest graphic
        d.line([(204, 10), (198, 175)], fill=(235, 238, 244), width=12)
        d.line([(308, 10), (314, 175)], fill=(235, 238, 244), width=12)
        d.rounded_rectangle([118, 315, 394, 442], radius=24, outline=tuple(max(0, c - 40) for c in bc), width=8)
        if logo_text:
            f_lg = load_font(78)
            lb = d.textbbox((0, 0), logo_text, font=f_lg)
            d.text(((512 - (lb[2] - lb[0])) // 2, 165), logo_text, font=f_lg, fill=ac)
    else:
        # Varsity letterman jacket stripes & crest
        d.rectangle([244, 0, 268, 512], fill=ac)
        for by in (86, 176, 266, 356):
            d.ellipse([246, by, 266, by + 20], fill=(245, 245, 250))
        d.ellipse([306, 104, 412, 210], fill=ac, outline=(255, 255, 255), width=8)
        if logo_text:
            f_c = load_font(66)
            cb = d.textbbox((0, 0), logo_text, font=f_c)
            d.text((359 - (cb[2] - cb[0]) // 2, 122), logo_text, font=f_c, fill=bc)
    img.save(path)
    return path


def make_detailed_leg_tex(filename, pants_rgb, shoe_rgb=(0.95, 0.95, 0.98), stripe_rgb=(0.12, 0.24, 0.68)):
    path = os.path.join(TEX_DIR, filename)
    pc = tuple(int(c * 255) for c in pants_rgb)
    sc = tuple(int(c * 255) for c in shoe_rgb)
    st = tuple(int(c * 255) for c in stripe_rgb)
    img = Image.new("RGB", (256, 512), pc)
    d = ImageDraw.Draw(img)
    # Knee seam & cuff
    d.rectangle([0, 392, 256, 404], fill=tuple(max(0, c - 26) for c in pc))
    # Detailed athletic sneaker (upper, stripe, laces, thick white rubber outsole)
    d.rectangle([0, 404, 256, 482], fill=sc)
    d.rectangle([0, 434, 256, 452], fill=st)
    for ly in (412, 424):
        d.rectangle([72, ly, 184, ly + 6], fill=(245, 245, 250))
    d.rectangle([0, 482, 256, 512], fill=(242, 244, 248))
    img.save(path)
    return path


def make_detailed_arm_tex(filename, sleeve_rgb, skin_rgb, short_sleeve=False):
    path = os.path.join(TEX_DIR, filename)
    sc = tuple(int(c * 255) for c in sleeve_rgb)
    sk = tuple(int(c * 255) for c in skin_rgb)
    img = Image.new("RGB", (256, 512), sc)
    d = ImageDraw.Draw(img)
    cut = 215 if short_sleeve else 435
    d.rectangle([0, cut - 14, 256, cut], fill=(245, 245, 250))
    d.rectangle([0, cut, 256, 512], fill=sk)
    img.save(path)
    return path


def build_detailed_roblox_npc(name, loc, rot_z, shirt_rgb, accent_rgb, pants_rgb, hair_rgb, skin_rgb, logo_text="", shirt_style="hoodie", hat_rgb=None, shades=False, laugh_txt=None, seated=False, short_sleeve=False):
    """Fix 1: Detailed Roblox R6 avatar (Lathe head, RoundedBox limbs, textured shirt logos, sneakers, sculpted hair/caps!)."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    root.location = loc
    root.rotation_euler = (0.0, 0.0, rot_z)

    p_sh = make_detailed_shirt_tex(f"npc_sh_{name}.png", shirt_rgb, accent_rgb, logo_text=logo_text, style=shirt_style)
    p_lg = make_detailed_leg_tex(f"npc_lg_{name}.png", pants_rgb, shoe_rgb=(0.94, 0.95, 0.98), stripe_rgb=shirt_rgb)
    p_ar = make_detailed_arm_tex(f"npc_ar_{name}.png", shirt_rgb, skin_rgb, short_sleeve=short_sleeve)

    m_skin = make_mat(f"{name}_Skin", skin_rgb, rough=0.40)
    m_sh_plain = make_mat(f"{name}_ShPlain", shirt_rgb, rough=0.46)
    m_sh_front = make_image_mat(f"{name}_ShFront", p_sh, emit=0.0, rough=0.46)
    m_leg = make_image_mat(f"{name}_LegMat", p_lg, emit=0.0, rough=0.48)
    m_arm = make_image_mat(f"{name}_ArmMat", p_ar, emit=0.0, rough=0.48)
    m_pants = make_mat(f"{name}_Pants", pants_rgb, rough=0.50)
    m_hair = make_mat(f"{name}_Hair", hair_rgb, rough=0.46)
    m_black = make_mat(f"{name}_Black", (0.04, 0.04, 0.05), rough=0.18, metallic=0.35)
    m_lens = make_mat(f"{name}_Lens", (0.05, 0.08, 0.14), rough=0.05, metallic=0.88)
    m_white = make_mat(f"{name}_White", (0.97, 0.97, 0.99), rough=0.35)

    # Scale factor to match ~1.82m tall Roblox R6 avatar (1 R6 unit = 0.35m)
    sc = 0.35

    if seated:
        add_rounded_box(f"{name}_ThighL", (-0.50 * sc, -0.45 * sc, 1.32 * sc), (0.96 * sc, 1.45 * sc, 0.72 * sc), m_pants, parent=root, radius=0.015)
        add_rounded_box(f"{name}_ThighR", ( 0.50 * sc, -0.45 * sc, 1.32 * sc), (0.96 * sc, 1.45 * sc, 0.72 * sc), m_pants, parent=root, radius=0.015)
        add_rounded_box(f"{name}_ShinL",  (-0.50 * sc, -0.92 * sc, 0.65 * sc), (0.96 * sc, 0.88 * sc, 1.32 * sc), [m_leg, m_leg, m_pants, m_white, m_leg, m_leg], parent=root, radius=0.015)
        add_rounded_box(f"{name}_ShinR",  ( 0.50 * sc, -0.92 * sc, 0.65 * sc), (0.96 * sc, 0.88 * sc, 1.32 * sc), [m_leg, m_leg, m_pants, m_white, m_leg, m_leg], parent=root, radius=0.015)
        z_off = -0.52 * sc
    else:
        add_rounded_box(f"{name}_LegL", (-0.50 * sc, 0, 1.00 * sc), (0.98 * sc, 0.98 * sc, 1.99 * sc), [m_leg, m_leg, m_pants, m_white, m_leg, m_leg], parent=root, radius=0.016)
        add_rounded_box(f"{name}_LegR", ( 0.50 * sc, 0, 1.00 * sc), (0.98 * sc, 0.98 * sc, 1.99 * sc), [m_leg, m_leg, m_pants, m_white, m_leg, m_leg], parent=root, radius=0.016)
        z_off = 0.0

    # Beveled R6 Torso with detailed shirt logo front
    add_rounded_box(f"{name}_Torso", (0, 0, 3.00 * sc + z_off), (1.99 * sc, 0.99 * sc, 1.99 * sc), [m_sh_plain, m_sh_plain, m_sh_plain, m_sh_plain, m_sh_front, m_sh_plain], parent=root, radius=0.018)

    # Beveled R6 Arms with sleeve + skin cuff
    arm_l = add_rounded_box(f"{name}_ArmL", (-1.50 * sc, 0, 3.00 * sc + z_off), (0.98 * sc, 0.98 * sc, 1.99 * sc), [m_arm, m_arm, m_sh_plain, m_skin, m_arm, m_arm], parent=root, radius=0.016)
    arm_r = add_rounded_box(f"{name}_ArmR", ( 1.50 * sc, 0, 3.00 * sc + z_off), (0.98 * sc, 0.98 * sc, 1.99 * sc), [m_arm, m_arm, m_sh_plain, m_skin, m_arm, m_arm], parent=root, radius=0.016)

    # True Lathe R6 Head!
    hz = 4.58 * sc + z_off
    add_r6_head(f"{name}_R6Head", (0, 0, hz), m_skin, scale=sc, parent=root)

    # High-res transparent Roblox face decal (smile vs laugh)
    f_png = render_roblox_face_png(f"npc_face_{name}.png", style="laugh" if laugh_txt else "smug")
    add_curved_decal_arc(f"{name}_Face", (0, 0, hz - 0.04 * sc), 0.592 * sc, 0.90 * sc, math.pi * 0.56, f_png, parent=root)

    # Sculpted rounded hair dome + side sweeps (NO flat cube!)
    add_sphere(f"{name}_HairDome", (0, 0.02 * sc, hz + 0.34 * sc), 0.62 * sc, m_hair, scale=(1.04, 1.05, 0.58), parent=root)
    add_rounded_box(f"{name}_HairBack", (0, 0.42 * sc, hz + 0.04 * sc), (1.16 * sc, 0.34 * sc, 0.84 * sc), m_hair, parent=root, radius=0.02)

    if hat_rgb is not None:
        m_hat = make_mat(f"{name}_Hat", hat_rgb, rough=0.42)
        add_sphere(f"{name}_CapDome", (0, 0.0, hz + 0.36 * sc), 0.64 * sc, m_hat, scale=(1.03, 1.05, 0.62), parent=root)
        add_rounded_box(f"{name}_CapBrim", (0, -0.58 * sc, hz + 0.30 * sc), (1.06 * sc, 0.50 * sc, 0.08 * sc), m_hat, rot=(0.12, 0, 0), parent=root, radius=0.012)

    if shades:
        add_rounded_box(f"{name}_ShBridge", (0, -0.59 * sc, hz + 0.14 * sc), (0.98 * sc, 0.08 * sc, 0.08 * sc), m_black, parent=root, radius=0.008)
        add_rounded_box(f"{name}_ShL", (-0.26 * sc, -0.61 * sc, hz + 0.11 * sc), (0.38 * sc, 0.09 * sc, 0.24 * sc), m_lens, parent=root, radius=0.010)
        add_rounded_box(f"{name}_ShR", ( 0.26 * sc, -0.61 * sc, hz + 0.11 * sc), (0.38 * sc, 0.09 * sc, 0.24 * sc), m_lens, parent=root, radius=0.010)

    bubble = None
    if laugh_txt:
        b_png = render_sign_png(f"laugh_{name}.png", [(laugh_txt, 145)], bg=(255, 246, 175), border=(24, 24, 30), colors=[(220, 26, 38)], size=(512, 256))
        bubble = add_sign_panel(f"{name}_LaughBubble", (0.0, -0.05, hz + 1.48 * sc), 0.58, 0.28, b_png, parent=root, backing_mat=m_white)
    return root, bubble, (arm_l, arm_r)


def build_school_gymnasium():
    """Indoor High School Gymnasium & Jumbotron Court with REAL open EXIT doorway cutout!"""
    m_floor = make_gym_floor_mat("GymHardwoodFloor")
    m_wall = make_mat("GymCreamWall", (0.94, 0.92, 0.87), rough=0.45, use_ao=True)
    m_brick = make_mat("GymNavyTrim", (0.14, 0.24, 0.48), rough=0.38, use_ao=True)
    m_gold = make_mat("GymGoldTrim", (0.98, 0.78, 0.18), rough=0.16, metallic=0.88)
    m_steel = make_mat("GymSteel", (0.78, 0.80, 0.84), rough=0.22, metallic=0.85)
    m_line = make_mat("CourtWhiteLine", (0.98, 0.98, 0.99), rough=0.25, emit=0.15)
    m_key_blue = make_mat("CourtPaintBlue", (0.14, 0.34, 0.72), rough=0.28)
    m_wood = make_mat("BleacherOak", (0.72, 0.48, 0.24), rough=0.38)
    m_glass = make_mat("BackboardGlass", (0.72, 0.90, 1.0), rough=0.05, metallic=0.10, emit=0.18)
    m_rim = make_mat("HoopOrange", (0.96, 0.30, 0.06), rough=0.25, metallic=0.55)
    m_net = make_mat("HoopNetWhite", (0.96, 0.96, 0.98), rough=0.50)
    m_desk = make_mat("ScoreDeskMat", (0.16, 0.22, 0.34), rough=0.32)
    m_screen_dark = make_mat("JumbotronFrame", (0.08, 0.10, 0.14), rough=0.25, metallic=0.65)
    m_ceiling_light = make_mat("GymCeilingLamp", (0.96, 0.98, 1.0), rough=0.10, emit=2.8)
    m_hall_floor = make_mat("GymHallFloor", (0.86, 0.88, 0.92), rough=0.30)
    m_exterior_day = make_mat("GymExitDaylight", (0.78, 0.92, 1.0), rough=0.2, emit=1.45)

    # 1. Polished Maple Hardwood Basketball Court Floor
    add_box("GymCourtFloor", (1.5, 0.5, -0.05), (26.0, 18.0, 0.10), m_floor)
    add_box("PaintKey", (-1.45, 0.5, 0.004), (3.40, 2.80, 0.008), m_key_blue)
    add_box("BaselineLine", (-3.15, 0.5, 0.006), (0.08, 7.60, 0.010), m_line)
    add_box("SidelineBack", (1.5, 4.30, 0.006), (16.0, 0.08, 0.010), m_line)
    add_box("SidelineFront", (1.5, -3.30, 0.006), (16.0, 0.08, 0.010), m_line)
    add_box("HalfCourtLine", (3.60, 0.5, 0.006), (0.08, 7.60, 0.010), m_line)
    add_torus("CenterCircle", (3.60, 0.5, 0.006), 1.35, 0.04, m_line, rot=(0, 0, 0))
    add_torus("FreeThrowArc", (0.25, 0.5, 0.006), 1.15, 0.04, m_line, rot=(0, 0, 0))

    # 2. Xenost Two-Tone Walls (Saturated Royal Blue Wainscot + Warm Cream Upper + Chair Rail) + White Ceiling & Crown Molding!
    m_wall_cream = make_mat("GymWarmCreamWall", (0.98, 0.92, 0.78), rough=0.42, use_ao=True)
    m_wainscot_blue = make_mat("GymRoyalWainscot", (0.08, 0.22, 0.58), rough=0.35, use_ao=True)
    m_ceiling_white = make_mat("GymPureWhiteCeiling", (0.99, 0.99, 1.00), rough=0.35)
    m_molding_white = make_mat("GymCrownMolding", (0.97, 0.96, 0.94), rough=0.28)

    add_box("GymBackWall", (1.5, 6.20, 3.60), (26.0, 0.30, 7.20), m_wall_cream)
    add_box("GymBackWainscot", (1.5, 6.02, 1.05), (26.0, 0.06, 2.10), m_wainscot_blue)
    add_box("GymBackChairRail", (1.5, 5.99, 2.12), (26.0, 0.10, 0.10), m_gold)

    add_box("GymLeftWall", (-6.80, 0.5, 3.60), (0.30, 18.0, 7.20), m_wall_cream)
    add_box("GymLeftWainscot", (-6.62, 0.5, 1.05), (0.06, 18.0, 2.10), m_wainscot_blue)
    add_box("GymLeftChairRail", (-6.59, 0.5, 2.12), (0.10, 18.0, 0.10), m_gold)

    # Right wall built in 3 segments around the open EXIT doorway, with matching saturated blue wainscot + chair rail!
    add_box("GymRightWallFront", (9.35, -4.90, 3.60), (0.30, 7.30, 7.20), m_wall_cream)
    add_box("GymRightWainscotF", (9.17, -4.90, 1.05), (0.06, 7.30, 2.10), m_wainscot_blue)
    add_box("GymRightRailF",     (9.14, -4.90, 2.12), (0.10, 7.30, 0.10), m_gold)

    add_box("GymRightWallBack",  (9.35,  4.85, 3.60), (0.30, 8.40, 7.20), m_wall_cream)
    add_box("GymRightWainscotB", (9.17,  4.85, 1.05), (0.06, 8.40, 2.10), m_wainscot_blue)
    add_box("GymRightRailB",     (9.14,  4.85, 2.12), (0.10, 8.40, 0.10), m_gold)

    add_box("GymRightWallTop",   (9.35, -0.30, 5.05), (0.30, 2.00, 4.30), m_wall_cream)

    # Bright hallway beyond the open EXIT doorway
    add_box("ExitHallFloor", (11.5, -0.30, -0.04), (5.0, 4.0, 0.10), m_hall_floor)
    add_box("ExitHallBackGlow", (13.2, -0.30, 2.00), (0.10, 5.0, 4.50), m_exterior_day)

    # White Ceiling + Stepped 3D Crown Molding + Glowing Light Panels over court
    add_box("GymCeiling", (1.5, 0.5, 7.25), (26.0, 18.0, 0.22), m_ceiling_white)
    add_box("CrownMoldBack1",  (1.5, 5.96, 7.06), (25.6, 0.24, 0.18), m_molding_white)
    add_box("CrownMoldBack2",  (1.5, 5.90, 7.13), (25.6, 0.36, 0.08), m_gold)
    add_box("CrownMoldLeft1",  (-6.56, 0.5, 7.06), (0.24, 17.6, 0.18), m_molding_white)
    add_box("CrownMoldRight1", (9.12,  0.5, 7.06), (0.24, 17.6, 0.18), m_molding_white)

    for gx in (-2.5, 1.2, 4.9):
        for gy in (-0.8, 2.2):
            add_box(f"GymLightBox_{gx}_{gy}", (gx, gy, 7.06), (2.1, 1.6, 0.12), m_steel)
            add_box(f"GymLightPanel_{gx}_{gy}", (gx, gy, 6.99), (1.85, 1.38, 0.04), m_ceiling_light)

    b1_png = render_sign_png("gym_banner_1.png", [("TIGERS", 132), ("VARSITY", 98)], bg=(18, 42, 108), border=(245, 198, 44), colors=[(255, 224, 88), (255, 255, 255)], size=(512, 512))
    add_sign_panel("GymBannerL", (-3.8, 5.95, 5.15), 1.45, 1.65, b1_png, backing_mat=m_gold, emit=0.35)
    b2_png = render_sign_png("gym_banner_2.png", [("STATE", 132), ("CHAMPS", 108)], bg=(165, 22, 34), border=(245, 198, 44), colors=[(255, 224, 88), (255, 255, 255)], size=(512, 512))
    add_sign_panel("GymBannerR", (6.2, 5.95, 5.15), 1.45, 1.65, b2_png, backing_mat=m_gold, emit=0.35)

    # 3. Basketball Hoop & Tempered Glass Backboard
    add_box("HoopStanchionBase", (-3.95, 0.5, 0.55), (0.85, 0.85, 1.10), m_brick)
    add_box("HoopPost", (-3.75, 0.5, 1.95), (0.24, 0.24, 3.10), m_steel)
    add_box("HoopArm", (-3.35, 0.5, 3.25), (0.95, 0.20, 0.20), m_steel)
    add_box("BackboardFrame", (-2.95, 0.5, 3.35), (0.06, 1.68, 1.08), m_steel)
    add_box("BackboardGlass", (-2.91, 0.5, 3.35), (0.04, 1.58, 0.98), m_glass)
    add_box("ShooterSquare", (-2.88, 0.5, 3.18), (0.02, 0.54, 0.42), m_line)
    add_torus("BasketballRim", (-2.62, 0.5, 2.95), 0.24, 0.022, m_rim)
    add_cone("BasketballNet", (-2.62, 0.5, 2.74), 0.16, 0.23, 0.42, m_net)

    # 4. Giant Overhead JUMBOTRON (centered at x=0.4, y=4.75, z=4.35 so it frames cleanly with Hero!)
    jumbo_root = bpy.data.objects.new("JumbotronRoot", None)
    bpy.context.scene.collection.objects.link(jumbo_root)
    jumbo_root.location = (0.40, 4.75, 4.35)
    add_cyl("JumboCableL", (-1.45, 0.0, 1.60), 0.04, 2.40, m_steel, parent=jumbo_root)
    add_cyl("JumboCableR", ( 1.45, 0.0, 1.60), 0.04, 2.40, m_steel, parent=jumbo_root)
    add_box("JumboHousing", (0.0, 0.05, 0.0), (3.85, 0.28, 1.60), m_screen_dark, parent=jumbo_root)
    add_box("JumboGoldTop", (0.0, -0.08, 0.82), (3.92, 0.12, 0.08), m_gold, parent=jumbo_root)
    add_box("JumboGoldBot", (0.0, -0.08, -0.82), (3.92, 0.12, 0.08), m_gold, parent=jumbo_root)

    score_png = render_sign_png(
        "jumbo_scoreboard.png",
        [("TIGERS  12 : 12  RIVALS", 68), ("1-ON-1 SHOWDOWN", 82)],
        bg=(14, 20, 34),
        border=(248, 198, 46),
        colors=[(110, 235, 255), (255, 224, 88)],
        size=(1024, 440),
    )
    jumbo_normal = add_sign_panel("JumboNormalScreen", (0.0, -0.10, 0.0), 3.62, 1.40, score_png, parent=jumbo_root, emit=0.85)

    baby_png = render_sign_png(
        "jumbo_baby_baller.png",
        [("BABY BALLER!", 136), ("MOMMY'S LITTLE CHAMP", 64)],
        bg=(225, 24, 118),
        border=(255, 236, 72),
        colors=[(255, 248, 110), (255, 255, 255)],
        size=(1024, 440),
    )
    jumbo_baby = add_sign_panel("JumboBabyScreen", (0.0, -0.11, 0.0), 3.62, 1.40, baby_png, parent=jumbo_root, emit=1.15)

    # 5. Scorer's Table & Cleanly Fitted "SCOREKEEPER" Sign (font 72 so zero edge clipping!)
    add_box("ScorerTableTop", (4.35, 2.55, 0.86), (1.85, 0.72, 0.08), m_gold)
    add_box("ScorerTableFront", (4.35, 2.21, 0.43), (1.80, 0.06, 0.84), m_desk)
    sb_mini_png = render_sign_png("scorer_desk_sign.png", [("SCOREKEEPER", 68)], bg=(18, 42, 108), border=(255, 212, 48), colors=[(255, 240, 120)], size=(640, 256))
    add_sign_panel("ScorerDeskSign", (4.35, 2.16, 0.44), 1.56, 0.56, sb_mini_png, emit=0.45)

    # 6. Tiered Gymnasium Bleachers with Padded Cushions, Cushion Seams & Stitched Trim (Fix 7!)
    m_cushion_navy = make_mat("BleacherCushionNavy", (0.10, 0.20, 0.46), rough=0.42, use_ao=True)
    m_seam_dark    = make_mat("BleacherSeamDark",    (0.04, 0.08, 0.20), rough=0.50)
    m_stitch_gold  = make_mat("BleacherStitchGold",  (0.96, 0.80, 0.24), rough=0.30)

    for ti in range(4):
        bz = 0.24 + ti * 0.44
        by = 3.85 + ti * 0.52
        add_box(f"BleacherBench_{ti}", (0.20, by, bz), (5.20, 0.46, 0.07), m_wood)
        add_box(f"BleacherRiser_{ti}", (0.20, by + 0.18, bz - 0.22), (5.20, 0.06, 0.44), m_steel)
        # Segmented padded cushions with recessed cushion seams & stitched gold/white piping trim!
        for ci_seg in range(8):
            cx_seg = -2.075 + ci_seg * 0.65
            add_rounded_box(f"BenchCushion_{ti}_{ci_seg}", (cx_seg, by - 0.01, bz + 0.058), (0.62, 0.42, 0.055), m_cushion_navy, radius=0.012)
            if ci_seg < 7:
                add_box(f"BenchSeam_{ti}_{ci_seg}", (cx_seg + 0.325, by - 0.01, bz + 0.055), (0.018, 0.42, 0.050), m_seam_dark)
        add_cyl(f"BenchStitchFront_{ti}", (0.20, by - 0.215, bz + 0.078), 0.008, 5.18, m_stitch_gold, rot=(0, math.pi / 2, 0))
        add_cyl(f"BenchStitchBack_{ti}",  (0.20, by + 0.195, bz + 0.078), 0.008, 5.18, m_stitch_gold, rot=(0, math.pi / 2, 0))

    # 7. Detailed School Jock (#23 Varsity Jersey) & 5 Detailed Roblox Bleacher Fans!
    jock, _, _ = build_detailed_roblox_npc(
        "SchoolJock", (-1.55, 0.45, 0.0), -0.45,
        shirt_rgb=(0.12, 0.30, 0.76), accent_rgb=(0.98, 0.80, 0.18), pants_rgb=(0.94, 0.95, 0.98),
        hair_rgb=(0.86, 0.66, 0.22), skin_rgb=(0.94, 0.74, 0.56),
        logo_text="23", shirt_style="jersey", short_sleeve=True
    )

    crowd_specs = [
        ("BleacherFan1", (-1.25, 4.35, 0.72),  0.08, (0.88, 0.16, 0.24), (0.98, 0.82, 0.20), (0.14, 0.18, 0.28), (0.14, 0.09, 0.05), (0.94, 0.76, 0.58), "T",    "varsity", (0.14, 0.34, 0.75), True,  "HA HA!"),
        ("BleacherFan2", (-0.30, 4.35, 0.72),  0.02, (0.14, 0.62, 0.38), (0.98, 0.98, 1.00), (0.18, 0.20, 0.26), (0.88, 0.72, 0.24), (0.88, 0.66, 0.48), "MVP",  "hoodie",  None,               False, "LOL!!"),
        ("BleacherFan3", ( 0.65, 4.35, 0.72), -0.04, (0.94, 0.58, 0.10), (0.14, 0.20, 0.34), (0.12, 0.14, 0.20), (0.06, 0.06, 0.08), (0.64, 0.42, 0.28), "GO!",  "hoodie",  (0.92, 0.18, 0.26), True,  "BABY!!"),
        ("BleacherFan4", (-0.78, 4.87, 1.16),  0.05, (0.56, 0.20, 0.84), (0.98, 0.84, 0.22), (0.16, 0.18, 0.26), (0.24, 0.12, 0.06), (0.96, 0.78, 0.62), "H",    "varsity", None,               False, "NO WAY!"),
        ("BleacherFan5", ( 0.22, 4.87, 1.16), -0.05, (0.14, 0.54, 0.88), (0.98, 0.98, 1.00), (0.18, 0.22, 0.32), (0.84, 0.32, 0.14), (0.86, 0.64, 0.46), "WIN",  "hoodie",  (0.96, 0.76, 0.14), True,  "HAHAHA!"),
    ]
    crowd = []
    laugh_bubbles = []
    for ci, (cname, cloc, crot, sh_c, ac_c, pa_c, ha_c, sk_c, lgo, sty, hat_c, shd, ltxt) in enumerate(crowd_specs):
        fan, bub, (al, ar) = build_detailed_roblox_npc(
            cname, cloc, crot, sh_c, ac_c, pa_c, ha_c, sk_c,
            logo_text=lgo, shirt_style=sty, hat_rgb=hat_c, shades=shd, laugh_txt=ltxt, seated=True
        )
        crowd.append(fan)
        laugh_bubbles.append(bub)
        # Fix 6: Unmistakable crowd laugh bounce loop every 20 frames across 18.45-21.00s (jump + torso lean + arm pump)!
        base_l = tuple(fan.location)
        key_pose_loc_rot(fan, 1, loc=base_l, rot=(0.0, 0.0, crot), interp="CONSTANT")
        key_pose_loc_rot(al, 1, rot=(0.0, 0.0, 0.0), interp="CONSTANT")
        key_pose_loc_rot(ar, 1, rot=(0.0, 0.0, 0.0), interp="CONSTANT")
        f_s = sec(18.45) + ci * 2
        f_e = sec(21.00)
        f = f_s
        step = 0
        while f < f_e:
            tilt = 0.10 * (1 if (step % 2 == 0) else -1)
            key_pose_loc_rot(fan, f, loc=base_l, rot=(0.0, 0.0, crot), interp="BEZIER")
            key_pose_loc_rot(al, f, rot=(-0.25, 0.0, 0.0), interp="BEZIER")
            key_pose_loc_rot(ar, f, rot=(-0.25, 0.0, 0.0), interp="BEZIER")
            if f + 6 <= f_e:
                # 5cm (0.05m) hop every 20 frames + torso/arm laugh pump so it reads cleanly at 12 fps!
                key_pose_loc_rot(fan, f + 6, loc=(base_l[0], base_l[1], base_l[2] + 0.05), rot=(-0.16, tilt, crot), interp="BEZIER")
                key_pose_loc_rot(al, f + 6, rot=(-1.45, -0.32, 0.0), interp="BEZIER")
                key_pose_loc_rot(ar, f + 6, rot=(-1.45,  0.32, 0.0), interp="BEZIER")
            if f + 12 <= f_e:
                key_pose_loc_rot(fan, f + 12, loc=base_l, rot=(0.0, 0.0, crot), interp="BEZIER")
                key_pose_loc_rot(al, f + 12, rot=(-0.25, 0.0, 0.0), interp="BEZIER")
                key_pose_loc_rot(ar, f + 12, rot=(-0.25, 0.0, 0.0), interp="BEZIER")
            f += 20
            step += 1
        key_pose_loc_rot(fan, f_e, loc=base_l, rot=(0.0, 0.0, crot), interp="CONSTANT")
        key_pose_loc_rot(al, f_e, rot=(0.0, 0.0, 0.0), interp="CONSTANT")
        key_pose_loc_rot(ar, f_e, rot=(0.0, 0.0, 0.0), interp="CONSTANT")

    # 8. Framed Open Gym EXIT Double Doors (swung outward into the hallway!)
    add_box("GymExitFrameL", (9.20, -1.25, 1.45), (0.24, 0.16, 2.90), m_steel)
    add_box("GymExitFrameR", (9.20,  0.65, 1.45), (0.24, 0.16, 2.90), m_steel)
    add_box("GymExitHeader", (9.20, -0.30, 2.90), (0.24, 2.08, 0.18), m_steel)
    door_l = bpy.data.objects.new("GymExitDoorL", None)
    bpy.context.scene.collection.objects.link(door_l)
    door_l.location = (9.28, -1.16, 0.0)
    add_box("GymDoorPanelL", (0.0, 0.43, 1.40), (0.06, 0.84, 2.74), m_brick, parent=door_l)
    add_box("GymDoorBarL", (-0.04, 0.43, 1.12), (0.04, 0.70, 0.06), m_gold, parent=door_l)

    door_r = bpy.data.objects.new("GymExitDoorR", None)
    bpy.context.scene.collection.objects.link(door_r)
    door_r.location = (9.28, 0.56, 0.0)
    add_box("GymDoorPanelR", (0.0, -0.43, 1.40), (0.06, 0.84, 2.74), m_brick, parent=door_r)
    add_box("GymDoorBarR", (-0.04, -0.43, 1.12), (0.04, 0.70, 0.06), m_gold, parent=door_r)

    exit_png = render_sign_png("gym_exit_sign.png", [("EXIT", 195)], bg=(16, 138, 46), border=(245, 250, 245), colors=[(255, 255, 255)], size=(512, 256))
    add_sign_panel("GymExitSign", (9.08, -0.30, 3.22), 0.96, 0.44, exit_png, rot=(0, 0, -math.pi / 2), backing_mat=m_steel, emit=0.75)

    return {
        "jock": jock,
        "jumbo_normal": jumbo_normal,
        "jumbo_baby": jumbo_baby,
        "door_l": door_l,
        "door_r": door_r,
        "crowd": crowd,
        "laugh_bubbles": laugh_bubbles,
    }


def build_baby_bib_mesh(name, m_pink, m_white, m_gold, parent=None, scale=1.0):
    """Fix 2: Unmistakable flat beveled White/Pink BABY BIB with U-shaped neck cutout, tie straps & BABY graphic (ZERO spheres!)."""
    bib_root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(bib_root)
    if parent:
        bib_root.parent = parent

    # Build flat contoured U-neck bib polygon via bmesh (width ~0.40m, height ~0.44m, thickness 0.032m)
    # Outer contour (clockwise in XZ) + U-shaped neck opening at top!
    pts_xz = [
        (-0.18,  0.22), (-0.11,  0.22), (-0.09,  0.11), (-0.05,  0.07),
        ( 0.05,  0.07), ( 0.09,  0.11), ( 0.11,  0.22), ( 0.18,  0.22),
        ( 0.21,  0.12), ( 0.22, -0.06), ( 0.17, -0.18), ( 0.09, -0.23),
        (-0.09, -0.23), (-0.17, -0.18), (-0.22, -0.06), (-0.21,  0.12),
    ]

    def make_flat_bib_layer(lname, y_thick, sc_xy, mat, y_off=0.0):
        bm = bmesh.new()
        front_vs = [bm.verts.new((x * scale * sc_xy, y_off - y_thick * 0.5, z * scale * sc_xy)) for x, z in pts_xz]
        back_vs  = [bm.verts.new((x * scale * sc_xy, y_off + y_thick * 0.5, z * scale * sc_xy)) for x, z in pts_xz]
        bm.faces.new(front_vs)
        bm.faces.new(list(reversed(back_vs)))
        n = len(pts_xz)
        for i in range(n):
            ni = (i + 1) % n
            bm.faces.new((front_vs[i], back_vs[i], back_vs[ni], front_vs[ni]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(lname + "_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        ob = bpy.data.objects.new(lname, mesh)
        bpy.context.scene.collection.objects.link(ob)
        ob.data.materials.append(mat)
        ob.parent = bib_root
        return ob

    # Fix 3: Crisp WHITE baby bib body with thin soft-pink trim border and bold PINK "BABY" text!
    make_flat_bib_layer(f"{name}_PinkTrimBorder", 0.020 * scale, 1.06, m_pink,  y_off=0.005 * scale)
    make_flat_bib_layer(f"{name}_WhiteBody",      0.026 * scale, 0.99, m_white, y_off=0.0)

    # Crisp white front label with bold PINK "BABY" text!
    bib_png = render_sign_png(
        f"bib_patch_{name}.png",
        [("BABY", 175)],
        bg=(252, 252, 255),
        border=(245, 92, 165),
        colors=[(236, 36, 128)],
        size=(512, 256),
        glossy_grad=False,
    )
    add_sign_panel(f"{name}_Label", (0.0, -0.018 * scale, -0.06 * scale), 0.30 * scale, 0.16 * scale, bib_png, parent=bib_root, emit=0.18)

    # White tie-strings at top left & right neck corners
    add_cyl(f"{name}_StrapL", (-0.15 * scale, 0.02 * scale, 0.26 * scale), 0.012 * scale, 0.14 * scale, m_white, rot=(0.35, -0.35, 0), parent=bib_root)
    add_cyl(f"{name}_StrapR", ( 0.15 * scale, 0.02 * scale, 0.26 * scale), 0.012 * scale, 0.14 * scale, m_white, rot=(0.35,  0.35, 0), parent=bib_root)
    return bib_root


def build_gf_extras(gf):
    """Fix 8 & Fix 9: Build GF's 90-degree SEATED BLEACHER LEGS + EMBARRASSED FACE (rosy blush + grimace) + hide stray white hip bar!"""
    # 1. Remove any stray white purse/phone/card bar attached to GF's arms or waist
    bpy.context.view_layer.update()
    protected = set()
    for fv in gf.face_map.values():
        if isinstance(fv, (list, tuple)):
            protected.update(fv)
        elif fv is not None:
            protected.add(fv)

    for obj in walk_descendants(gf.root):
        if obj.type != "MESH" or obj in protected:
            continue
        nm = obj.name.lower()
        if any(k in nm for k in ("bag", "purse", "book", "phone", "clutch", "box", "prop", "handbag", "strap", "case", "card", "drink", "cup", "item", "acc")):
            obj.hide_viewport = True
            obj.hide_render = True
            continue
        # Hide any extra handheld phone/purse attached to GF's arm pivots or outside torso X-bounds!
        is_arm_child = any(obj in walk_descendants(gf.pivots[ak]) for ak in ("l_arm", "r_arm") if gf.pivots.get(ak))
        mn, mx = world_bbox(obj)
        if mn.x < 1e8:
            dx, dy, dz = mx.x - mn.x, mx.y - mn.y, mx.z - mn.z
            dims = sorted([dx, dy, dz])
            cz = (mn.z + mx.z) * 0.5
            # In hero_gf, arm meshes have X-width ~0.16-0.22 and Z-height ~0.50; any thin rectangular slab (dims[0] < 0.09) is a phone/purse!
            if is_arm_child and dims[0] < 0.095:
                obj.hide_viewport = True
                obj.hide_render = True
            elif 0.35 < cz < 1.25 and dims[0] < 0.095 and dims[2] > 0.12 and dims[2] < 0.55:
                obj.hide_viewport = True
                obj.hide_render = True

    # 2. Fix 9: True 90-degree HIPS & KNEES seated leg assembly matching GF's denim jeans + white sneakers!
    m_jeans = make_mat("GFSeatedJeans", (0.30, 0.50, 0.72), rough=0.48)
    m_shoe  = make_mat("GFSeatedSneaker", (0.95, 0.95, 0.98), rough=0.35)
    seated_legs = bpy.data.objects.new("GF_SeatedLegs90", None)
    bpy.context.scene.collection.objects.link(seated_legs)
    seated_legs.parent = gf.root
    seated_legs.location = (0.0, 0.0, 0.0)
    # Pelvis sits on bench at z=0.68 (relative to gf.root), thighs extend straight forward (-Y) at 90 deg,
    # shins drop straight down at 90 deg from knees with white sneakers resting on the lower bleacher tier!
    add_rounded_box("GF_SeatThighL", (-0.11, -0.22, 0.68), (0.19, 0.44, 0.19), m_jeans, parent=seated_legs, radius=0.015)
    add_rounded_box("GF_SeatThighR", ( 0.11, -0.22, 0.68), (0.19, 0.44, 0.19), m_jeans, parent=seated_legs, radius=0.015)
    add_rounded_box("GF_SeatShinL",  (-0.11, -0.38, 0.39), (0.18, 0.18, 0.46), m_jeans, parent=seated_legs, radius=0.014)
    add_rounded_box("GF_SeatShinR",  ( 0.11, -0.38, 0.39), (0.18, 0.18, 0.46), m_jeans, parent=seated_legs, radius=0.014)
    add_rounded_box("GF_SeatShoeL",  (-0.11, -0.41, 0.14), (0.19, 0.25, 0.11), m_shoe,  parent=seated_legs, radius=0.012)
    add_rounded_box("GF_SeatShoeR",  ( 0.11, -0.41, 0.14), (0.19, 0.25, 0.11), m_shoe,  parent=seated_legs, radius=0.012)

    # 3. Fix 8 & Fix 1: Custom EMBARRASSED face overlay (rosy pink blush + wide worried eyes + grimace!)
    #    Parented directly to GF's head_Pivot, sits cleanly right over her front face!
    bpy.context.view_layer.update()
    hp = gf.pivots.get("head") or gf.root
    # Estimate front of GF's face from existing face_map vertices if available
    fx, fy, fz = 0.0, -0.19, 1.44
    for fv in gf.face_map.values():
        fobj = fv[0] if isinstance(fv, (list, tuple)) else fv
        if fobj and fobj.type == "MESH" and len(fobj.data.vertices) > 0:
            avg = Vector((0, 0, 0))
            min_y = 1e9
            for v in fobj.data.vertices:
                wv = fobj.matrix_world @ v.co
                avg += wv
                min_y = min(min_y, wv.y)
            avg /= len(fobj.data.vertices)
            fx, fy, fz = avg.x, min_y - 0.012, avg.z
            break

    emb_root = bpy.data.objects.new("GF_EmbarrassedFace", None)
    bpy.context.scene.collection.objects.link(emb_root)
    emb_root.parent = hp
    emb_root.location = hp.matrix_world.inverted() @ Vector((fx, fy, fz))

    m_blush = make_mat("GFBlushPink", (0.98, 0.36, 0.48), rough=0.35, emit=0.22)
    m_eyew  = make_mat("GFEmbEyeW",   (0.99, 0.99, 1.00), rough=0.18, emit=0.10)
    m_eyeb  = make_mat("GFEmbEyeB",   (0.03, 0.03, 0.04), rough=0.18)
    m_grim  = make_mat("GFEmbGrimace",(0.98, 0.98, 1.00), rough=0.25)

    # Rosy pink blush ovals on both cheeks
    add_sphere("GFBlushL", (-0.105, -0.004, -0.020), 0.045, m_blush, scale=(1.15, 0.25, 0.65), parent=emb_root)
    add_sphere("GFBlushR", ( 0.105, -0.004, -0.020), 0.045, m_blush, scale=(1.15, 0.25, 0.65), parent=emb_root)
    # Wide embarrassed/worried eyes + tilted worried brows
    for sx in (-0.068, 0.068):
        add_sphere(f"GFEmbEW_{sx}", (sx, 0.0, 0.036), 0.034, m_eyew, scale=(1.0, 0.30, 1.15), parent=emb_root)
        add_sphere(f"GFEmbEP_{sx}", (sx, -0.010, 0.034), 0.016, m_eyeb, scale=(1.0, 0.35, 1.0), parent=emb_root)
        add_box(f"GFEmbBr_{sx}", (sx, -0.008, 0.088), (0.068, 0.014, 0.016), m_eyeb, rot=(0, 0.32 if sx < 0 else -0.32, 0), parent=emb_root)
    # Clenched embarrassed grimace mouth (dark outline + white clenched teeth)
    add_box("GFEmbMouthBg", (0.0, -0.006, -0.056), (0.115, 0.016, 0.042), m_eyeb, parent=emb_root)
    add_box("GFEmbTeeth",   (0.0, -0.012, -0.056), (0.095, 0.012, 0.026), m_grim, parent=emb_root)
    add_box("GFEmbTeethLn", (0.0, -0.016, -0.056), (0.095, 0.008, 0.006), m_eyeb, parent=emb_root)

    return seated_legs, emb_root


def build_props_and_fx(hero, brother, gf):
    m_bball_or = make_mat("BasketballOrange", (0.92, 0.34, 0.06), rough=0.38)
    m_bball_ln = make_mat("BasketballSeam", (0.05, 0.05, 0.06), rough=0.45)

    # Fix 4: High-contrast BLACK PA MICROPHONE
    m_mic_blk = make_mat("BlackPAMicBody", (0.04, 0.04, 0.05), rough=0.22, metallic=0.65)
    m_mic_ring = make_mat("BlackPAMicRing", (0.85, 0.87, 0.90), rough=0.18, metallic=0.90)
    m_mic_grille = make_mat("BlackPAMicGrille", (0.12, 0.13, 0.16), rough=0.35, metallic=0.80)

    m_ring_gold = make_mat("PASoundRingGold", (1.0, 0.80, 0.12), rough=0.15, emit=2.6)
    m_ring_red = make_mat("PASoundRingRed", (1.0, 0.18, 0.26), rough=0.15, emit=2.6)

    # Fix 2: GIANT RECTANGULAR JUICE BOX materials (vibrant orange carton + yellow-orange label + bendy straw)
    m_juice_or = make_mat("JuiceBoxOrange", (0.98, 0.44, 0.06), rough=0.26)
    m_juice_yel = make_mat("JuiceBoxYellow", (1.0, 0.78, 0.10), rough=0.26)
    m_juice_wh = make_mat("JuiceBoxWhite", (0.98, 0.98, 0.99), rough=0.30)
    m_straw_red = make_mat("JuiceStrawRed", (0.94, 0.10, 0.16), rough=0.24)

    # Fix 3: WHITE BABY BIB with pink trim & pink "BABY" text
    m_bib_pink = make_mat("BabyBibPink", (0.96, 0.32, 0.64), rough=0.40)
    m_bib_white = make_mat("BabyBibWhite", (0.99, 0.99, 1.0), rough=0.36)
    m_bib_gold = make_mat("BabyBibGold", (1.0, 0.86, 0.18), rough=0.22)
    m_sweat = make_mat("HeroSweatBlue", (0.16, 0.72, 1.0), rough=0.08, emit=0.60)

    def make_bball_meshes(prefix, parent):
        add_sphere(f"{prefix}_Sphere", (0, 0, 0), 0.145, m_bball_or, parent=parent)
        add_torus(f"{prefix}_Seam1", (0, 0, 0), 0.145, 0.006, m_bball_ln, rot=(0, 0, 0), parent=parent)
        add_torus(f"{prefix}_Seam2", (0, 0, 0), 0.145, 0.006, m_bball_ln, rot=(math.pi / 2, 0, 0), parent=parent)

    # 1. BASKETBALL IN HERO'S HAND (0.00-7.25s) + FREE BOUNCING BASKETBALL (7.25-25.03s, Fix 5: never vanishes!)
    basketball = bpy.data.objects.new("BasketballHandRoot", None)
    bpy.context.scene.collection.objects.link(basketball)
    basketball.parent = hero.hand_sockets["r_arm"]
    basketball.location = (0.04, -0.06, 0.02)
    make_bball_meshes("BBallHand", basketball)

    basketball_free = bpy.data.objects.new("BasketballFreeRoot", None)
    bpy.context.scene.collection.objects.link(basketball_free)
    make_bball_meshes("BBallFree", basketball_free)

    # 2. Fix 4: BLACK PA MICROPHONE parented to Brother's RIGHT hand at CHEST HEIGHT (never blocks his yelling face!)
    pa_mic = bpy.data.objects.new("BlackPAMicRoot", None)
    bpy.context.scene.collection.objects.link(pa_mic)
    pa_mic.parent = brother.hand_sockets["r_arm"]
    pa_mic.location = (0.04, -0.02, -0.03)
    pa_mic.rotation_euler = (1.62, 0.0, 0.18)
    add_cyl("PAMicHandle", (0, 0, 0.02), 0.034, 0.26, m_mic_blk, parent=pa_mic)
    add_torus("PAMicChromeBand", (0, 0, 0.15), 0.045, 0.010, m_mic_ring, parent=pa_mic)
    add_sphere("PAMicBallGrille", (0, 0, 0.21), 0.068, m_mic_grille, parent=pa_mic)
    add_cyl("PAMicCordStub", (0, 0, -0.14), 0.013, 0.10, m_mic_blk, parent=pa_mic)

    # 3. Fix 4: 3 FLAT thin rings (thickness 0.02, yellow + pink, alpha 0.6) centered on Brother's HEAD
    def make_flat_thin_ring(rname, rgba_alpha, r_inner=0.22, r_outer=0.24, z_thick=0.02):
        mat = bpy.data.materials.new(rname + "_Mat")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (rgba_alpha[0], rgba_alpha[1], rgba_alpha[2], 1.0)
        bsdf.inputs["Emission Color"].default_value = (rgba_alpha[0], rgba_alpha[1], rgba_alpha[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = 2.2
        bsdf.inputs["Roughness"].default_value = 0.20
        bsdf.inputs["Alpha"].default_value = rgba_alpha[3]
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        segs = 48
        bm = bmesh.new()
        in_top, in_bot, out_top, out_bot = [], [], [], []
        hz = z_thick * 0.5
        for si in range(segs):
            ang = 2.0 * math.pi * si / segs
            ca, sa = math.cos(ang), math.sin(ang)
            in_top.append(bm.verts.new((r_inner * ca, -hz, r_inner * sa)))
            in_bot.append(bm.verts.new((r_inner * ca,  hz, r_inner * sa)))
            out_top.append(bm.verts.new((r_outer * ca, -hz, r_outer * sa)))
            out_bot.append(bm.verts.new((r_outer * ca,  hz, r_outer * sa)))
        for si in range(segs):
            sn = (si + 1) % segs
            bm.faces.new((in_top[si], out_top[si], out_top[sn], in_top[sn]))
            bm.faces.new((in_bot[sn], out_bot[sn], out_bot[si], in_bot[si]))
            bm.faces.new((out_top[si], out_bot[si], out_bot[sn], out_top[sn]))
            bm.faces.new((in_bot[si], in_top[si], in_top[sn], in_bot[sn]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(rname + "_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        ob = bpy.data.objects.new(rname, mesh)
        bpy.context.scene.collection.objects.link(ob)
        ob.data.materials.append(mat)
        shade_smooth(ob)
        return ob

    sound_rings = []
    ring_colors = [
        (1.00, 0.86, 0.14, 0.60),  # yellow alpha 0.6
        (1.00, 0.34, 0.68, 0.60),  # pink alpha 0.6
        (1.00, 0.86, 0.14, 0.60),  # yellow alpha 0.6
    ]
    for ri, rcol in enumerate(ring_colors):
        sr = make_flat_thin_ring(f"PAFlatRing_{ri}", rcol, r_inner=0.23, r_outer=0.25, z_thick=0.02)
        sr.location = (4.35, 2.86, 1.56)
        sound_rings.append(sr)

    # 4. Fix 2: GIANT RECTANGULAR JUICE BOX in Brother's LEFT hand (carton + orange label + bendy straw on top!)
    #    rotation_euler=(1.32, 0, 0) cancels arm pitch so carton faces camera dead-upright!
    juice_box = bpy.data.objects.new("GiantJuiceBoxRoot", None)
    bpy.context.scene.collection.objects.link(juice_box)
    juice_box.parent = brother.hand_sockets["l_arm"]
    juice_box.location = (-0.06, 0.02, -0.06)
    juice_box.rotation_euler = (1.32, 0.0, -0.14)
    add_rounded_box("JuiceCarton", (0, 0, 0.0), (0.34, 0.20, 0.48), [m_juice_or, m_juice_or, m_juice_yel, m_juice_or, m_juice_or, m_juice_or], parent=juice_box, radius=0.018)
    j_png = render_sign_png("juice_label_v3.png", [("ORANGE", 96), ("JUICE", 155)], bg=(252, 134, 18), border=(255, 232, 68), colors=[(255, 255, 255), (255, 248, 120)], size=(512, 512))
    add_sign_panel("JuiceFrontLabel", (0, -0.104, 0.0), 0.30, 0.42, j_png, parent=juice_box, emit=0.35)
    # White & red bendy straw sticking cleanly out top of carton!
    add_cyl("JuiceStrawVert", (0.07, 0.0, 0.33), 0.020, 0.20, m_juice_wh, parent=juice_box)
    add_cyl("JuiceStrawTip", (0.13, -0.03, 0.43), 0.020, 0.14, m_straw_red, rot=(0.45, 0.65, 0), parent=juice_box)

    # 5. Fix 3: WHITE BABY BIB with PINK "BABY" TEXT (held in Brother's RIGHT hand 14.80-17.85s, then on Hero's neck 17.85-25.03s!)
    bib_hand = build_baby_bib_mesh("WhiteBibHand", m_bib_pink, m_bib_white, m_bib_gold, parent=brother.hand_sockets["r_arm"], scale=1.0)
    bib_hand.location = (0.04, 0.02, -0.06)
    bib_hand.rotation_euler = (1.35, 0.0, 0.12)

    bib_neck = build_baby_bib_mesh("WhiteBibOnHeroNeck", m_bib_pink, m_bib_white, m_bib_gold, parent=hero.root, scale=1.05)
    bib_neck.location = (0.0, -0.20, 0.98)
    bib_neck.rotation_euler = (0.08, 0.0, 0.0)

    # 6. Rule 8: Blue Sweat Drop accurately mounted on HERO'S RIGHT TEMPLE (directly on forehead corner, NEVER near wrist!)
    bpy.context.view_layer.update()
    hp = hero.pivots.get("head") or hero.root
    # Head pivot is at Hero's neck (z ~ 1.24); right temple is cleanly +0.16 X, -0.18 Y, +0.26 Z above pivot!
    hp_w = hp.matrix_world.translation
    sweat_drop = bpy.data.objects.new("HeroSweatDrop", None)
    bpy.context.scene.collection.objects.link(sweat_drop)
    sweat_drop.parent = hp
    sweat_drop.location = hp.matrix_world.inverted() @ Vector((hp_w.x + 0.155, hp_w.y - 0.185, hp_w.z + 0.24))
    add_sphere("SweatDropMesh", (0, 0, 0), 0.036, m_sweat, scale=(0.75, 0.75, 1.45), parent=sweat_drop)

    # 7. GF Extras (90-deg seated legs + embarrassed blush/grimace face + hide stray hip bar)
    gf_seated_legs, gf_emb_face = build_gf_extras(gf)

    # Fix 7: Grounded soft contact shadow discs under players & ball for crisp floor contact!
    m_contact = make_mat("GroundContactShadow", (0.14, 0.08, 0.03), rough=0.85)
    for cname, cparent, crad, cz in [
        ("HeroContactShadow",  hero.root,            0.34, 0.004),
        ("BroContactShadow",   brother.root,         0.34, 0.004),
        ("GFContactShadow",    gf.root,              0.30, 0.004),
        ("BBallContactShadow", basketball_free,      0.16, -0.140),
    ]:
        sh = add_cyl(cname, (0.0, 0.0, cz), crad, 0.003, m_contact, verts=24, parent=cparent)
        sh.scale = (1.0, 0.72, 1.0)

    return {
        "basketball": basketball,
        "basketball_free": basketball_free,
        "pa_mic": pa_mic,
        "sound_rings": sound_rings,
        "juice_box": juice_box,
        "bib_hand": bib_hand,
        "bib_neck": bib_neck,
        "sweat_drop": sweat_drop,
        "gf_seated_legs": gf_seated_legs,
        "gf_emb_face": gf_emb_face,
    }


def setup_lighting_and_render(cfg):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x = int(cfg.get("width", 720))
    sc.render.resolution_y = int(cfg.get("height", 1280))
    sc.render.resolution_percentage = 100
    sc.render.fps = int(cfg.get("fps", 30))
    sc.render.image_settings.file_format = "PNG"
    sc.render.use_motion_blur = False

    for vt, lk in (("AgX", "AgX - Medium High Contrast"), ("Filmic", "Medium High Contrast"), ("Standard", "None")):
        try:
            sc.view_settings.view_transform = vt
            sc.view_settings.look = lk
            break
        except Exception:
            continue
    sc.view_settings.exposure = 0.04

    sc.eevee.taa_render_samples = int(cfg.get("samples", 16))
    samples_val = int(cfg.get("samples", 64))
    sc.eevee.taa_render_samples = samples_val
    if hasattr(sc.eevee, "use_gtao"):
        sc.eevee.use_gtao = True
        sc.eevee.gtao_distance = 0.9
        sc.eevee.gtao_factor = 1.45
    if hasattr(sc.eevee, "use_shadows"):
        sc.eevee.use_shadows = True
    if hasattr(sc.eevee, "use_soft_shadows"):
        sc.eevee.use_soft_shadows = True
    # Enable soft EEVEE screen-space reflection on full render (samples >= 16) for glossy wood floor reflections!
    if hasattr(sc.eevee, "use_raytracing"):
        sc.eevee.use_raytracing = (samples_val >= 16)
    if hasattr(sc.eevee, "use_volumetric_shadows"):
        sc.eevee.use_volumetric_shadows = False
    if hasattr(sc.eevee, "shadow_resolution_scale"):
        sc.eevee.shadow_resolution_scale = 1.0

    # Color grade: Medium High Contrast + Saturation 1.10 via Compositor Hue/Saturation node
    sc.use_nodes = True
    cnt = sc.node_tree
    cnt.nodes.clear()
    rl = cnt.nodes.new("CompositorNodeRLayers")
    hsv = cnt.nodes.new("CompositorNodeHueSat")
    hsv.inputs["Saturation"].default_value = 1.10
    comp = cnt.nodes.new("CompositorNodeComposite")
    cnt.links.new(rl.outputs["Image"], hsv.inputs["Image"])
    cnt.links.new(hsv.outputs["Image"], comp.inputs["Image"])

    world = bpy.data.worlds.new("XenostWarmGymWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (1.0, 0.97, 0.92, 1.0)
        bg.inputs[1].default_value = 0.34

    # Warm Key Light from overhead ceiling light panels
    spot_data = bpy.data.lights.new("CourtWarmKeySpot", type="SPOT")
    spot_data.energy = 780
    spot_data.color = (1.0, 0.90, 0.72)
    spot_data.spot_size = math.radians(58)
    spot_data.spot_blend = 0.42
    spot_data.shadow_soft_size = 0.28
    spot_obj = bpy.data.objects.new("CourtWarmKeySpot", spot_data)
    sc.collection.objects.link(spot_obj)
    spot_obj.location = (-0.4, -0.2, 6.80)
    spot_obj.rotation_euler = (0.12, 0.0, 0.0)

    for li, lx in enumerate((-2.5, 1.2, 4.9)):
        ldata = bpy.data.lights.new(f"GymCeilingPanelKey_{li}", type="AREA")
        ldata.energy = 235
        ldata.size = 2.6
        ldata.color = (1.0, 0.93, 0.80)
        lobj = bpy.data.objects.new(f"GymCeilingPanelKey_{li}", ldata)
        sc.collection.objects.link(lobj)
        lobj.location = (lx, 0.6, 6.85)

    # Cool Side Fill for crisp 3D rim/side separation & strong contact shadows
    cool_data = bpy.data.lights.new("GymCoolSideFill", type="AREA")
    cool_data.energy = 135
    cool_data.size = 5.5
    cool_data.color = (0.74, 0.86, 1.0)
    cool_obj = bpy.data.objects.new("GymCoolSideFill", cool_data)
    sc.collection.objects.link(cool_obj)
    cool_obj.location = (6.8, -4.6, 2.8)
    cool_obj.rotation_euler = (1.08, 0.0, 0.65)

    front_fill = bpy.data.lights.new("GymSoftFrontFill", type="AREA")
    front_fill.energy = 52
    front_fill.size = 5.0
    front_fill.color = (0.94, 0.96, 1.0)
    ff_obj = bpy.data.objects.new("GymSoftFrontFill", front_fill)
    sc.collection.objects.link(ff_obj)
    ff_obj.location = (-1.5, -4.8, 2.4)
    ff_obj.rotation_euler = (1.05, 0.0, -0.25)


def build_camera():
    sc = bpy.context.scene
    rig = bpy.data.objects.new("CamRig", None)
    sc.collection.objects.link(rig)

    cdata = bpy.data.cameras.new("MainCam")
    cdata.clip_start = 0.05
    cdata.clip_end = 150.0
    cam = bpy.data.objects.new("MainCam", cdata)
    sc.collection.objects.link(cam)
    cam.parent = rig
    cam.location = (0.0, 0.0, 0.0)
    cam.rotation_euler = (0.0, 0.0, 0.0)
    sc.camera = cam

    tgt = bpy.data.objects.new("CamTarget", None)
    sc.collection.objects.link(tgt)
    con = rig.constraints.new(type="TRACK_TO")
    con.target = tgt
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    return rig, cam, cdata, tgt


def set_gf_seated(gf, seated_legs, frame, is_seated):
    """Fix 9: Swap GF between 90-degree seated bleacher legs and real standing/walking legs cleanly!"""
    set_hierarchy_hidden(seated_legs, frame, not is_seated)
    for lk in ("l_leg", "r_leg"):
        pv = gf.pivots.get(lk)
        if pv is not None:
            set_hierarchy_hidden(pv, frame, is_seated)


def animate_episode(hero, brother, gf, world_objs, props, cam_rig, cam, cdata, tgt):
    # Hide transient props + laugh bubbles + baby jumbotron + embarrassed overlay at frame 1
    for obj in [
        props["basketball_free"], props["pa_mic"], props["juice_box"],
        props["bib_hand"], props["bib_neck"], props["sweat_drop"],
        props["gf_emb_face"], world_objs["jumbo_baby"]
    ] + props["sound_rings"] + world_objs["laugh_bubbles"]:
        set_hierarchy_hidden(obj, 1, True)
        key_pose_loc_rot(obj, 1, scale=(0.001, 0.001, 0.001), interp="CONSTANT")

    set_hierarchy_hidden(world_objs["jumbo_normal"], 1, False)
    key_pose_loc_rot(world_objs["jumbo_normal"], 1, scale=(1, 1, 1), interp="CONSTANT")
    set_hierarchy_hidden(props["basketball"], 1, False)
    key_pose_loc_rot(props["basketball"], 1, scale=(1, 1, 1), interp="CONSTANT")

    # Open gym EXIT doors cleanly 95 degrees outward into hallway!
    key_pose_loc_rot(world_objs["door_l"], 1, rot=(0, 0,  1.65), interp="CONSTANT")
    key_pose_loc_rot(world_objs["door_r"], 1, rot=(0, 0, -1.65), interp="CONSTANT")

    # =========================================================================
    # 13 AUDIO-SYNCED KINETIC SHOTS (ALL 11 EP7 v3 FIXES ENFORCED!)
    # =========================================================================

    # S01 (0.00 - 2.80s / f1-f84): "I challenged the school jock to a one-on-one basketball game..."
    # Fix 1 & Fix 7: Hero walks LEFT toward Jock (0.55 -> -0.55) with hips & feet facing left (rot_z=-1.57, zero moonwalk!),
    # then at 2s (f61) turns head toward Jock with SMUG face! Jock (#23) is at (-1.55, 0.45) 100% inside wider frame!
    hero.pose(sec(0.0), "hold_ball", head_yaw=0.0, snap=False)
    hero.walk_cycle(1, 58, (0.55, 0.45, 0.0), (-0.55, 0.45, 0.0), rot_z=-1.57, keep_arms=True)
    # At 2s (f61): head faces Jock directly (-1.57 body + head_yaw=0.0 = straight at Jock; slight camera-side turn -0.25 keeps smug face clearly visible!)
    hero.place(61, (-0.55, 0.45, 0.0), rot_z=-1.22, interp="BEZIER")
    hero.pose(61, "hold_ball", head_yaw=-0.35, snap=False)
    hero.add_idle_alive(61, 84, (-0.55, 0.45, 0.0), -1.22, base_yaw=-0.35, period=24)

    # S02 (2.80 - 4.50s / f85-f135): "...to impress my girlfriend on the bleachers,"
    set_gf_seated(gf, props["gf_seated_legs"], 1, True)
    gf.place(sec(0.0), (0.20, 3.88, -0.30), rot_z=0.06)
    gf.pose(sec(0.0), "seated_idle", head_yaw=0.10, snap=False)
    gf.add_idle_alive(85, 134, (0.20, 3.88, -0.30), 0.06, base_yaw=0.10, period=26)

    # S03 (4.50 - 5.80s / f136-f174): "and my brother offered to run the"
    brother.place(sec(0.0), (4.35, 3.12, 0.0), rot_z=0.0)
    brother.pose(sec(0.0), "idle", head_yaw=0.0, snap=False)
    brother.place(136, (4.35, 3.10, 0.0), rot_z=0.0)
    brother.pose(136, "idle", head_yaw=-0.10)
    brother.add_idle_alive(136, 174, (4.35, 3.10, 0.0), 0.0, base_yaw=-0.10, period=26)

    # S04 (5.80 - 6.65s / f175-f200): "scoreboard." — Direct cut to Jumbotron Scoreboard!

    # S05 (6.65 - 8.20s / f201-f246): "Right as I jumped for a dunk,"
    # Fix 2:
    # - Ball parented to hero hand_R for frames 1-225!
    # - Hero jumps TOWARD hoop (facing left/profile rot_z=-1.28), face looks UP AT HOOP at apex (frame 225)!
    # - Frame 240 landing: Hero lands BESIDE Jock at (-1.55, -0.25, 0.0) facing camera/3/4 (rot_z=-0.25), face clearly visible!
    # - Ball passes through hoop, bounces TWICE on court, then rests on floor!
    hero.place(201, (-1.05, 0.35, 0.0),  rot_z=-1.32, lean_x=0.0,   interp="BEZIER")
    hero.place(225, (-2.12, 0.45, 1.38), rot_z=-1.25, lean_x=0.14,  interp="BEZIER")
    hero.place(240, (-1.55, -0.25, 0.0), rot_z=-0.22, lean_x=0.0,   interp="CONSTANT")
    hero.pose(201, "dunk_jump", head_yaw=0.35)
    hp_hero = hero.pivots.get("head")
    if hp_hero:
        key_pose_loc_rot(hp_hero, 201, rot=(0.35, 0.0, 0.35), interp="BEZIER")
        key_pose_loc_rot(hp_hero, 225, rot=(0.52, 0.0, 0.32), interp="BEZIER")
        key_pose_loc_rot(hp_hero, 240, rot=(0.0,  0.0, 0.12), interp="CONSTANT")
    hero.pose(240, "idle", head_yaw=0.12, snap=False)
    hero.add_idle_alive(240, 246, (-1.55, -0.25, 0.0), -0.22, base_yaw=0.12, period=20)

    # Ball parented to hero hand_R for frames 1..225, then free ball drops through hoop & bounces twice!
    set_hierarchy_hidden(props["basketball"], 224, False)
    set_hierarchy_hidden(props["basketball"], 225, True)
    pop_visible(props["basketball_free"], 225, target_scale=(1, 1, 1))
    ball_path = [
        (225, (-2.55, 0.50, 3.18), (0.0, 0.0, 0.0)),
        (229, (-2.62, 0.50, 2.88), (0.8, 0.2, 0.0)),   # through orange rim
        (233, (-2.60, 0.49, 2.20), (1.6, 0.4, 0.0)),   # through white net
        (238, (-2.28, 0.35, 0.145),(2.8, 0.7, 0.0)),   # BOUNCE 1 on court
        (242, (-1.92, 0.22, 0.88), (3.8, 1.0, 0.0)),   # bounce 1 apex
        (246, (-1.58, 0.10, 0.145),(4.8, 1.3, 0.0)),   # BOUNCE 2 on court
        (250, (-1.38, 0.04, 0.38), (5.5, 1.5, 0.0)),   # small settle hop
        (254, (-1.22, 0.00, 0.145),(6.2, 1.7, 0.0)),   # rests permanently on floor
    ]
    for bf, bloc, brot in ball_path:
        key_pose_loc_rot(props["basketball_free"], bf, loc=bloc, rot=brot, interp="BEZIER")
    key_pose_loc_rot(props["basketball_free"], 255, loc=(-1.22, 0.00, 0.145), rot=(6.2, 1.7, 0.0), interp="CONSTANT")

    # S06 & S07 (frames 247-360): Fix 3 & Fix 4 —
    # - mic -> hand_R 271-360 (held at mouth height, yelling face visible, zero desk mic stand!)
    # - 3 FLAT thin rings (thickness 0.02, yellow + pink, alpha 0.6) centered on brother HEAD, growing radius, fade out by frame 360!
    pop_visible(props["pa_mic"], 247, frame_off=368, target_scale=(1, 1, 1))
    brother.place(247, (4.35, 3.05, 0.0), rot_z=0.06)
    brother.pose(247, "hold_mic", head_yaw=0.0)
    brother.add_idle_alive(247, 291, (4.35, 3.05, 0.0), 0.06, base_yaw=0.0, period=24)

    brother.place(292, (4.35, 3.05, 0.0), rot_z=0.06)
    brother.pose(292, "hold_mic", head_yaw=0.0)
    brother.add_idle_alive(292, 367, (4.35, 3.05, 0.0), 0.06, base_yaw=0.0, period=24)

    for ri, sr in enumerate(props["sound_rings"]):
        f_on = 300 + ri * 8
        f_peak = 342 + ri * 4
        f_off = 360
        set_hierarchy_hidden(sr, 1, True)
        set_hierarchy_hidden(sr, f_on - 1, True)
        set_hierarchy_hidden(sr, f_on, False)
        set_hierarchy_hidden(sr, f_off, True)
        # Centered on Brother's HEAD (x=4.35, z=1.56), growing radius & fading out cleanly by frame 360!
        key_pose_loc_rot(sr, max(1, f_on - 1), loc=(4.35, 2.86, 1.56), scale=(0.001, 0.001, 0.001), interp="CONSTANT")
        key_pose_loc_rot(sr, f_on,   loc=(4.35, 2.86, 1.56), scale=(0.85 + ri * 0.22, 1.0, 0.85 + ri * 0.22), interp="BEZIER")
        key_pose_loc_rot(sr, f_peak, loc=(4.35, 2.86, 1.56), scale=(1.65 + ri * 0.30, 1.0, 1.65 + ri * 0.30), interp="BEZIER")
        key_pose_loc_rot(sr, f_off - 4, loc=(4.35, 2.86, 1.56), scale=(0.20, 1.0, 0.20), interp="BEZIER")
        key_pose_loc_rot(sr, f_off,  loc=(4.35, 2.86, 1.56), scale=(0.001, 0.001, 0.001), interp="CONSTANT")

    # S08 (12.25 - 14.80s): "Then the jumbotron flashed 'BABY BALLER,'"
    set_hierarchy_hidden(world_objs["jumbo_normal"], sec(13.80) - 1, False)
    set_hierarchy_hidden(world_objs["jumbo_normal"], sec(13.80), True)
    pop_visible(world_objs["jumbo_baby"], sec(13.80), target_scale=(1, 1, 1))
    hero.place(sec(12.25), (-0.40, 0.45, 0.0), rot_z=0.08)
    hero.pose(sec(12.25), "shock", head_yaw=-0.06)
    hero.add_idle_alive(sec(12.28), sec(14.78), (-0.40, 0.45, 0.0), 0.08, base_yaw=-0.06, period=24)
    pop_visible(props["sweat_drop"], sec(13.80), target_scale=(1, 1, 1))

    # S09 (14.80 - 18.45s): "...and he sprinted onto the court with a giant juice box and a pink bib!"
    # Fix 2, Fix 3, Fix 7, Fix 10:
    # - Hero at x=-0.78, Brother sprints in to x=+0.38 -> BOTH characters + GIANT JUICE BOX (LEFT hand) + WHITE BIB (RIGHT hand) 100% INSIDE FRAME!
    # - Brother lifts Juice Box on "JUICE" (16.95s), hands/drapes WHITE BIB onto Hero's neck on "BIB!" (17.80s),
    #   then Brother's RIGHT hand drops cleanly down to IDLE (0 deg) by 18.10s while Juice Box STAYS visibly in LEFT hand!
    hero.place(sec(14.80), (-0.78, 0.45, 0.0), rot_z=-0.10)
    hero.pose(sec(14.80), "shock", head_yaw=0.12)
    hero.add_idle_alive(sec(14.83), sec(18.42), (-0.78, 0.45, 0.0), -0.10, base_yaw=0.12, period=24)

    pop_visible(props["juice_box"], sec(14.80), target_scale=(1, 1, 1))
    pop_visible(props["bib_hand"], sec(14.80), frame_off=sec(17.80), target_scale=(1, 1, 1))
    pop_visible(props["bib_neck"], sec(17.80), target_scale=(1, 1, 1))

    brother.pose(sec(14.80), "show_baby", head_yaw=0.0)
    brother.sprint(sec(14.80), sec(15.75), (2.45, 0.45, 0.0), (0.38, 0.45, 0.0), rot_z=0.16, keep_arms=True)
    brother.pose(sec(15.75), "show_baby", head_yaw=0.0, snap=False)

    pv_bl = brother.pivots.get("l_arm")
    pv_br = brother.pivots.get("r_arm")
    if pv_bl:
        # Lift Giant Juice Box on word "JUICE" (16.95s) and KEEP holding it in LEFT hand through 20.0s!
        key_pose_loc_rot(pv_bl, sec(16.80), rot=(-1.32, 0.14, 0.0), interp="BEZIER")
        key_pose_loc_rot(pv_bl, sec(17.05), rot=(-1.58, 0.16, 0.0), interp="BEZIER")
        key_pose_loc_rot(pv_bl, sec(17.50), rot=(-1.32, 0.14, 0.0), interp="BEZIER")
        key_pose_loc_rot(pv_bl, sec(19.95), rot=(-1.28, 0.14, 0.0), interp="CONSTANT")
        key_pose_loc_rot(pv_bl, sec(20.15), rot=(0.0, 0.0, 0.0), interp="CONSTANT")
    if pv_br:
        # Lift White Bib toward Hero on "BIB!" (17.75s), then drop empty RIGHT hand cleanly to IDLE (0, 0, 0) at 18.05s!
        key_pose_loc_rot(pv_br, sec(17.45), rot=(-1.35, 0.16, 0.0), interp="BEZIER")
        key_pose_loc_rot(pv_br, sec(17.78), rot=(-1.50, 0.42, 0.0), interp="BEZIER")
        key_pose_loc_rot(pv_br, sec(18.08), rot=(0.0, 0.0, 0.0), interp="BEZIER")
        key_pose_loc_rot(pv_br, sec(18.42), rot=(0.0, 0.0, 0.0), interp="CONSTANT")
    brother.add_idle_alive(sec(15.78), sec(18.42), (0.38, 0.45, 0.0), 0.16, base_yaw=0.0, period=24)

    # Fix 4: At 18.45s Brother returns to the Scorekeeper desk STILL holding the Giant Juice Box until 20.0s,
    # then at 20.0s places the Juice Box cleanly ON TOP of the Scorekeeper desk (z=1.14 -> world z=0.90 tabletop + 0.24)!
    brother.place(sec(18.45), (4.35, 3.10, 0.0), rot_z=0.0, interp="CONSTANT")
    key_pose_loc_rot(props["juice_box"], sec(19.96), loc=(-0.06, 0.02, -0.06), rot=(1.32, 0.0, -0.14), interp="CONSTANT")
    # Convert world desk spot (4.10, 2.48, 1.14) into brother.hand_sockets["l_arm"] local coords when brother is at (4.35, 3.10, 0.0) & l_arm=(0,0,0):
    # At brother=(4.35, 3.10, 0.0), l_arm socket world is approx (4.35 + 0.35, 3.10 - 0.04, 0.90), so local (-0.60, -0.58, 0.24) lands squarely on the desk!
    bpy.context.view_layer.update()
    brother.root.location = (4.35, 3.10, 0.0)
    brother.root.rotation_euler = (0.0, 0.0, 0.0)
    if pv_bl:
        pv_bl.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    sock_l = brother.hand_sockets["l_arm"]
    desk_local = sock_l.matrix_world.inverted() @ Vector((4.10, 2.48, 1.14))
    key_pose_loc_rot(props["juice_box"], sec(20.00), loc=desk_local, rot=(0.0, 0.0, 0.22), interp="CONSTANT")

    # S10 (18.45 - 20.75s): "The entire bleachers burst out laughing!"
    hero.place(sec(18.45), (-3.60, 0.45, 0.0), rot_z=0.0)
    gf.place(sec(18.45), (0.20, 3.88, -0.30), rot_z=0.06)
    gf.pose(sec(18.45), "seated_idle", head_yaw=0.0)
    gf.add_idle_alive(sec(18.48), sec(20.72), (0.20, 3.88, -0.30), 0.06, base_yaw=0.0, period=24)
    pop_visible(props["gf_emb_face"], sec(18.45), frame_off=sec(22.25), target_scale=(1, 1, 1))

    for bi, lb in enumerate(world_objs["laugh_bubbles"]):
        pop_visible(lb, sec(18.50) + bi * 2, frame_off=sec(20.75), target_scale=(1, 1, 1))

    # S11 & S12 (frames 624-705): Fix 5 —
    # - Frames 631-660: rotate both hand bones up so hands physically touch her face/eyes on word "COVERED" (frame 631),
    #   hold through frame 660, then turn (f660-668) and walk out (f668-705) with HANDS STILL AT FACE (keep_arms=True)!
    set_gf_seated(gf, props["gf_seated_legs"], 624, False)
    gf.place(624, (0.20, 2.75, 0.0), rot_z=0.04, interp="CONSTANT")
    gf.pose(624, "idle", head_yaw=0.0, snap=True)
    gf.pose(627, "idle", head_yaw=0.0, snap=False)
    gf.pose(631, "hands_face", head_yaw=0.0, snap=False)
    gf.pose(660, "hands_face", head_yaw=0.0, snap=False)
    # Turn right toward gym EXIT (660 -> 668) with hands STILL covering face!
    key_pose_loc_rot(gf.root, 660, loc=(0.20, 2.75, 0.0), rot=(0.0, 0.0, 0.04), interp="BEZIER")
    key_pose_loc_rot(gf.root, 668, loc=(0.45, 2.75, 0.0), rot=(0.0, 0.0, 1.57), interp="CONSTANT")

    # Walk out through open EXIT doorway (668-705) with keep_arms=True so hands stay covering her face!
    gf.walk_cycle(668, 705, (6.90, -0.30, 0.0), (9.45, -0.30, 0.0), rot_z=1.57, keep_arms=True)

    # S13 (23.50 - 25.03s): "Comment what you'd do!"
    # Move Jock cleanly out to x=-2.45 so Hero is 100% alone on court with zero sliced Jock arm on left edge!
    key_pose_loc_rot(world_objs["jock"], sec(23.50), loc=(-2.45, 0.45, 0.0), interp="CONSTANT")
    hero.place(sec(23.50), (-0.40, 0.45, 0.0), rot_z=0.0)
    hero.pose(sec(23.50), "shrug", head_yaw=0.0)
    hero.add_idle_alive(sec(23.53), sec(25.03), (-0.40, 0.45, 0.0), 0.0, base_yaw=0.0, period=26)

    # =========================================================================
    # M4: FACE LOCK (Hero excited "roar" on dunk 7-8s; Brother open-mouth "roar" 8.20-12.25s!)
    # =========================================================================
    hero.set_faces([
        (sec(0.0),   "smug"),
        (sec(6.65),  "roar"),
        (sec(7.90),  "smile"),
        (sec(12.25), "horror"),
        (sec(23.50), "sad"),
    ])
    brother.set_faces([
        (sec(0.0),   "smug"),
        (sec(4.50),  "smile"),
        (sec(8.20),  "roar"),
        (sec(14.80), "laugh"),
    ])
    gf.set_faces([
        (sec(0.0),   "smile"),
        (sec(18.45), "shocked"),
        (sec(20.75), "shocked"),
    ])

    # =========================================================================
    # 13 CLEANLY FRAMED CAMERA SHOTS (ZERO SLICED ARMS, ZERO BLACK FRAMES!)
    # =========================================================================
    shots = [
        # S01 (0.00-2.80s): Wider court framing (-0.65, -5.35, 1.26) so Hero AND Jock #23 are 100% inside frame!
        (0.00,  2.80,  (-0.65, -5.35, 1.26), (-0.65, -4.95, 1.26), (-0.65, 0.45, 1.06), (-0.65, 0.45, 1.06), 27, 29,  0.0, None, 0.0),
        # S02 (2.80-4.50s): Medium shot of GF SEATED ON Bleacher Bench 0 (90-deg hips/knees clearly visible)
        (2.80,  4.50,  (0.20, 0.55, 1.26),   (0.20, 0.78, 1.26),   (0.20, 3.75, 0.92),  (0.20, 3.75, 0.92),  35, 37,  4.5, None, 0.0),
        # S03 (4.50-5.80s): Donkey-Cap Brother behind "SCOREKEEPER" table, arms idle (-5 deg tilt)
        (4.50,  5.80,  (4.35, -0.35, 1.28),  (4.35, -0.10, 1.28),  (4.35, 2.85, 1.08),  (4.35, 2.85, 1.08),  35, 37, -5.0, None, 0.0),
        # S04 (5.80-6.65s): Direct cut to JUMBOTRON SCOREBOARD on word "SCOREBOARD."
        (5.80,  6.65,  (0.40, 0.35, 3.75),   (0.40, 0.75, 3.75),   (0.40, 4.75, 4.35),  (0.40, 4.75, 4.35),  36, 40,  0.0, None, 0.0),
        # S05 (6.65-8.20s): Low angle from baseline under hoop (-3.35, -2.55, 0.85) so hoop + hero + ball all inside frame at apex, then tilts down to follow bounce & landing beside Jock!
        (6.65,  8.20,  (-3.35, -2.55, 0.85), (-3.35, -2.55, 0.85), (-2.05, 0.35, 2.25), (-1.75, 0.15, 1.15), 25, 25,  0.0, None, 0.0),
        # S06 (8.20-9.70s): Medium close-up on Brother yelling with BLACK PA MIC at chest height (face 100% visible! Fix 4!)
        (8.20,  9.70,  (4.35, 0.05, 1.34),   (4.35, 0.28, 1.34),   (4.35, 3.05, 1.28),  (4.35, 3.05, 1.30),  37, 40, -5.5, None, 0.0),
        # S07 (9.70-12.25s): Brother yelling "nap!" — mic at chest height, head-centered rings 100% inside frame! (Fix 4!)
        (9.70,  12.25, (4.35, -0.55, 1.34),  (4.35, -0.28, 1.34),  (4.35, 3.00, 1.34),  (4.35, 3.00, 1.34),  33, 35,  5.0, 9.75, 0.08),
        # S08 (12.25-14.80s): Low-angle framing Hero (full arms inside!) + flashing "BABY BALLER!" Jumbotron + floor ball!
        (12.25, 14.80, (-0.10, -4.65, 1.20), (-0.10, -4.35, 1.20), (-0.10, 2.15, 2.25), (-0.10, 2.15, 2.28), 27, 29, -4.5, None, 0.0),
        # S09 (14.80-18.45s): Wide balanced 2-shot — Hero & Brother + GIANT JUICE BOX (LEFT) + WHITE BIB (RIGHT) 100% INSIDE FRAME!
        (14.80, 18.45, (-0.12, -4.45, 1.24), (-0.12, -4.08, 1.24), (-0.12, 0.45, 1.10), (-0.12, 0.45, 1.12), 28, 31,  4.0, None, 0.0),
        # S10 (18.45-20.75s): Bleacher crowd bouncing every 20f + seated GF with EMBARRASSED face (zero corner hair!)
        (18.45, 20.75, (-0.25, -0.15, 1.42), (-0.25,  0.12, 1.42), (-0.25, 4.35, 1.32), (-0.25, 4.35, 1.32), 30, 32, -4.0, None, 0.0),
        # S11 (20.75-22.20s): Fix 1 CRITICAL — Crystal-clear CLOSE-UP of GF raising BOTH HANDS to cover embarrassed face!
        (20.75, 22.20, (0.20, 0.55, 1.32),   (0.20, 0.80, 1.32),   (0.20, 2.75, 1.22),  (0.20, 2.75, 1.24),  38, 41,  5.0, None, 0.0),
        # S12 (22.20-23.50s): Tracking shot — GF walks briskly out open EXIT doorway (still in frame until cut!)
        (22.20, 23.50, (6.50, -3.65, 1.24),  (6.95, -3.65, 1.24),  (8.10, -0.30, 1.18), (8.60, -0.30, 1.18), 33, 33,  0.0, None, 0.0),
        # S13 (23.50-25.03s): Hero alone on court wearing WHITE BIB ("BABY"), full arms inside frame (no edge clip!)
        (23.50, 25.03, (-0.40, -2.95, 1.22), (-0.40, -2.60, 1.22), (-0.40, 0.45, 1.12), (-0.40, 0.45, 1.14), 34, 37,  0.0, None, 0.0),
    ]

    for s0, s1, c0, c1, t0, t1, l0, l1, roll_deg, shake_s, shake_amp in shots:
        f0 = sec(s0)
        f1 = max(f0 + 1, sec(s1) - 1)
        key_pose_loc_rot(cam_rig, f0, loc=c0, interp="LINEAR")
        key_pose_loc_rot(cam_rig, f1, loc=c1, interp="CONSTANT")
        key_pose_loc_rot(tgt, f0, loc=t0, interp="LINEAR")
        key_pose_loc_rot(tgt, f1, loc=t1, interp="CONSTANT")
        key_pose_loc_rot(cam, f0, rot=(0.0, 0.0, math.radians(roll_deg)), interp="CONSTANT")
        key_pose_loc_rot(cam, f1, rot=(0.0, 0.0, math.radians(roll_deg)), interp="CONSTANT")
        cdata.lens = l0
        cdata.keyframe_insert(data_path="lens", frame=f0)
        cdata.lens = l1
        cdata.keyframe_insert(data_path="lens", frame=f1)

        if shake_s is not None and shake_amp > 0.0:
            fs = sec(shake_s)
            for k in range(4):
                fk = fs + k
                if f0 < fk < f1:
                    u = (fk - f0) / max(1, f1 - f0)
                    sign = 1.0 if (k % 2 == 0) else -1.0
                    tx = t0[0] + (t1[0] - t0[0]) * u + sign * shake_amp
                    ty = t0[1] + (t1[1] - t0[1]) * u
                    tz = t0[2] + (t1[2] - t0[2]) * u + sign * shake_amp * 0.65
                    key_pose_loc_rot(tgt, fk, loc=(tx, ty, tz), interp="LINEAR")
            if f0 < fs + 4 < f1:
                u = (fs + 4 - f0) / max(1, f1 - f0)
                key_pose_loc_rot(tgt, fs + 4, loc=(t0[0] + (t1[0] - t0[0]) * u, t0[1] + (t1[1] - t0[1]) * u, t0[2] + (t1[2] - t0[2]) * u), interp="LINEAR")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--start-frame", type=int, default=1)
    p.add_argument("--end-frame", type=int, default=1)
    p.add_argument("--frame-list", type=str, default="")
    p.add_argument("--out-dir", type=str, default="png")
    p.add_argument("--config", type=str, default="config.json")
    args = p.parse_args(argv)

    with open(args.config, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    clear_scene()
    setup_lighting_and_render(cfg)
    world_objs = build_school_gymnasium()

    # FIX 1:
    # - HERO = Exact Roblox Boy 3D Model (hero_red.py / ai_studio_code_(13).html) — untouched!
    hero = ActorRig("Hero", build_hero_red(), target_height=1.86)
    # - BROTHER = Exact 1:1 bpy port of ai_studio_code (11).html (Roblox Donkey Cap NPC) — exact brown/red DONKEY cap, R6 Lathe head, white drawstrings, striped cuff!
    brother = ActorRig("Brother", build_donkey_cap_brother(), target_height=1.88)
    # - GIRLFRIEND = Detailed repo model (hide any stray handheld accessory so both hands cover face cleanly!)
    gf = ActorRig("GF", build_hero_gf(location=(0, 0, 0), rot_z=0.0, default_face="smile", name="HeroGF"), target_height=1.78)
    for obj in walk_descendants(gf.root):
        if obj.type == "MESH" and any(k in obj.name.lower() for k in ("bag", "purse", "book", "phone", "clutch", "box", "prop", "handbag", "strap", "case")):
            obj.hide_viewport = True
            obj.hide_render = True

    props = build_props_and_fx(hero, brother, gf)
    cam_rig, cam, cdata, tgt = build_camera()
    animate_episode(hero, brother, gf, world_objs, props, cam_rig, cam, cdata, tgt)

    sc = bpy.context.scene
    sc.frame_start = 1
    sc.frame_end = int(cfg.get("frames", 751))
    os.makedirs(args.out_dir, exist_ok=True)

    if args.frame_list.strip():
        frames = [int(x.strip()) for x in args.frame_list.split(",") if x.strip()]
    else:
        frames = list(range(args.start_frame, args.end_frame + 1))

    for f in frames:
        sc.frame_set(f)
        sc.render.filepath = os.path.join(args.out_dir, f"{f:06d}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
