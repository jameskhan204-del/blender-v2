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

from hero_red import build_hero_red
from characters.hero_brother import build_hero_brother
from characters.hero_gf import build_hero_gf

FPS = 30
TEX_DIR = "/tmp/ep7_tex"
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


def make_gym_floor_mat(name="GymHardwoodFloor"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 9.0, 1.0)
    chk = nt.nodes.new("ShaderNodeTexChecker")
    chk.inputs["Color1"].default_value = (0.86, 0.62, 0.34, 1.0)
    chk.inputs["Color2"].default_value = (0.76, 0.52, 0.27, 1.0)
    chk.inputs["Scale"].default_value = 14.0

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.8
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.45

    bsdf.inputs["Roughness"].default_value = 0.22
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.55

    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], chk.inputs["Vector"])
    nt.links.new(chk.outputs["Color"], mix.inputs["A"])
    nt.links.new(ao.outputs["AO"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_image_mat(name, img_path, emit=0.45, rough=0.25, metallic=0.20):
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
    bsdf.inputs["Emission Strength"].default_value = emit
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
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


def attach_sunglasses_to_actor(actor):
    """Brother wears sleek dark sunglasses over his red hair/black hoodie."""
    bpy.context.view_layer.update()
    hp = actor.pivots.get("head") or actor.root
    m_frame = make_mat("BrotherShadeFrame", (0.03, 0.03, 0.04), rough=0.14, metallic=0.45)
    m_lens = make_mat("BrotherShadeLens", (0.04, 0.06, 0.12), rough=0.04, metallic=0.90)

    shades_root = bpy.data.objects.new(f"{actor.name}_Sunglasses", None)
    bpy.context.scene.collection.objects.link(shades_root)
    shades_root.parent = hp
    shades_root.location = hp.matrix_world.inverted() @ Vector((0.0, -0.20, 1.36))

    add_box("ShadeBridge", (0.0, 0.0, 0.015), (0.36, 0.03, 0.032), m_frame, parent=shades_root)
    add_box("ShadeLensL", (-0.095, -0.008, 0.0), (0.14, 0.035, 0.088), m_lens, parent=shades_root)
    add_box("ShadeLensR", (0.095, -0.008, 0.0), (0.14, 0.035, 0.088), m_lens, parent=shades_root)
    add_box("ShadeArmL", (-0.18, 0.12, 0.01), (0.025, 0.24, 0.028), m_frame, parent=shades_root)
    add_box("ShadeArmR", (0.18, 0.12, 0.01), (0.025, 0.24, 0.028), m_frame, parent=shades_root)


def style_hero_main_character(hero):
    """Main Hero (Brown Spiky Hair + Black Hoodie + High-Detail Custom 3D Faces)."""
    bpy.context.view_layer.update()
    face_objs = set()
    for fv in hero.face_map.values():
        if isinstance(fv, (list, tuple)):
            face_objs.update(fv)
        elif fv is not None:
            face_objs.add(fv)

    cap_keywords = ("cap", "hat", "brim", "visor", "donkey", "bill", "badge", "logo")
    for obj in walk_descendants(hero.root):
        if obj.type != "MESH":
            continue
        if obj in face_objs:
            obj.hide_viewport = True
            obj.hide_render = True
            continue
        nm = obj.name.lower()
        is_cap = any(k in nm for k in cap_keywords)
        if not is_cap:
            for slot in obj.material_slots:
                if slot.material and any(k in slot.material.name.lower() for k in cap_keywords):
                    is_cap = True
                    break
        if is_cap:
            obj.hide_viewport = True
            obj.hide_render = True

    m_skin = make_mat("HeroWarmSkin", (0.94, 0.72, 0.54), rough=0.42)
    hp = hero.pivots.get("head")
    if hp is not None:
        for obj in walk_descendants(hp):
            if obj.type == "MESH" and not obj.hide_render:
                obj.data.materials.clear()
                obj.data.materials.append(m_skin)

        bpy.context.view_layer.update()
        head_meshes = [o for o in walk_descendants(hp) if o.type == "MESH" and not o.hide_render]
        if head_meshes:
            mn = Vector((1e9, 1e9, 1e9))
            mx = Vector((-1e9, -1e9, -1e9))
            for m in head_meshes:
                for v in m.bound_box:
                    wv = m.matrix_world @ Vector(v)
                    mn.x, mn.y, mn.z = min(mn.x, wv.x), min(mn.y, wv.y), min(mn.z, wv.z)
                    mx.x, mx.y, mx.z = max(mx.x, wv.x), max(mx.y, wv.y), max(mx.z, wv.z)
            h_cx, h_cy, h_cz = (mn.x + mx.x) * 0.5, (mn.y + mx.y) * 0.5, (mn.z + mx.z) * 0.5
            h_w, h_d, h_h = max(0.32, mx.x - mn.x), max(0.32, mx.y - mn.y), max(0.32, mx.z - mn.z)
            front_y, top_z = mn.y - 0.008, mx.z
        else:
            h_cx, h_cy, h_cz, h_w, h_d, h_h, front_y, top_z = 0.0, 0.0, 1.48, 0.38, 0.36, 0.38, -0.19, 1.67

        m_hair = make_mat("HeroSpikyBrownHair", (0.14, 0.08, 0.05), rough=0.45)
        m_hair_hi = make_mat("HeroHairHighlight", (0.22, 0.13, 0.08), rough=0.42)

        hair_root = bpy.data.objects.new("HeroHairRoot", None)
        bpy.context.scene.collection.objects.link(hair_root)
        hair_root.parent = hp
        hair_root.location = hp.matrix_world.inverted() @ Vector((h_cx, h_cy, top_z))

        add_sphere("HairDome", (0, 0.01, -0.02), h_w * 0.56, m_hair, scale=(1.04, 1.06, 0.52), parent=hair_root)
        add_box("HairBack", (0, h_d * 0.44, -h_h * 0.42), (h_w * 1.04, 0.09, h_h * 0.84), m_hair, parent=hair_root)
        add_box("HairSideL", (-h_w * 0.50, 0.04, -h_h * 0.28), (0.07, h_d * 0.72, h_h * 0.54), m_hair, parent=hair_root)
        add_box("HairSideR", (h_w * 0.50, 0.04, -h_h * 0.28), (0.07, h_d * 0.72, h_h * 0.54), m_hair, parent=hair_root)

        spikes = [
            (-0.14, -0.15, 0.03, (0.45, 0.35, 0.20), 0.075, 0.22, m_hair_hi),
            (-0.04, -0.17, 0.05, (0.52, 0.10, 0.05), 0.082, 0.24, m_hair),
            ( 0.07, -0.16, 0.04, (0.48, -0.20, -0.10), 0.078, 0.23, m_hair_hi),
            ( 0.16, -0.13, 0.02, (0.40, -0.45, -0.25), 0.070, 0.20, m_hair),
            (-0.12,  0.00, 0.10, (-0.10, 0.42, 0.0), 0.085, 0.24, m_hair),
            ( 0.00, -0.02, 0.13, (0.12, 0.05, 0.0), 0.095, 0.26, m_hair_hi),
            ( 0.12,  0.00, 0.10, (-0.10, -0.42, 0.0), 0.085, 0.24, m_hair),
            (-0.08,  0.12, 0.08, (-0.42, 0.25, 0.0), 0.080, 0.22, m_hair),
            ( 0.08,  0.12, 0.08, (-0.42, -0.25, 0.0), 0.080, 0.22, m_hair_hi),
        ]
        for si, (sx, sy, sz, srot, srad, sdep, smat) in enumerate(spikes):
            add_cone(f"HeroSpike_{si}", (sx, sy, sz), srad, 0.008, sdep, smat, rot=srot, verts=10, parent=hair_root)

        m_eye_w = make_mat("HeroEyeWhite", (0.99, 0.99, 1.0), rough=0.18, emit=0.10)
        m_eye_b = make_mat("HeroEyeBlack", (0.02, 0.02, 0.03), rough=0.15)
        m_brow = make_mat("HeroBrowBrown", (0.12, 0.06, 0.04), rough=0.35)
        m_mouth_dark = make_mat("HeroMouthDark", (0.14, 0.03, 0.05), rough=0.35)
        m_tongue = make_mat("HeroTonguePink", (0.88, 0.26, 0.34), rough=0.35)

        face_anchor = bpy.data.objects.new("HeroFaceAnchor", None)
        bpy.context.scene.collection.objects.link(face_anchor)
        face_anchor.parent = hp
        face_anchor.location = hp.matrix_world.inverted() @ Vector((h_cx, front_y, h_cz))

        new_face_map = {}

        def make_face_group(fname):
            fg = bpy.data.objects.new(f"HeroFace_{fname}", None)
            bpy.context.scene.collection.objects.link(fg)
            fg.parent = face_anchor
            fg.location = (0, 0, 0)
            new_face_map[fname] = fg
            return fg

        fg = make_face_group("smile")
        for sx in (-0.082, 0.082):
            add_sphere(f"SmEyeW_{sx}", (sx, 0.0, 0.035), 0.042, m_eye_w, scale=(0.95, 0.30, 1.15), parent=fg)
            add_sphere(f"SmPupil_{sx}", (sx, -0.012, 0.035), 0.025, m_eye_b, scale=(0.95, 0.35, 1.15), parent=fg)
            add_box(f"SmBrow_{sx}", (sx, -0.008, 0.095), (0.085, 0.018, 0.022), m_brow, parent=fg)
        add_box("SmMouth", (0, -0.008, -0.068), (0.13, 0.018, 0.048), m_mouth_dark, parent=fg)
        add_box("SmTeeth", (0, -0.014, -0.052), (0.11, 0.012, 0.020), m_eye_w, parent=fg)

        fg = make_face_group("smug")
        for sx in (-0.082, 0.082):
            add_sphere(f"SgEyeW_{sx}", (sx, 0.0, 0.032), 0.040, m_eye_w, scale=(1.0, 0.30, 0.90), parent=fg)
            add_sphere(f"SgPupil_{sx}", (sx + 0.008, -0.012, 0.030), 0.024, m_eye_b, scale=(1.0, 0.35, 0.95), parent=fg)
        add_box("SgBrowL", (-0.082, -0.008, 0.098), (0.088, 0.018, 0.022), m_brow, rot=(0, 0.16, 0), parent=fg)
        add_box("SgBrowR", ( 0.082, -0.008, 0.088), (0.088, 0.018, 0.022), m_brow, rot=(0, -0.10, 0), parent=fg)
        add_box("SgMouth", (0.012, -0.008, -0.068), (0.12, 0.018, 0.026), m_eye_b, rot=(0, -0.14, 0), parent=fg)

        fg = make_face_group("shocked")
        for sx in (-0.085, 0.085):
            add_sphere(f"ShEyeW_{sx}", (sx, 0.0, 0.038), 0.052, m_eye_w, scale=(1.0, 0.32, 1.20), parent=fg)
            add_sphere(f"ShPupil_{sx}", (sx, -0.015, 0.038), 0.018, m_eye_b, scale=(1.0, 0.35, 1.0), parent=fg)
            add_box(f"ShBrow_{sx}", (sx, -0.008, 0.118), (0.090, 0.018, 0.022), m_brow, rot=(0, 0.22 if sx < 0 else -0.22, 0), parent=fg)
        add_sphere("ShMouth", (0, -0.008, -0.072), 0.055, m_mouth_dark, scale=(0.95, 0.35, 1.25), parent=fg)
        add_sphere("ShTongue", (0, -0.014, -0.102), 0.032, m_tongue, scale=(1.0, 0.30, 0.65), parent=fg)

        fg = make_face_group("horror")
        for sx in (-0.086, 0.086):
            add_sphere(f"HoEyeW_{sx}", (sx, 0.0, 0.038), 0.056, m_eye_w, scale=(1.05, 0.32, 1.25), parent=fg)
            add_sphere(f"HoPupil_{sx}", (sx, -0.016, 0.036), 0.015, m_eye_b, scale=(1.0, 0.35, 1.0), parent=fg)
            add_box(f"HoBrow_{sx}", (sx, -0.008, 0.116), (0.092, 0.018, 0.024), m_brow, rot=(0, 0.32 if sx < 0 else -0.32, 0), parent=fg)
        add_box("HoMouth", (0, -0.008, -0.075), (0.145, 0.020, 0.075), m_mouth_dark, parent=fg)
        add_box("HoTeethTop", (0, -0.015, -0.048), (0.130, 0.012, 0.018), m_eye_w, parent=fg)
        add_box("HoTeethBot", (0, -0.015, -0.100), (0.130, 0.012, 0.018), m_eye_w, parent=fg)

        fg = make_face_group("sad")
        for sx in (-0.084, 0.084):
            add_sphere(f"SdEyeW_{sx}", (sx, 0.0, 0.035), 0.046, m_eye_w, scale=(1.0, 0.30, 1.10), parent=fg)
            add_sphere(f"SdPupil_{sx}", (sx, -0.014, 0.030), 0.024, m_eye_b, scale=(1.0, 0.35, 1.05), parent=fg)
            add_box(f"SdBrow_{sx}", (sx, -0.008, 0.104), (0.092, 0.018, 0.024), m_brow, rot=(0, 0.28 if sx < 0 else -0.28, 0), parent=fg)
        add_box("SdMouth", (0, -0.008, -0.074), (0.115, 0.018, 0.026), m_eye_b, parent=fg)
        add_box("SdMouthL", (-0.062, -0.008, -0.086), (0.032, 0.018, 0.022), m_eye_b, rot=(0, 0.45, 0), parent=fg)
        add_box("SdMouthR", ( 0.062, -0.008, -0.086), (0.032, 0.018, 0.022), m_eye_b, rot=(0, -0.45, 0), parent=fg)

        hero.face_map = {k: [v] + walk_descendants(v) for k, v in new_face_map.items()}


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

    def ensure_blink_lids(self):
        """M1: Subtle skin-toned eyelid bars on head_Pivot for periodic blink loop."""
        if getattr(self, "_lids_ready", False):
            return
        self._lids_ready = True
        hp = self.pivots.get("head")
        if not hp:
            return
        bpy.context.view_layer.update()
        vis_meshes = [o for o in walk_descendants(hp) if o.type == "MESH" and not o.hide_render]
        if not vis_meshes:
            return
        mn = Vector((1e9, 1e9, 1e9))
        mx = Vector((-1e9, -1e9, -1e9))
        for m in vis_meshes:
            for v in m.bound_box:
                wv = m.matrix_world @ Vector(v)
                mn.x, mn.y, mn.z = min(mn.x, wv.x), min(mn.y, wv.y), min(mn.z, wv.z)
                mx.x, mx.y, mx.z = max(mx.x, wv.x), max(mx.y, wv.y), max(mx.z, wv.z)
        h_cx = (mn.x + mx.x) * 0.5
        eye_z = mn.z + 0.56 * (mx.z - mn.z)
        front_y = mn.y - 0.014
        lid_rgba = (0.94, 0.72, 0.54) if self.name == "Hero" else (0.92, 0.72, 0.56)
        m_lid = make_mat(f"{self.name}_BlinkLidMat", lid_rgba, rough=0.45)
        self.blink_lids = []
        for sx in (-0.084, 0.084):
            lid_w = Vector((h_cx + sx, front_y, eye_z))
            loc_l = hp.matrix_world.inverted() @ lid_w
            lid = add_box(f"{self.name}_Lid_{sx:.2f}", loc_l, (0.095, 0.022, 0.068), m_lid, parent=hp)
            lid.hide_viewport = True
            lid.hide_render = True
            lid.keyframe_insert(data_path="hide_viewport", frame=1)
            lid.keyframe_insert(data_path="hide_render", frame=1)
            self.blink_lids.append(lid)

    def add_idle_alive(self, f0, f1, base_loc, rot_z, base_yaw=0.0, base_lean=0.0, period=26):
        """M1: NO STATUES — subtle body sway + head micro-turn + 3-frame blink every 24-30 frames."""
        self.ensure_blink_lids()
        hp = self.pivots.get("head")
        step = 0
        f = f0
        while f <= f1:
            sway_y = 0.020 * (1 if (step % 2 == 1) else -1) if (f0 < f < f1) else 0.0
            dz = 0.008 if (step % 2 == 1) else 0.0
            key_pose_loc_rot(
                self.root, f,
                loc=(base_loc[0], base_loc[1], base_loc[2] + dz),
                rot=(base_lean, sway_y, rot_z),
                interp="BEZIER"
            )
            if hp is not None:
                yaw_off = 0.055 * (1 if (step % 2 == 1) else -1) if (f0 < f < f1) else 0.0
                key_pose_loc_rot(hp, f, rot=(0.0, 0.0, base_yaw + yaw_off), interp="BEZIER")
            b_start = f + period // 2
            if b_start + 3 <= f1 and getattr(self, "blink_lids", None):
                for lid in self.blink_lids:
                    lid.hide_viewport = False
                    lid.hide_render = False
                    lid.keyframe_insert(data_path="hide_viewport", frame=b_start)
                    lid.keyframe_insert(data_path="hide_render", frame=b_start)
                    lid.hide_viewport = True
                    lid.hide_render = True
                    lid.keyframe_insert(data_path="hide_viewport", frame=b_start + 3)
                    lid.keyframe_insert(data_path="hide_render", frame=b_start + 3)
            f += period
            step += 1

    def pose(self, frame, style="idle", head_yaw=0.0, snap=True):
        """M2 & M6: Clean action poses; idle = arms straight down at 0 deg; zero empty flexing."""
        if snap and frame > 1:
            for k in ("l_arm", "r_arm", "l_leg", "r_leg", "head"):
                pv = self.pivots.get(k)
                if pv:
                    set_key(pv, "rotation_euler", frame - 1, interp="CONSTANT")

        presets = {
            "idle":         {"l_arm": (0.0, 0.0, 0.0),      "r_arm": (0.0, 0.0, 0.0),      "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "hold_ball":    {"l_arm": (-0.65, 0.18, 0.0),   "r_arm": (-0.65, -0.18, 0.0),  "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "dunk_jump":    {"l_arm": (-2.45, 0.12, 0.0),   "r_arm": (-2.45, -0.12, 0.0),  "l_leg": (-0.35, 0, 0),"r_leg": (0.45, 0, 0)},
            "defense":      {"l_arm": (-1.15, -0.45, 0.0),  "r_arm": (-1.15, 0.45, 0.0),   "l_leg": (0.18, 0, 0), "r_leg": (-0.18, 0, 0)},
            "hold_mic":     {"l_arm": (0.0, 0.0, 0.0),      "r_arm": (-1.45, -0.14, 0.0),  "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "show_baby":    {"l_arm": (-1.38, -0.26, 0.0),  "r_arm": (-1.38, 0.26, 0.0),   "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "hands_face":   {"l_arm": (-2.15, 0.34, 0.0),   "r_arm": (-2.15, -0.34, 0.0),  "l_leg": (0.10, 0, 0), "r_leg": (-0.10, 0, 0)},
            "shock":        {"l_arm": (-1.10, -0.45, 0.0),  "r_arm": (-1.10, 0.45, 0.0),   "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "shrug":        {"l_arm": (-0.48, -0.44, 0.0),  "r_arm": (-0.48, 0.44, 0.0),   "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
        }
        p = presets.get(style, presets["idle"])
        for k in ("l_arm", "r_arm", "l_leg", "r_leg"):
            pv = self.pivots.get(k)
            if pv:
                key_pose_loc_rot(pv, frame, rot=p[k], interp="CONSTANT" if snap else "BEZIER")

        hp = self.pivots.get("head")
        if hp:
            key_pose_loc_rot(hp, frame, rot=(0.0, 0.0, head_yaw), interp="CONSTANT" if snap else "BEZIER")

    def walk_cycle(self, f0, f1, p0, p1, rot_z, keep_arms=False):
        """M7: Real walk cycle — opposite arm/leg swing, landing cleanly at 0 deg on f1."""
        total = max(1, f1 - f0)
        for f in range(f0, f1 + 1, 3):
            t = (f - f0) / total
            x = p0[0] + (p1[0] - p0[0]) * t
            y = p0[1] + (p1[1] - p0[1]) * t
            if f >= f1 - 2:
                self.place(f, (p1[0], p1[1], 0.0), rot_z=rot_z, lean_x=0.0, interp="BEZIER")
                for k in ("l_leg", "r_leg"):
                    pv = self.pivots.get(k)
                    if pv:
                        key_pose_loc_rot(pv, f, rot=(0.0, 0.0, 0.0), interp="BEZIER")
                if not keep_arms:
                    for k in ("l_arm", "r_arm"):
                        pv = self.pivots.get(k)
                        if pv:
                            key_pose_loc_rot(pv, f, rot=(0.0, 0.0, 0.0), interp="BEZIER")
            else:
                phase = (f - f0) * 0.28
                bob = abs(math.sin(phase)) * 0.032
                leg_sw = math.sin(phase) * 0.56
                arm_sw = -math.sin(phase) * 0.52
                self.place(f, (x, y, bob), rot_z=rot_z, lean_x=0.06, interp="LINEAR")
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
        """M7: High-stride SPRINT cycle — opposite arms/legs + forward lean + vertical bounce."""
        total = max(1, f1 - f0)
        for f in range(f0, f1 + 1, 2):
            t = (f - f0) / total
            x = p0[0] + (p1[0] - p0[0]) * t
            y = p0[1] + (p1[1] - p0[1]) * t
            phase = (f - f0) * 0.50
            bob = abs(math.sin(phase)) * 0.10
            leg_sw = math.sin(phase) * 1.12
            arm_sw = -math.sin(phase) * 1.15
            self.place(f, (x, y, bob), rot_z=rot_z, lean_x=0.26, interp="LINEAR")
            for k, val in (("l_leg", leg_sw), ("r_leg", -leg_sw)):
                pv = self.pivots.get(k)
                if pv:
                    key_pose_loc_rot(pv, f, rot=(val, 0.0, 0.0), interp="LINEAR")
            if not keep_arms:
                for k, val in (("l_arm", arm_sw), ("r_arm", -arm_sw)):
                    pv = self.pivots.get(k)
                    if pv:
                        key_pose_loc_rot(pv, f, rot=(val, 0.0, 0.0), interp="LINEAR")


def build_npc_character(name, loc, rot_z, shirt_rgb, pants_rgb, hair_rgb, hat_rgb=None, shades=False, jersey_num=None, laugh_txt=None, skin_rgb=(0.94, 0.74, 0.56), seated=False):
    """Stylized blocky Roblox character for School Jock (varsity jersey #23) and Bleacher Crowd."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    root.location = loc
    root.rotation_euler = (0.0, 0.0, rot_z)

    m_skin = make_mat(f"{name}_Skin", skin_rgb, rough=0.42)
    m_shirt = make_mat(f"{name}_Shirt", shirt_rgb, rough=0.38)
    m_stripe = make_mat(f"{name}_Stripe", (0.98, 0.98, 0.99), rough=0.35)
    m_pants = make_mat(f"{name}_Pants", pants_rgb, rough=0.52)
    m_shoe = make_mat(f"{name}_Shoe", (0.96, 0.96, 0.98), rough=0.35)
    m_hair = make_mat(f"{name}_Hair", hair_rgb, rough=0.48)
    m_black = make_mat(f"{name}_Black", (0.03, 0.03, 0.04), rough=0.15, metallic=0.35)
    m_lens = make_mat(f"{name}_Shades", (0.06, 0.08, 0.14), rough=0.05, metallic=0.85)
    m_mouth = make_mat(f"{name}_Laugh", (0.98, 0.98, 0.99), rough=0.30)

    if seated:
        # Seated pose on gym bleachers (hips at z=0.45, thighs forward along -Y, shins down)
        add_box(f"{name}_ThighL", (-0.13, -0.18, 0.46), (0.22, 0.42, 0.20), m_pants, parent=root)
        add_box(f"{name}_ThighR", ( 0.13, -0.18, 0.46), (0.22, 0.42, 0.20), m_pants, parent=root)
        add_box(f"{name}_ShinL",  (-0.13, -0.34, 0.24), (0.22, 0.20, 0.42), m_pants, parent=root)
        add_box(f"{name}_ShinR",  ( 0.13, -0.34, 0.24), (0.22, 0.20, 0.42), m_pants, parent=root)
        z_off = -0.18
    else:
        add_box(f"{name}_ShoeL", (-0.13, -0.02, 0.06), (0.23, 0.28, 0.12), m_shoe, parent=root)
        add_box(f"{name}_ShoeR", ( 0.13, -0.02, 0.06), (0.23, 0.28, 0.12), m_shoe, parent=root)
        add_box(f"{name}_LegL", (-0.13, 0, 0.41), (0.22, 0.24, 0.58), m_pants, parent=root)
        add_box(f"{name}_LegR", ( 0.13, 0, 0.41), (0.22, 0.24, 0.58), m_pants, parent=root)
        z_off = 0.0

    add_box(f"{name}_Torso", (0, 0, 0.98 + z_off), (0.50, 0.28, 0.56), m_shirt, parent=root)
    add_box(f"{name}_ChestStripe", (0, -0.145, 1.04 + z_off), (0.50, 0.02, 0.09), m_stripe, parent=root)
    add_box(f"{name}_Head", (0, 0, 1.46 + z_off), (0.38, 0.36, 0.38), m_skin, parent=root)
    add_box(f"{name}_HairTop", (0, 0.02, 1.67 + z_off), (0.42, 0.40, 0.12), m_hair, parent=root)

    if hat_rgb is not None:
        m_hat = make_mat(f"{name}_Hat", hat_rgb, rough=0.40)
        add_box(f"{name}_HatCrown", (0, 0.0, 1.72 + z_off), (0.43, 0.42, 0.14), m_hat, parent=root)
        add_box(f"{name}_HatBrim", (0, -0.24, 1.66 + z_off), (0.40, 0.18, 0.035), m_hat, parent=root)

    if shades:
        add_box(f"{name}_ShadeBridge", (0, -0.19, 1.51 + z_off), (0.36, 0.03, 0.03), m_black, parent=root)
        add_box(f"{name}_ShadeL", (-0.09, -0.195, 1.49 + z_off), (0.13, 0.035, 0.08), m_lens, parent=root)
        add_box(f"{name}_ShadeR", ( 0.09, -0.195, 1.49 + z_off), (0.13, 0.035, 0.08), m_lens, parent=root)
    else:
        add_box(f"{name}_EyeL", (-0.08, -0.185, 1.50 + z_off), (0.055, 0.02, 0.045), m_black, parent=root)
        add_box(f"{name}_EyeR", ( 0.08, -0.185, 1.50 + z_off), (0.055, 0.02, 0.045), m_black, parent=root)
    add_box(f"{name}_MouthBg", (0, -0.185, 1.38 + z_off), (0.17, 0.02, 0.08), m_black, parent=root)
    add_box(f"{name}_Teeth", (0, -0.192, 1.40 + z_off), (0.14, 0.01, 0.03), m_mouth, parent=root)

    # Arms straight down at 0 deg (M6: never empty raised arms!)
    add_box(f"{name}_ArmL", (-0.36, 0, 0.98 + z_off), (0.19, 0.22, 0.54), m_shirt, parent=root)
    add_box(f"{name}_ArmR", ( 0.36, 0, 0.98 + z_off), (0.19, 0.22, 0.54), m_shirt, parent=root)

    if jersey_num:
        j_png = render_sign_png(f"jersey_{name}.png", [(jersey_num, 220)], bg=(28, 68, 175), border=(255, 212, 48), colors=[(255, 255, 255)], size=(256, 256))
        add_sign_panel(f"{name}_JerseyBadge", (0, -0.146, 0.98 + z_off), 0.34, 0.34, j_png, parent=root, emit=0.25)

    bubble = None
    if laugh_txt:
        b_png = render_sign_png(f"laugh_{name}.png", [(laugh_txt, 150)], bg=(255, 246, 175), border=(24, 24, 30), colors=[(220, 26, 38)], size=(512, 256))
        bubble = add_sign_panel(f"{name}_LaughBubble", (0.0, -0.05, 2.08 + z_off), 0.62, 0.30, b_png, parent=root, backing_mat=m_stripe)
    return root, bubble


def build_school_gymnasium():
    """Brand-New Open-World Indoor High School Gymnasium & Jumbotron Court (zero recycled sets!)."""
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
    m_exterior_day = make_mat("GymExitDaylight", (0.74, 0.90, 1.0), rough=0.2, emit=1.35)

    # 1. Polished Maple Hardwood Basketball Court Floor (26m x 18m)
    add_box("GymCourtFloor", (1.5, 0.5, -0.05), (26.0, 18.0, 0.10), m_floor)
    # Court paint, free-throw key, center circle, and crisp white court markings
    add_box("PaintKey", (-1.45, 0.5, 0.004), (3.40, 2.80, 0.008), m_key_blue)
    add_box("BaselineLine", (-3.15, 0.5, 0.006), (0.08, 7.60, 0.010), m_line)
    add_box("SidelineBack", (1.5, 4.30, 0.006), (16.0, 0.08, 0.010), m_line)
    add_box("SidelineFront", (1.5, -3.30, 0.006), (16.0, 0.08, 0.010), m_line)
    add_box("HalfCourtLine", (3.60, 0.5, 0.006), (0.08, 7.60, 0.010), m_line)
    add_torus("CenterCircle", (3.60, 0.5, 0.006), 1.35, 0.04, m_line, rot=(0, 0, 0))
    add_torus("FreeThrowArc", (0.25, 0.5, 0.006), 1.15, 0.04, m_line, rot=(0, 0, 0))

    # 2. Enclosed High School Gym Walls, Navy Wainscoting, Ceiling Trusses & High-Bay Gym Lights
    add_box("GymBackWall", (1.5, 6.20, 3.60), (26.0, 0.30, 7.20), m_wall)
    add_box("GymBackTrim", (1.5, 6.02, 0.90), (26.0, 0.06, 1.80), m_brick)
    add_box("GymLeftWall", (-6.80, 0.5, 3.60), (0.30, 18.0, 7.20), m_wall)
    add_box("GymRightWall", (9.40, 0.5, 3.60), (0.30, 18.0, 7.20), m_wall)
    add_box("GymCeiling", (1.5, 0.5, 7.25), (26.0, 18.0, 0.22), m_wall)
    for gx in (-2.5, 2.0, 6.5):
        add_box(f"GymLightBox_{gx}", (gx, 0.6, 6.95), (2.2, 2.2, 0.14), m_steel)
        add_box(f"GymLightPanel_{gx}", (gx, 0.6, 6.86), (1.9, 1.9, 0.04), m_ceiling_light)

    # School Championship Banners on Back Wall
    b1_png = render_sign_png("gym_banner_1.png", [("TIGERS", 145), ("VARSITY", 108)], bg=(18, 42, 108), border=(245, 198, 44), colors=[(255, 224, 88), (255, 255, 255)], size=(512, 512))
    add_sign_panel("GymBannerL", (-3.8, 5.95, 5.15), 1.45, 1.65, b1_png, backing_mat=m_gold, emit=0.35)
    b2_png = render_sign_png("gym_banner_2.png", [("STATE", 145), ("CHAMPS", 118)], bg=(165, 22, 34), border=(245, 198, 44), colors=[(255, 224, 88), (255, 255, 255)], size=(512, 512))
    add_sign_panel("GymBannerR", (6.2, 5.95, 5.15), 1.45, 1.65, b2_png, backing_mat=m_gold, emit=0.35)

    # 3. Basketball Hoop & Tempered Glass Backboard at Left Court Baseline (x = -3.15, rim z = 2.95)
    add_box("HoopStanchionBase", (-3.95, 0.5, 0.55), (0.85, 0.85, 1.10), m_brick)
    add_box("HoopPost", (-3.75, 0.5, 1.95), (0.24, 0.24, 3.10), m_steel)
    add_box("HoopArm", (-3.35, 0.5, 3.25), (0.95, 0.20, 0.20), m_steel)
    add_box("BackboardFrame", (-2.95, 0.5, 3.35), (0.06, 1.68, 1.08), m_steel)
    add_box("BackboardGlass", (-2.91, 0.5, 3.35), (0.04, 1.58, 0.98), m_glass)
    add_box("ShooterSquare", (-2.88, 0.5, 3.18), (0.02, 0.54, 0.42), m_line)
    add_torus("BasketballRim", (-2.62, 0.5, 2.95), 0.24, 0.022, m_rim)
    add_cone("BasketballNet", (-2.62, 0.5, 2.74), 0.16, 0.23, 0.42, m_net)

    # 4. Giant Overhead JUMBOTRON & SCOREBOARD Centerpiece (x = 1.2, y = 4.6, z = 4.75)
    #    Switches from "HOME 12 - GUEST 12" (S01-S06) to flashing "BABY BALLER!" (S07-S12) on the exact audio beat!
    jumbo_root = bpy.data.objects.new("JumbotronRoot", None)
    bpy.context.scene.collection.objects.link(jumbo_root)
    jumbo_root.location = (1.20, 4.75, 4.65)
    add_cyl("JumboCableL", (-1.45, 0.0, 1.45), 0.04, 2.20, m_steel, parent=jumbo_root)
    add_cyl("JumboCableR", ( 1.45, 0.0, 1.45), 0.04, 2.20, m_steel, parent=jumbo_root)
    add_box("JumboHousing", (0.0, 0.05, 0.0), (3.85, 0.28, 1.65), m_screen_dark, parent=jumbo_root)
    add_box("JumboGoldTop", (0.0, -0.08, 0.85), (3.92, 0.12, 0.08), m_gold, parent=jumbo_root)
    add_box("JumboGoldBot", (0.0, -0.08, -0.85), (3.92, 0.12, 0.08), m_gold, parent=jumbo_root)

    score_png = render_sign_png(
        "jumbo_scoreboard.png",
        [("TIGERS   12  :  12   RIVALS", 74), ("1-ON-1  SHOWDOWN", 86)],
        bg=(14, 20, 34),
        border=(248, 198, 46),
        colors=[(110, 235, 255), (255, 224, 88)],
        size=(1024, 440),
    )
    jumbo_normal = add_sign_panel("JumboNormalScreen", (0.0, -0.10, 0.0), 3.62, 1.44, score_png, parent=jumbo_root, emit=0.85)

    baby_png = render_sign_png(
        "jumbo_baby_baller.png",
        [("BABY BALLER!", 142), ("MOMMY'S LITTLE CHAMP", 68)],
        bg=(225, 24, 118),
        border=(255, 236, 72),
        colors=[(255, 248, 110), (255, 255, 255)],
        size=(1024, 440),
    )
    jumbo_baby = add_sign_panel("JumboBabyScreen", (0.0, -0.11, 0.0), 3.62, 1.44, baby_png, parent=jumbo_root, emit=1.15)

    # 5. Scorer's Table & PA Microphone Stand on Court Sideline (x = 4.55, y = 2.65)
    add_box("ScorerTableTop", (4.55, 2.65, 0.86), (1.85, 0.72, 0.08), m_gold)
    add_box("ScorerTableFront", (4.55, 2.31, 0.43), (1.80, 0.06, 0.84), m_desk)
    sb_mini_png = render_sign_png("scorer_desk_sign.png", [("SCOREKEEPER", 118)], bg=(18, 42, 108), border=(255, 212, 48), colors=[(255, 240, 120)], size=(512, 256))
    add_sign_panel("ScorerDeskSign", (4.55, 2.26, 0.44), 1.45, 0.56, sb_mini_png, emit=0.45)
    # PA Mic on stand on scorer's table
    add_cyl("PAMicBase", (4.10, 2.50, 0.91), 0.10, 0.03, m_steel)
    add_cyl("PAMicStem", (4.10, 2.50, 1.12), 0.018, 0.42, m_steel)
    add_sphere("PAMicHead", (4.10, 2.48, 1.34), 0.048, m_screen_dark)

    # 6. Tiered Wooden Gymnasium Bleachers (y = 3.65..5.65, x = -2.2..2.8)
    for ti in range(4):
        bz = 0.24 + ti * 0.44
        by = 3.85 + ti * 0.52
        add_box(f"BleacherBench_{ti}", (0.20, by, bz), (5.20, 0.46, 0.08), m_wood)
        add_box(f"BleacherRiser_{ti}", (0.20, by + 0.18, bz - 0.22), (5.20, 0.06, 0.44), m_steel)

    # 7. School Jock (#23 Varsity Jersey) & Bleacher Crowd (5 students + laugh VFX bubbles!)
    jock, _ = build_npc_character("SchoolJock", (-1.55, 0.45, 0.0), -0.45, (0.12, 0.28, 0.72), (0.95, 0.95, 0.98), (0.88, 0.68, 0.22), hat_rgb=None, shades=False, jersey_num="23")

    crowd_specs = [
        ("BleacherFan1", (-1.25, 4.35, 0.68), 0.08, (0.92, 0.18, 0.26), (0.14, 0.18, 0.28), (0.12, 0.08, 0.05), (0.14, 0.34, 0.75), True,  "HA HA!"),
        ("BleacherFan2", (-0.30, 4.35, 0.68), 0.02, (0.16, 0.66, 0.38), (0.18, 0.20, 0.26), (0.88, 0.72, 0.24), None,               False, "LOL!!"),
        ("BleacherFan3", ( 0.65, 4.35, 0.68), -0.04,(0.96, 0.64, 0.12), (0.12, 0.14, 0.20), (0.06, 0.06, 0.08), (0.92, 0.18, 0.26), True,  "BABY!!"),
        ("BleacherFan4", (-0.78, 4.87, 1.12), 0.05, (0.58, 0.22, 0.86), (0.16, 0.18, 0.26), (0.22, 0.12, 0.06), None,               False, "NO WAY!"),
        ("BleacherFan5", ( 0.22, 4.87, 1.12), -0.05,(0.14, 0.58, 0.88), (0.18, 0.22, 0.32), (0.92, 0.38, 0.16), (0.96, 0.76, 0.14), True,  "HAHAHA!"),
    ]
    crowd = []
    laugh_bubbles = []
    for ci, (cname, cloc, crot, sh_c, pa_c, ha_c, hat_c, shd, ltxt) in enumerate(crowd_specs):
        fan, bub = build_npc_character(cname, cloc, crot, sh_c, pa_c, ha_c, hat_rgb=hat_c, shades=shd, laugh_txt=ltxt, seated=True)
        crowd.append(fan)
        laugh_bubbles.append(bub)
        # M5 & M1: Bleacher crowd bounces laughing across the 18.56-20.50s beat (20-frame jump loop)
        base_l = tuple(fan.location)
        key_pose_loc_rot(fan, 1, loc=base_l, interp="CONSTANT")
        f_s = sec(18.56) + ci * 2
        f_e = sec(20.60)
        f = f_s
        while f < f_e:
            key_pose_loc_rot(fan, f, loc=base_l, interp="BEZIER")
            if f + 6 <= f_e:
                key_pose_loc_rot(fan, f + 6, loc=(base_l[0], base_l[1], base_l[2] + 0.16), interp="BEZIER")
            if f + 12 <= f_e:
                key_pose_loc_rot(fan, f + 12, loc=base_l, interp="BEZIER")
            f += 20
        key_pose_loc_rot(fan, f_e, loc=base_l, interp="CONSTANT")

    # 8. Framed Gymnasium EXIT Double Doors on Right Wall (x = 9.20, y = -0.30)
    add_box("GymExitFrameL", (9.20, -1.30, 1.45), (0.20, 0.16, 2.90), m_steel)
    add_box("GymExitFrameR", (9.20,  0.70, 1.45), (0.20, 0.16, 2.90), m_steel)
    add_box("GymExitHeader", (9.20, -0.30, 2.90), (0.20, 2.18, 0.18), m_steel)
    add_box("GymExitGlow",   (9.28, -0.30, 1.42), (0.04, 1.86, 2.78), m_exterior_day)
    door_l = bpy.data.objects.new("GymExitDoorL", None)
    bpy.context.scene.collection.objects.link(door_l)
    door_l.location = (9.16, -1.21, 0.0)
    add_box("GymDoorPanelL", (0.0, 0.44, 1.40), (0.06, 0.86, 2.72), m_brick, parent=door_l)
    add_box("GymDoorBarL", (-0.04, 0.44, 1.12), (0.04, 0.72, 0.06), m_gold, parent=door_l)

    door_r = bpy.data.objects.new("GymExitDoorR", None)
    bpy.context.scene.collection.objects.link(door_r)
    door_r.location = (9.16, 0.61, 0.0)
    add_box("GymDoorPanelR", (0.0, -0.44, 1.40), (0.06, 0.86, 2.72), m_brick, parent=door_r)
    add_box("GymDoorBarR", (-0.04, -0.44, 1.12), (0.04, 0.72, 0.06), m_gold, parent=door_r)

    exit_png = render_sign_png("gym_exit_sign.png", [("EXIT", 195)], bg=(16, 138, 46), border=(245, 250, 245), colors=[(255, 255, 255)], size=(512, 256))
    add_sign_panel("GymExitSign", (9.06, -0.30, 3.22), 0.96, 0.44, exit_png, rot=(0, 0, -math.pi / 2), backing_mat=m_steel, emit=0.75)

    return {
        "jock": jock,
        "jumbo_normal": jumbo_normal,
        "jumbo_baby": jumbo_baby,
        "door_l": door_l,
        "door_r": door_r,
        "crowd": crowd,
        "laugh_bubbles": laugh_bubbles,
    }


def build_props_and_fx(hero, brother, gf):
    m_bball_or = make_mat("BasketballOrange", (0.92, 0.34, 0.06), rough=0.38)
    m_bball_ln = make_mat("BasketballSeam", (0.05, 0.05, 0.06), rough=0.45)
    m_mic_body = make_mat("HandheldMicBody", (0.12, 0.14, 0.18), rough=0.25, metallic=0.70)
    m_mic_head = make_mat("HandheldMicHead", (0.78, 0.80, 0.85), rough=0.22, metallic=0.88)
    m_ring_gold = make_mat("PASoundRingGold", (1.0, 0.80, 0.12), rough=0.15, emit=2.6)
    m_ring_red = make_mat("PASoundRingRed", (1.0, 0.18, 0.26), rough=0.15, emit=2.6)

    # Giant Juice Box materials (bright yellow/orange carton + red & white striped bendy straw!)
    m_juice_yel = make_mat("JuiceBoxYellow", (1.0, 0.78, 0.12), rough=0.30)
    m_juice_or = make_mat("JuiceBoxOrange", (0.98, 0.42, 0.08), rough=0.30)
    m_juice_wh = make_mat("JuiceBoxWhite", (0.98, 0.98, 0.99), rough=0.32)
    m_straw_red = make_mat("JuiceStrawRed", (0.94, 0.10, 0.16), rough=0.24)

    # Pink Bib materials (soft pastel pink rounded bib + white neck strap + yellow baby star)
    m_bib_pink = make_mat("BabyBibPink", (1.0, 0.34, 0.68), rough=0.42)
    m_bib_trim = make_mat("BabyBibTrim", (0.99, 0.98, 0.99), rough=0.40)
    m_bib_star = make_mat("BabyBibStar", (1.0, 0.86, 0.18), rough=0.20, emit=0.30)
    m_sweat = make_mat("HeroSweatBlue", (0.16, 0.72, 1.0), rough=0.08, emit=0.60)

    # 1. BASKETBALL — ONE instance only! Parented to Hero's right hand (S01-S04), then arcs into hoop (S05)!
    basketball = bpy.data.objects.new("BasketballRoot", None)
    bpy.context.scene.collection.objects.link(basketball)
    basketball.parent = hero.hand_sockets["r_arm"]
    basketball.location = (0.04, -0.06, 0.02)
    add_sphere("BBallSphere", (0, 0, 0), 0.145, m_bball_or, parent=basketball)
    add_torus("BBallSeam1", (0, 0, 0), 0.145, 0.006, m_bball_ln, rot=(0, 0, 0), parent=basketball)
    add_torus("BBallSeam2", (0, 0, 0), 0.145, 0.006, m_bball_ln, rot=(math.pi / 2, 0, 0), parent=basketball)

    # 2. HANDHELD PA MICROPHONE — ONE instance in Brother's right hand (S02-S06)
    pa_mic = bpy.data.objects.new("HandheldPAMicRoot", None)
    bpy.context.scene.collection.objects.link(pa_mic)
    pa_mic.parent = brother.hand_sockets["r_arm"]
    pa_mic.location = (0.0, -0.04, 0.05)
    add_cyl("MicHandle", (0, 0, 0.04), 0.028, 0.22, m_mic_body, parent=pa_mic)
    add_sphere("MicGrille", (0, 0, 0.18), 0.058, m_mic_head, parent=pa_mic)

    # 3. MAX 3 PA SOUND RINGS (M5: visible across 9.5s..12.2s megaphone yell beat, then fade!)
    sound_rings = []
    for ri in range(3):
        rmat = m_ring_gold if (ri % 2 == 0) else m_ring_red
        sr = add_torus(f"PASoundRing_{ri}", (4.35, 2.20, 1.55), 0.24, 0.026, rmat, rot=(math.pi / 2, 0, 0))
        sound_rings.append(sr)

    # 4. GIANT JUICE BOX — Parented to Brother's LEFT hand socket (S08: "giant juice box and a pink bib!")
    #    rotation_euler=(1.38, 0, 0) cancels arm's -1.38 pitch so carton faces camera upright!
    juice_box = bpy.data.objects.new("GiantJuiceBoxRoot", None)
    bpy.context.scene.collection.objects.link(juice_box)
    juice_box.parent = brother.hand_sockets["l_arm"]
    juice_box.location = (0.04, 0.02, -0.06)
    juice_box.rotation_euler = (1.38, 0.0, -0.12)
    add_box("JuiceCarton", (0, 0, 0.0), (0.30, 0.18, 0.44), m_juice_yel, parent=juice_box)
    add_box("JuiceStripe", (0, -0.092, -0.04), (0.305, 0.015, 0.14), m_juice_or, parent=juice_box)
    j_png = render_sign_png("juice_label.png", [("JUICE", 155), ("100% BABY", 88)], bg=(255, 204, 28), border=(238, 86, 18), colors=[(212, 24, 34), (255, 255, 255)], size=(512, 512))
    add_sign_panel("JuiceFrontLabel", (0, -0.094, 0.02), 0.26, 0.36, j_png, parent=juice_box, emit=0.35)
    # White & red bendy straw popping out the top!
    add_cyl("JuiceStrawVert", (0.06, 0.0, 0.30), 0.018, 0.18, m_juice_wh, parent=juice_box)
    add_cyl("JuiceStrawTip", (0.11, -0.03, 0.39), 0.018, 0.12, m_straw_red, rot=(0.45, 0.65, 0), parent=juice_box)

    # 5. PINK BABY BIB — Parented to Brother's RIGHT hand socket (S08: "pink bib!")
    #    rotation_euler=(1.38, 0, 0) keeps the flat pink bib facing straight toward camera!
    pink_bib = bpy.data.objects.new("PinkBabyBibRoot", None)
    bpy.context.scene.collection.objects.link(pink_bib)
    pink_bib.parent = brother.hand_sockets["r_arm"]
    pink_bib.location = (-0.04, 0.02, -0.06)
    pink_bib.rotation_euler = (1.38, 0.0, 0.12)
    # Rounded pink bib apron + white ruffled trim + neck loop + yellow star
    add_sphere("BibApronMain", (0, 0, -0.02), 0.21, m_bib_pink, scale=(1.15, 0.16, 1.25), parent=pink_bib)
    add_sphere("BibApronTrim", (0, 0.008, -0.02), 0.225, m_bib_trim, scale=(1.15, 0.12, 1.25), parent=pink_bib)
    add_torus("BibNeckLoop", (0, -0.01, 0.20), 0.11, 0.024, m_bib_pink, rot=(math.pi / 2, 0, 0), parent=pink_bib)
    add_sphere("BibCenterStar", (0, -0.035, -0.04), 0.065, m_bib_star, scale=(1.0, 0.35, 1.0), parent=pink_bib)

    # 6. Rule 8: Blue Sweat Drop parented directly to Hero's HEAD PIVOT at temple level (+0.02 forward)
    bpy.context.view_layer.update()
    hp = hero.pivots.get("head") or hero.root
    h_mn, h_mx = world_bbox(hp)
    tz = (h_mn.z + h_mx.z) * 0.55 if h_mn.x < 1e8 else 1.48
    ty = h_mn.y - 0.02 if h_mn.x < 1e8 else -0.20
    tx = h_mx.x + 0.02 if h_mn.x < 1e8 else 0.20
    sweat_drop = bpy.data.objects.new("HeroSweatDrop", None)
    bpy.context.scene.collection.objects.link(sweat_drop)
    sweat_drop.parent = hp
    sweat_drop.location = hp.matrix_world.inverted() @ Vector((tx, ty, tz))
    add_sphere("SweatDropMesh", (0, 0, 0), 0.042, m_sweat, scale=(0.75, 0.75, 1.45), parent=sweat_drop)

    return {
        "basketball": basketball,
        "pa_mic": pa_mic,
        "sound_rings": sound_rings,
        "juice_box": juice_box,
        "pink_bib": pink_bib,
        "sweat_drop": sweat_drop,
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
    if hasattr(sc.eevee, "use_gtao"):
        sc.eevee.use_gtao = True
        sc.eevee.gtao_distance = 0.8
        sc.eevee.gtao_factor = 1.15
    if hasattr(sc.eevee, "use_shadows"):
        sc.eevee.use_shadows = True
    if hasattr(sc.eevee, "use_soft_shadows"):
        sc.eevee.use_soft_shadows = True
    if hasattr(sc.eevee, "use_raytracing"):
        sc.eevee.use_raytracing = False
    if hasattr(sc.eevee, "use_volumetric_shadows"):
        sc.eevee.use_volumetric_shadows = False
    if hasattr(sc.eevee, "shadow_resolution_scale"):
        sc.eevee.shadow_resolution_scale = 0.75

    world = bpy.data.worlds.new("WarmGymWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (1.0, 0.98, 0.95, 1.0)
        bg.inputs[1].default_value = 0.38

    # Warm overhead court spotlight
    spot_data = bpy.data.lights.new("CourtCenterSpot", type="SPOT")
    spot_data.energy = 660
    spot_data.color = (1.0, 0.92, 0.78)
    spot_data.spot_size = math.radians(56)
    spot_data.spot_blend = 0.45
    spot_data.shadow_soft_size = 0.35
    spot_obj = bpy.data.objects.new("CourtCenterSpot", spot_data)
    sc.collection.objects.link(spot_obj)
    spot_obj.location = (-0.5, 0.0, 6.40)
    spot_obj.rotation_euler = (0.10, 0.0, 0.0)

    for li, lx in enumerate((-2.0, 2.5, 7.5)):
        ldata = bpy.data.lights.new(f"GymBayArea_{li}", type="AREA")
        ldata.energy = 210
        ldata.size = 3.4
        ldata.color = (1.0, 0.96, 0.90)
        lobj = bpy.data.objects.new(f"GymBayArea_{li}", ldata)
        sc.collection.objects.link(lobj)
        lobj.location = (lx, 0.4, 6.55)

    fill_data = bpy.data.lights.new("GymFrontFill", type="AREA")
    fill_data.energy = 58
    fill_data.size = 5.0
    fill_data.color = (1.0, 0.98, 0.95)
    fill_obj = bpy.data.objects.new("GymFrontFill", fill_data)
    sc.collection.objects.link(fill_obj)
    fill_obj.location = (1.5, -4.8, 2.5)
    fill_obj.rotation_euler = (1.05, 0.0, 0.0)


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


def animate_episode(hero, brother, gf, world_objs, props, cam_rig, cam, cdata, tgt):
    # Hide transient props + laugh bubbles + baby jumbotron screen at frame 1
    for obj in [props["pa_mic"], props["juice_box"], props["pink_bib"], props["sweat_drop"], world_objs["jumbo_baby"]] + props["sound_rings"] + world_objs["laugh_bubbles"]:
        set_hierarchy_hidden(obj, 1, True)
        key_pose_loc_rot(obj, 1, scale=(0.001, 0.001, 0.001), interp="CONSTANT")

    # Normal scoreboard & basketball start visible
    set_hierarchy_hidden(world_objs["jumbo_normal"], 1, False)
    key_pose_loc_rot(world_objs["jumbo_normal"], 1, scale=(1, 1, 1), interp="CONSTANT")
    set_hierarchy_hidden(props["basketball"], 1, False)
    key_pose_loc_rot(props["basketball"], 1, scale=(1, 1, 1), interp="CONSTANT")

    # Open gym EXIT doors 90 degrees for GF's exit walk in S11
    key_pose_loc_rot(world_objs["door_l"], 1, rot=(0, 0, -1.35), interp="CONSTANT")
    key_pose_loc_rot(world_objs["door_r"], 1, rot=(0, 0,  1.35), interp="CONSTANT")

    # =========================================================================
    # 12 AUDIO-SYNCED KINETIC SHOTS (ALL MASTER RULES + M1-M9 ENFORCED)
    # =========================================================================

    # S01 (0.00 - 2.65s): "I challenged the school jock to a one-on-one basketball game..."
    # M2 & M7: Hero dribbles/walks onto court facing School Jock (#23) with basketball; M1 sway + blink!
    hero.pose(sec(0.0), "hold_ball", head_yaw=0.0, snap=False)
    hero.walk_cycle(sec(0.0), sec(1.30), (0.65, 0.45, 0.0), (-0.45, 0.45, 0.0), rot_z=1.57, keep_arms=True)
    hero.pose(sec(1.30), "hold_ball", head_yaw=0.0, snap=False)
    hero.add_idle_alive(sec(1.33), sec(2.60), (-0.45, 0.45, 0.0), 1.57, base_yaw=0.0, period=26)

    # S02 (2.65 - 4.35s): "...to impress my girlfriend on the bleachers,"
    # Cut to GF sitting on the front bleacher row smiling & cheering, turning head toward court + M1 sway/blink!
    gf.place(sec(0.0), (0.20, 3.62, 0.24), rot_z=0.10)
    gf.pose(sec(0.0), "idle", head_yaw=0.15, snap=False)
    gf.add_idle_alive(sec(2.65), sec(4.30), (0.20, 3.62, 0.24), 0.10, base_yaw=0.15, period=26)

    # S03 (4.35 - 6.45s): "and my brother offered to run the scoreboard."
    # Cut on "brother" to Brother (Red Hair, Black Hoodie, Sunglasses) standing at the Scorer's Table & PA mic!
    brother.place(sec(0.0), (4.55, 3.25, 0.0), rot_z=0.0)
    brother.pose(sec(0.0), "idle", head_yaw=0.0, snap=False)
    brother.place(sec(4.35), (4.55, 3.20, 0.0), rot_z=0.0)
    brother.pose(sec(4.35), "idle", head_yaw=-0.12)
    brother.add_idle_alive(sec(4.38), sec(6.40), (4.55, 3.20, 0.0), 0.0, base_yaw=-0.12, period=26)

    # S04 (6.45 - 8.10s): "Right as I jumped for a dunk,"
    # M2: Hero leaps high toward the basketball hoop with basketball raised overhead!
    hero.place(sec(6.45), (-0.85, 0.45, 0.0), rot_z=1.57, interp="BEZIER")
    hero.place(sec(7.25), (-1.95, 0.48, 1.32), rot_z=1.57, lean_x=0.18, interp="BEZIER")
    hero.place(sec(7.95), (-2.15, 0.50, 0.25), rot_z=1.57, lean_x=0.05, interp="CONSTANT")
    hero.pose(sec(6.45), "dunk_jump", head_yaw=0.0)

    # S05 (8.10 - 9.75s): "he hit the PA mic and yelled,"
    # Brother grabs handheld PA mic at scorer's table, raises it to mouth, and locks open-mouth YELL ("roar")!
    pop_visible(props["pa_mic"], sec(8.10), frame_off=sec(14.60), target_scale=(1, 1, 1))
    brother.place(sec(8.10), (4.45, 3.15, 0.0), rot_z=0.18)
    brother.pose(sec(8.10), "hold_mic", head_yaw=0.0)
    brother.add_idle_alive(sec(8.15), sec(9.70), (4.45, 3.15, 0.0), 0.18, base_yaw=0.0, period=24)

    # S06 (9.75 - 12.15s): "'Look out, Mommy's little champ needs his nap!'"
    # M4 & M5: Brother keeps open-mouth "roar" yell for the entire beat + 3 PA sound rings span 9.75s..12.10s!
    # Basketball misses rim and bounces away; Hero freezes mid-air/landing in pure shock!
    set_hierarchy_hidden(props["basketball"], sec(9.75) - 1, False)
    set_hierarchy_hidden(props["basketball"], sec(9.75), True)
    hero.place(sec(9.75), (-1.45, 0.45, 0.0), rot_z=0.35)
    hero.pose(sec(9.75), "shock", head_yaw=-0.18)
    hero.add_idle_alive(sec(9.78), sec(12.10), (-1.45, 0.45, 0.0), 0.35, base_yaw=-0.18, period=24)

    for ri, sr in enumerate(props["sound_rings"]):
        f_on = sec(9.75) + ri * 7
        f_peak = sec(11.35) + ri * 4
        f_off = sec(12.15)
        set_hierarchy_hidden(sr, 1, True)
        set_hierarchy_hidden(sr, f_on - 1, True)
        set_hierarchy_hidden(sr, f_on, False)
        set_hierarchy_hidden(sr, f_off, True)
        key_pose_loc_rot(sr, max(1, f_on - 1), loc=(4.25, 2.85, 1.58), scale=(0.001, 0.001, 0.001), interp="CONSTANT")
        key_pose_loc_rot(sr, f_on, loc=(4.15, 2.75, 1.58), scale=(0.85 + ri * 0.25, 0.85 + ri * 0.25, 0.85), interp="BEZIER")
        key_pose_loc_rot(sr, f_peak, loc=(3.75, 2.40, 1.58), scale=(1.90 + ri * 0.35, 1.90 + ri * 0.35, 1.0), interp="BEZIER")
        key_pose_loc_rot(sr, f_off - 4, loc=(3.55, 2.20, 1.58), scale=(0.20, 0.20, 0.20), interp="BEZIER")
        key_pose_loc_rot(sr, f_off, loc=(3.50, 2.15, 1.58), scale=(0.001, 0.001, 0.001), interp="CONSTANT")

    # S07 (12.15 - 14.70s): "Then the jumbotron flashed 'BABY BALLER,'"
    # M2 & M9: Overhead Jumbotron switches on exact word "BABY BALLER" (~13.25s) while Hero stares up in horror + sweat drop!
    set_hierarchy_hidden(world_objs["jumbo_normal"], sec(13.20) - 1, False)
    set_hierarchy_hidden(world_objs["jumbo_normal"], sec(13.20), True)
    pop_visible(world_objs["jumbo_baby"], sec(13.20), target_scale=(1, 1, 1))
    hero.place(sec(12.15), (-0.85, 0.35, 0.0), rot_z=0.15)
    hero.pose(sec(12.15), "shock", head_yaw=-0.10)
    hero.add_idle_alive(sec(12.18), sec(14.65), (-0.85, 0.35, 0.0), 0.15, base_yaw=-0.10, period=24)
    pop_visible(props["sweat_drop"], sec(13.20), target_scale=(1, 1, 1))

    # S08 (14.70 - 18.30s): "...and he sprinted onto the court with a giant juice box and a pink bib!"
    # M2 & M7: Brother sprints onto center court (14.70-15.65s) holding Giant Juice Box (left) & Pink Bib (right),
    # then lifts Juice Box on "JUICE BOX" (~16.3s) and Pink Bib on "PINK BIB" (~17.4s)!
    pop_visible(props["juice_box"], sec(14.70), target_scale=(1, 1, 1))
    pop_visible(props["pink_bib"], sec(14.70), target_scale=(1, 1, 1))
    brother.pose(sec(14.70), "show_baby", head_yaw=0.0)
    brother.sprint(sec(14.70), sec(15.65), (3.45, 0.45, 0.0), (0.35, 0.45, 0.0), rot_z=0.12, keep_arms=True)
    brother.pose(sec(15.65), "show_baby", head_yaw=0.0, snap=False)
    pv_bl = brother.pivots.get("l_arm")
    pv_br = brother.pivots.get("r_arm")
    if pv_bl:
        key_pose_loc_rot(pv_bl, sec(16.20), rot=(-1.38, -0.26, 0.0), interp="BEZIER")
        key_pose_loc_rot(pv_bl, sec(16.45), rot=(-1.64, -0.22, 0.0), interp="BEZIER")
        key_pose_loc_rot(pv_bl, sec(17.05), rot=(-1.42, -0.26, 0.0), interp="BEZIER")
    if pv_br:
        key_pose_loc_rot(pv_br, sec(17.25), rot=(-1.38, 0.26, 0.0), interp="BEZIER")
        key_pose_loc_rot(pv_br, sec(17.50), rot=(-1.64, 0.22, 0.0), interp="BEZIER")
        key_pose_loc_rot(pv_br, sec(18.10), rot=(-1.42, 0.26, 0.0), interp="BEZIER")
    brother.add_idle_alive(sec(15.68), sec(18.25), (0.35, 0.45, 0.0), 0.12, base_yaw=0.0, period=24)

    # S09 (18.30 - 20.65s): "The entire bleachers burst out laughing!"
    # M5: Bleacher crowd bounces laughing (20-frame jump loop) + Laugh VFX bubbles span entire 20+ frame beat!
    for bi, lb in enumerate(world_objs["laugh_bubbles"]):
        pop_visible(lb, sec(18.45) + bi * 2, frame_off=sec(20.65), target_scale=(1, 1, 1))

    # S10 (20.65 - 22.10s): "My girlfriend covered her face..."
    # M2 & M9: GF stands up from bleachers and puts BOTH HANDS OVER HER FACE in mortified shock!
    gf.place(sec(20.65), (0.20, 3.05, 0.0), rot_z=0.12)
    gf.pose(sec(20.65), "hands_face", head_yaw=-0.10)
    gf.add_idle_alive(sec(20.68), sec(22.05), (0.20, 3.05, 0.0), 0.12, base_yaw=-0.10, period=24)

    # S11 (22.10 - 23.45s): "...and walked out of the gym."
    # M7: GF walks with hands covering face / brisk walk cycle right out the open Gym EXIT doors!
    gf.walk_cycle(sec(22.10), sec(23.40), (6.40, -0.30, 0.0), (9.45, -0.30, 0.0), rot_z=1.57, keep_arms=False)

    # S12 (23.45 - 25.03s): "Comment what you'd do!"
    # M8: Cut BACK to Hero alone on the basketball court, sad face, shrug + M1 sway/blink (never end on empty wall!)
    brother.place(sec(23.45), (16.0, 4.0, 0.0), rot_z=0.0)
    hero.place(sec(23.45), (-0.85, 0.35, 0.0), rot_z=0.0)
    hero.pose(sec(23.45), "shrug", head_yaw=0.0)
    hero.add_idle_alive(sec(23.48), sec(25.03), (-0.85, 0.35, 0.0), 0.0, base_yaw=0.0, period=26)

    # =========================================================================
    # M4: FACE LOCK (Yelling Brother locks open-mouth "roar" 8.10 -> 12.15s!)
    # =========================================================================
    hero.set_faces([
        (sec(0.0),   "smug"),
        (sec(6.45),  "smile"),
        (sec(9.75),  "shocked"),
        (sec(13.20), "horror"),
        (sec(23.45), "sad"),
    ])
    brother.set_faces([
        (sec(0.0),   "smug"),
        (sec(4.35),  "smile"),
        (sec(8.10),  "roar"),
        (sec(14.70), "smile"),
    ])
    gf.set_faces([
        (sec(0.0),   "smile"),
        (sec(9.75),  "shocked"),
        (sec(20.65), "shocked"),
    ])

    # =========================================================================
    # M3 & M8: 12 CAMERA SHOTS (<=2.5s cuts, single move per shot, ends on Hero!)
    # =========================================================================
    shots = [
        # S01 (0.00-2.65s): Court 1-on-1 — Hero dribbles in facing School Jock (#23) by hoop (5% push-in)
        (0.00,  2.65,  (-0.95, -4.15, 1.32), (-0.95, -3.88, 1.32), (-0.95, 0.45, 1.12), (-0.95, 0.45, 1.12), 32, 34,  0.0, None, 0.0),
        # S02 (2.65-4.35s): Cut to GF cheering on front bleacher row (+5.5 deg tilt, 6% push-in)
        (2.65,  4.35,  (0.20, 0.15, 1.48),   (0.20, 0.38, 1.48),   (0.20, 3.62, 1.28),  (0.20, 3.62, 1.28),  36, 38,  5.5, None, 0.0),
        # S03 (4.35-6.45s): Cut on "brother" to Brother at Scorer's Table & PA mic (-5.5 deg tilt, 6% push-in)
        (4.35,  6.45,  (4.55, -0.55, 1.32),  (4.55, -0.28, 1.32),  (4.55, 3.10, 1.12),  (4.55, 3.10, 1.12),  34, 36, -5.5, None, 0.0),
        # S04 (6.45-8.10s): Low-angle upward tilt tracking Hero leaping high toward hoop for dunk!
        (6.45,  8.10,  (-1.35, -3.95, 1.10), (-1.35, -3.95, 1.10), (-1.35, 0.48, 1.45), (-1.95, 0.48, 2.35), 31, 31,  0.0, None, 0.0),
        # S05 (8.10-9.75s): Tight low-angle on Brother grabbing PA mic & open-mouth yelling (-7 deg tilt, 7% push-in)
        (8.10,  9.75,  (4.45, 0.15, 1.24),   (4.45, 0.38, 1.24),   (4.45, 3.10, 1.22),  (4.45, 3.10, 1.24),  37, 40, -7.0, None, 0.0),
        # S06 (9.75-12.15s): Wide court/scoreboard shot — PA sound rings blasting + Hero stunned on court (+6 deg tilt)
        (9.75,  12.15, (1.45, -5.25, 1.35),  (1.45, -4.92, 1.35),  (1.45, 1.45, 1.48),  (1.45, 1.45, 1.48),  25, 27,  6.0, 9.80, 0.10),
        # S07 (12.15-14.70s): Low-angle framing Hero + flashing "BABY BALLER!" Jumbotron overhead (-6 deg tilt, 6% push-in)
        (12.15, 14.70, (0.15, -4.75, 1.18),  (0.15, -4.42, 1.18),  (0.15, 2.25, 2.45),  (0.15, 2.25, 2.48),  26, 28, -6.0, None, 0.0),
        # S08 (14.70-18.30s): Brother on center court holding Giant Juice Box & Pink Bib, lifting each on its word (7% push-in)
        (14.70, 18.30, (0.35, -3.35, 1.28),  (0.35, -2.92, 1.28),  (0.35, 0.45, 1.12),  (0.35, 0.45, 1.14),  33, 37,  5.0, None, 0.0),
        # S09 (18.30-20.65s): Full bleachers bursting out laughing (20-frame jump bounce + laugh VFX bubbles, -5 deg tilt)
        (18.30, 20.65, (-0.30, -1.65, 1.35), (-0.30, -1.35, 1.35), (-0.30, 4.45, 1.48), (-0.30, 4.45, 1.48), 29, 31, -5.0, None, 0.0),
        # S10 (20.65-22.10s): Close-up on GF covering her face with both hands in shock (+7.5 deg tilt, 6% push-in)
        (20.65, 22.10, (0.20, -0.35, 1.26),  (0.20, -0.12, 1.26),  (0.20, 3.05, 1.18),  (0.20, 3.05, 1.20),  37, 40,  7.5, None, 0.0),
        # S11 (22.10-23.45s): GF walking briskly out through the framed Gym EXIT doors (pan right following walk!)
        (22.10, 23.45, (6.20, -4.15, 1.26),  (6.65, -4.15, 1.26),  (7.85, -0.30, 1.26), (8.35, -0.30, 1.26), 31, 31,  0.0, None, 0.0),
        # S12 (23.45-25.03s): Cut BACK to Hero alone on court, sad face, shrug + M1 sway/blink (8% push-in, never empty wall!)
        (23.45, 25.03, (-0.85, -2.75, 1.24), (-0.85, -2.35, 1.24), (-0.85, 0.35, 1.14), (-0.85, 0.35, 1.16), 37, 42,  0.0, None, 0.0),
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

    # Main Hero = Brown Spiky Hair + Black Hoodie + High-Detail Faces
    hero = ActorRig("Hero", build_hero_brother(location=(0, 0, 0), rot_z=0.0, default_face="smile", name="HeroMain"), target_height=1.86)
    style_hero_main_character(hero)

    # Brother = Red Hair + Black Hoodie + Sunglasses
    brother = ActorRig("Brother", build_hero_red(), target_height=1.88)
    attach_sunglasses_to_actor(brother)

    # Girlfriend = White Hair + Pink Top (default purse/book hidden so hands are clean!)
    gf = ActorRig("GF", build_hero_gf(location=(0, 0, 0), rot_z=0.0, default_face="smile", name="HeroGF"), target_height=1.78)
    for obj in walk_descendants(gf.root):
        if obj.type == "MESH" and any(k in obj.name.lower() for k in ("bag", "purse", "book", "phone", "clutch", "box", "prop")):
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
