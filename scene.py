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
TEX_DIR = "/tmp/ep6_tex"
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


def make_marble_floor_mat(name="MallMarbleFloor"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    chk = nt.nodes.new("ShaderNodeTexChecker")
    chk.inputs["Color1"].default_value = (0.95, 0.92, 0.86, 1.0)
    chk.inputs["Color2"].default_value = (0.83, 0.78, 0.71, 1.0)
    chk.inputs["Scale"].default_value = 18.0

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.8
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.48

    bsdf.inputs["Roughness"].default_value = 0.15
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.65

    nt.links.new(tc.outputs["Object"], chk.inputs["Vector"])
    nt.links.new(chk.outputs["Color"], mix.inputs["A"])
    nt.links.new(ao.outputs["AO"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_image_mat(name, img_path, emit=0.35, rough=0.32, metallic=0.0):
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


def render_sign_png(filename, lines, bg=(255, 252, 235), border=(30, 30, 35), colors=None, size=(1024, 512), glossy_grad=False):
    path = os.path.join(TEX_DIR, filename)
    img = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(img)
    W, H = size
    if glossy_grad:
        for y in range(H):
            t = y / max(1, H - 1)
            boost = int(34 * math.sin(t * math.pi))
            col_row = tuple(min(255, c + boost) for c in bg)
            d.line([(0, y), (W, y)], fill=col_row)
    d.rectangle([10, 10, W - 10, H - 10], outline=border, width=24)
    d.rectangle([38, 38, W - 38, H - 38], outline=border, width=6)
    n = len(lines)
    y_step = (H - 96) // max(1, n)
    for i, (txt, fsize) in enumerate(lines):
        font = load_font(fsize)
        col = colors[i] if (colors and i < len(colors)) else (20, 20, 25)
        bbox = d.textbbox((0, 0), txt, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x = (W - tw) // 2
        y = 48 + i * y_step + max(0, (y_step - th) // 2)
        d.text((x + 5, y + 5), txt, font=font, fill=(14, 16, 22))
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


def add_sign_panel(name, loc, width, height, img_path, rot=(0, 0, 0), parent=None, backing_mat=None, glossy=False):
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
    if glossy:
        pl.data.materials.append(make_image_mat(name + "_Mat", img_path, emit=0.45, rough=0.14, metallic=0.68))
    else:
        pl.data.materials.append(make_image_mat(name + "_Mat", img_path))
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
    """Rule 10: Guarantee every hand/arm mesh is 100% closed (no open tubes or holes inside wrists/hands!)."""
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
    """Fix 1: Attach sleek dark sunglasses onto the Red-Haired Brother's face so he looks unmistakably iconic on the table!"""
    bpy.context.view_layer.update()
    hp = actor.pivots.get("head") or actor.root
    m_frame = make_mat("BrotherShadeFrame", (0.03, 0.03, 0.04), rough=0.14, metallic=0.45)
    m_lens = make_mat("BrotherShadeLens", (0.04, 0.06, 0.12), rough=0.04, metallic=0.90)

    # Visually verified eye height for hero_red (height=1.85): eyes at z=1.36, face front at y=-0.18
    shades_root = bpy.data.objects.new(f"{actor.name}_Sunglasses", None)
    bpy.context.scene.collection.objects.link(shades_root)
    shades_root.parent = hp
    shades_root.location = hp.matrix_world.inverted() @ Vector((0.0, -0.20, 1.36))

    add_box("ShadeBridge", (0.0, 0.0, 0.015), (0.36, 0.03, 0.032), m_frame, parent=shades_root)
    add_box("ShadeLensL", (-0.095, -0.008, 0.0), (0.14, 0.035, 0.088), m_lens, parent=shades_root)
    add_box("ShadeLensR", (0.095, -0.008, 0.0), (0.14, 0.035, 0.088), m_lens, parent=shades_root)
    add_box("ShadeArmL", (-0.18, 0.12, 0.01), (0.025, 0.24, 0.028), m_frame, parent=shades_root)
    add_box("ShadeArmR", (0.18, 0.12, 0.01), (0.025, 0.24, 0.028), m_frame, parent=shades_root)


def style_narrator_main_hero(narrator):
    """Fix 3: Upgrade Narrator from grey dummy to Main Hero — warm skin, sculpted spiky dark-brown hair, and bold detailed faces!"""
    bpy.context.view_layer.update()
    face_objs = set()
    for fv in narrator.face_map.values():
        if isinstance(fv, (list, tuple)):
            face_objs.update(fv)
        elif fv is not None:
            face_objs.add(fv)

    # 1. Remove Donkey Cap & hide faint default dummy face decals (we replace with crisp custom Hero faces!)
    cap_keywords = ("cap", "hat", "brim", "visor", "donkey", "bill", "badge", "logo")
    for obj in walk_descendants(narrator.root):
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

    # 2. Give Narrator's head & hands warm natural skin tone (NO grey dummy skin!)
    m_skin = make_mat("NarratorWarmSkin", (0.94, 0.72, 0.54), rough=0.42)
    hp = narrator.pivots.get("head")
    if hp is not None:
        for obj in walk_descendants(hp):
            if obj.type == "MESH" and not obj.hide_render:
                obj.data.materials.clear()
                obj.data.materials.append(m_skin)

        # Measure actual visible head box (excluding hidden cap!)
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
            h_cx = (mn.x + mx.x) * 0.5
            h_cy = (mn.y + mx.y) * 0.5
            h_cz = (mn.z + mx.z) * 0.5
            h_w = max(0.32, mx.x - mn.x)
            h_d = max(0.32, mx.y - mn.y)
            h_h = max(0.32, mx.z - mn.z)
            front_y = mn.y - 0.008
            top_z = mx.z
        else:
            h_cx, h_cy, h_cz, h_w, h_d, h_h, front_y, top_z = 0.0, 0.0, 1.48, 0.38, 0.36, 0.38, -0.19, 1.67

        # 3. Sculpted Spiky Dark-Brown/Espresso Hair (distinct from Brother's Red Hair, zero flat slab!)
        m_hair = make_mat("NarratorSpikyBrownHair", (0.14, 0.08, 0.05), rough=0.45)
        m_hair_hi = make_mat("NarratorHairHighlight", (0.22, 0.13, 0.08), rough=0.42)

        hair_root = bpy.data.objects.new("NarratorHairRoot", None)
        bpy.context.scene.collection.objects.link(hair_root)
        hair_root.parent = hp
        hair_root.location = hp.matrix_world.inverted() @ Vector((h_cx, h_cy, top_z))

        # Fitted rounded hair dome + back & side hair panels
        add_sphere("HairDome", (0, 0.01, -0.02), h_w * 0.56, m_hair, scale=(1.04, 1.06, 0.52), parent=hair_root)
        add_box("HairBack", (0, h_d * 0.44, -h_h * 0.42), (h_w * 1.04, 0.09, h_h * 0.84), m_hair, parent=hair_root)
        add_box("HairSideL", (-h_w * 0.50, 0.04, -h_h * 0.28), (0.07, h_d * 0.72, h_h * 0.54), m_hair, parent=hair_root)
        add_box("HairSideR", (h_w * 0.50, 0.04, -h_h * 0.28), (0.07, h_d * 0.72, h_h * 0.54), m_hair, parent=hair_root)

        # Layered anime/Roblox spiky hair tufts across top & forehead!
        spikes = [
            (-0.14, -0.15,  0.03, (0.45,  0.35,  0.20), 0.075, 0.22, m_hair_hi),
            (-0.04, -0.17,  0.05, (0.52,  0.10,  0.05), 0.082, 0.24, m_hair),
            ( 0.07, -0.16,  0.04, (0.48, -0.20, -0.10), 0.078, 0.23, m_hair_hi),
            ( 0.16, -0.13,  0.02, (0.40, -0.45, -0.25), 0.070, 0.20, m_hair),
            (-0.12,  0.00,  0.10, (-0.10,  0.42, 0.0),  0.085, 0.24, m_hair),
            ( 0.00, -0.02,  0.13, ( 0.12,  0.05, 0.0),  0.095, 0.26, m_hair_hi),
            ( 0.12,  0.00,  0.10, (-0.10, -0.42, 0.0),  0.085, 0.24, m_hair),
            (-0.08,  0.12,  0.08, (-0.42,  0.25, 0.0),  0.080, 0.22, m_hair),
            ( 0.08,  0.12,  0.08, (-0.42, -0.25, 0.0),  0.080, 0.22, m_hair_hi),
        ]
        for si, (sx, sy, sz, srot, srad, sdep, smat) in enumerate(spikes):
            add_cone(f"NarratorSpike_{si}", (sx, sy, sz), srad, 0.008, sdep, smat, rot=srot, verts=10, parent=hair_root)

        # 4. Crisp Bold Custom 3D Hero Faces (smile, smug, shocked, horror, sad) mounted right on his face!
        m_eye_w = make_mat("HeroEyeWhite", (0.99, 0.99, 1.0), rough=0.18, emit=0.10)
        m_eye_b = make_mat("HeroEyeBlack", (0.02, 0.02, 0.03), rough=0.15)
        m_brow = make_mat("HeroBrowBrown", (0.12, 0.06, 0.04), rough=0.35)
        m_mouth_dark = make_mat("HeroMouthDark", (0.14, 0.03, 0.05), rough=0.35)
        m_tongue = make_mat("HeroTonguePink", (0.88, 0.26, 0.34), rough=0.35)

        face_anchor = bpy.data.objects.new("NarratorFaceAnchor", None)
        bpy.context.scene.collection.objects.link(face_anchor)
        face_anchor.parent = hp
        face_anchor.location = hp.matrix_world.inverted() @ Vector((h_cx, front_y, h_cz))

        new_face_map = {}

        def make_face_group(fname):
            fg = bpy.data.objects.new(f"NarratorFace_{fname}", None)
            bpy.context.scene.collection.objects.link(fg)
            fg.parent = face_anchor
            fg.location = (0, 0, 0)
            new_face_map[fname] = fg
            return fg

        # SMILE (S01)
        fg = make_face_group("smile")
        for sx in (-0.082, 0.082):
            add_sphere(f"SmEyeW_{sx}", (sx, 0.0, 0.035), 0.042, m_eye_w, scale=(0.95, 0.30, 1.15), parent=fg)
            add_sphere(f"SmPupil_{sx}", (sx, -0.012, 0.035), 0.025, m_eye_b, scale=(0.95, 0.35, 1.15), parent=fg)
            add_box(f"SmBrow_{sx}", (sx, -0.008, 0.095), (0.085, 0.018, 0.022), m_brow, parent=fg)
        add_box("SmMouth", (0, -0.008, -0.068), (0.13, 0.018, 0.048), m_mouth_dark, parent=fg)
        add_box("SmTeeth", (0, -0.014, -0.052), (0.11, 0.012, 0.020), m_eye_w, parent=fg)

        # SMUG (S02)
        fg = make_face_group("smug")
        for sx in (-0.082, 0.082):
            add_sphere(f"SgEyeW_{sx}", (sx, 0.0, 0.032), 0.040, m_eye_w, scale=(1.0, 0.30, 0.90), parent=fg)
            add_sphere(f"SgPupil_{sx}", (sx + 0.008, -0.012, 0.030), 0.024, m_eye_b, scale=(1.0, 0.35, 0.95), parent=fg)
        add_box("SgBrowL", (-0.082, -0.008, 0.098), (0.088, 0.018, 0.022), m_brow, rot=(0, 0.16, 0), parent=fg)
        add_box("SgBrowR", ( 0.082, -0.008, 0.088), (0.088, 0.018, 0.022), m_brow, rot=(0, -0.10, 0), parent=fg)
        add_box("SgMouth", (0.012, -0.008, -0.068), (0.12, 0.018, 0.026), m_eye_b, rot=(0, -0.14, 0), parent=fg)

        # SHOCKED (S03-S06) — Wide white eyes, tiny pupils, raised brows, open O mouth!
        fg = make_face_group("shocked")
        for sx in (-0.085, 0.085):
            add_sphere(f"ShEyeW_{sx}", (sx, 0.0, 0.038), 0.052, m_eye_w, scale=(1.0, 0.32, 1.20), parent=fg)
            add_sphere(f"ShPupil_{sx}", (sx, -0.015, 0.038), 0.018, m_eye_b, scale=(1.0, 0.35, 1.0), parent=fg)
            add_box(f"ShBrow_{sx}", (sx, -0.008, 0.118), (0.090, 0.018, 0.022), m_brow, rot=(0, 0.22 if sx < 0 else -0.22, 0), parent=fg)
        add_sphere("ShMouth", (0, -0.008, -0.072), 0.055, m_mouth_dark, scale=(0.95, 0.35, 1.25), parent=fg)
        add_sphere("ShTongue", (0, -0.014, -0.102), 0.032, m_tongue, scale=(1.0, 0.30, 0.65), parent=fg)

        # HORROR (S07) — Extra-wide panicked eyes, steep worried brows, grimacing wide open mouth!
        fg = make_face_group("horror")
        for sx in (-0.086, 0.086):
            add_sphere(f"HoEyeW_{sx}", (sx, 0.0, 0.038), 0.056, m_eye_w, scale=(1.05, 0.32, 1.25), parent=fg)
            add_sphere(f"HoPupil_{sx}", (sx, -0.016, 0.036), 0.015, m_eye_b, scale=(1.0, 0.35, 1.0), parent=fg)
            add_box(f"HoBrow_{sx}", (sx, -0.008, 0.116), (0.092, 0.018, 0.024), m_brow, rot=(0, 0.32 if sx < 0 else -0.32, 0), parent=fg)
        add_box("HoMouth", (0, -0.008, -0.075), (0.145, 0.020, 0.075), m_mouth_dark, parent=fg)
        add_box("HoTeethTop", (0, -0.015, -0.048), (0.130, 0.012, 0.018), m_eye_w, parent=fg)
        add_box("HoTeethBot", (0, -0.015, -0.100), (0.130, 0.012, 0.018), m_eye_w, parent=fg)

        # SAD / CRINGE (S11) — Furrowed mortified brows + downturned frown
        fg = make_face_group("sad")
        for sx in (-0.084, 0.084):
            add_sphere(f"SdEyeW_{sx}", (sx, 0.0, 0.035), 0.046, m_eye_w, scale=(1.0, 0.30, 1.10), parent=fg)
            add_sphere(f"SdPupil_{sx}", (sx, -0.014, 0.030), 0.024, m_eye_b, scale=(1.0, 0.35, 1.05), parent=fg)
            add_box(f"SdBrow_{sx}", (sx, -0.008, 0.104), (0.092, 0.018, 0.024), m_brow, rot=(0, 0.28 if sx < 0 else -0.28, 0), parent=fg)
        add_box("SdMouth", (0, -0.008, -0.074), (0.115, 0.018, 0.026), m_eye_b, parent=fg)
        add_box("SdMouthL", (-0.062, -0.008, -0.086), (0.032, 0.018, 0.022), m_eye_b, rot=(0, 0.45, 0), parent=fg)
        add_box("SdMouthR", ( 0.062, -0.008, -0.086), (0.032, 0.018, 0.022), m_eye_b, rot=(0, -0.45, 0), parent=fg)

        # Replace narrator.face_map with our custom high-detail Hero face groups!
        narrator.face_map = {k: [v] + walk_descendants(v) for k, v in new_face_map.items()}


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

        # Detect face direction so rot_z=0 ALWAYS faces -Y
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

        # EXACT SHOE GROUNDING: measure actual leg vertices so feet sit dead flat at z = 0.000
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
        """Creates subtle skin-toned eyelid bars on head_Pivot so M1 idle blink runs every 26 frames."""
        if getattr(self, "_lids_ready", False):
            return
        self._lids_ready = True
        hp = self.pivots.get("head")
        if not hp:
            return
        bpy.context.view_layer.update()
        # Measure visible head meshes (excluding hair/cap)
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
        lid_rgba = (0.94, 0.72, 0.54) if self.name == "Narrator" else (0.92, 0.72, 0.56)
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
        """M1: NO STATUES — subtle body sway + head micro-turn + 3-frame blink loop every 24-30 frames."""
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
            # 3-frame natural eye blink every loop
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
        """Rule 1 & 2 / M2 & M6: Clean action poses; idle = arms straight down at 0 deg; no empty flexing."""
        if snap and frame > 1:
            for k in ("l_arm", "r_arm", "l_leg", "r_leg", "head"):
                pv = self.pivots.get(k)
                if pv:
                    set_key(pv, "rotation_euler", frame - 1, interp="CONSTANT")

        presets = {
            "idle":         {"l_arm": (0.0, 0.0, 0.0),      "r_arm": (0.0, 0.0, 0.0),      "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "hold_shake":   {"l_arm": (0.0, 0.0, 0.0),      "r_arm": (-1.22, -0.10, 0.0),  "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            # Fix 8: GF hands go straight up to her face/cheeks in shock after dropping milkshake!
            "hands_face":   {"l_arm": (-2.15, 0.34, 0.0),   "r_arm": (-2.15, -0.34, 0.0),  "l_leg": (0.10, 0, 0), "r_leg": (-0.10, 0, 0)},
            "beg":          {"l_arm": (-1.15, 0.28, 0.0),   "r_arm": (-1.15, -0.28, 0.0),  "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "hold_mega":    {"l_arm": (0.0, 0.0, 0.0),      "r_arm": (-1.22, 0.04, 0.0),   "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "yell_mega":    {"l_arm": (-0.42, -0.25, 0.0),  "r_arm": (-1.62, -0.14, 0.0),  "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "show_baby":    {"l_arm": (-1.38, -0.26, 0.0),  "r_arm": (-1.38, 0.26, 0.0),   "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            "show_baby_hi": {"l_arm": (-1.56, -0.24, 0.0),  "r_arm": (-1.56, 0.24, 0.0),   "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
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

    def walk_in(self, f0, f1, p0, p1, rot_z, keep_r_arm=False):
        """M7: Real walk cycle — legs swing + opposite arms swing, landing cleanly at idle (0 deg) on f1."""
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
                if not keep_r_arm:
                    for k in ("l_arm", "r_arm"):
                        pv = self.pivots.get(k)
                        if pv:
                            key_pose_loc_rot(pv, f, rot=(0.0, 0.0, 0.0), interp="BEZIER")
                else:
                    pv = self.pivots.get("l_arm")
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
                if keep_r_arm:
                    pv = self.pivots.get("l_arm")
                    if pv:
                        key_pose_loc_rot(pv, f, rot=(arm_sw, 0.0, 0.0), interp="LINEAR")
                else:
                    for k, val in (("l_arm", arm_sw), ("r_arm", -arm_sw)):
                        pv = self.pivots.get(k)
                        if pv:
                            key_pose_loc_rot(pv, f, rot=(val, 0.0, 0.0), interp="LINEAR")

    def sprint(self, f0, f1, p0, p1, rot_z):
        """Fix 3: Fast high-speed SPRINT/RUN cycle (wide 1.15 rad leg stride, pumping arms, forward lean) all the way through EXIT!"""
        total = max(1, f1 - f0)
        for f in range(f0, f1 + 1, 2):
            t = (f - f0) / total
            x = p0[0] + (p1[0] - p0[0]) * t
            y = p0[1] + (p1[1] - p0[1]) * t
            # Fast sinusoidal sprint cycle (~3.5 full strides per second -> energetic running stride on EVERY frame!)
            phase = (f - f0) * 0.52
            bob = abs(math.sin(phase)) * 0.11
            leg_sw = math.sin(phase) * 1.15
            arm_sw = -math.sin(phase) * 1.20
            self.place(f, (x, y, bob), rot_z=rot_z, lean_x=0.30, interp="LINEAR")
            for k, val in (("l_leg", leg_sw), ("r_leg", -leg_sw), ("l_arm", arm_sw), ("r_arm", -arm_sw)):
                pv = self.pivots.get(k)
                if pv:
                    key_pose_loc_rot(pv, f, rot=(val, 0.0, 0.0), interp="LINEAR")


def build_stylish_mall_shopper(name, loc, rot_z, shirt_rgb, pants_rgb, hair_rgb, hat_rgb=None, shades=True, laugh_txt="HA HA!", skin_rgb=(0.95, 0.76, 0.58)):
    """Approved stylish mall-goer with colored shirt, sunglasses/hat, glowing smartphone recording, and laugh VFX bubble!"""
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
    m_phone = make_mat(f"{name}_Phone", (0.10, 0.12, 0.16), rough=0.22)
    m_screen = make_mat(f"{name}_Screen", (0.30, 0.88, 1.0), rough=0.08, emit=2.6)
    m_mouth = make_mat(f"{name}_Laugh", (0.98, 0.98, 0.99), rough=0.30)

    add_box(f"{name}_ShoeL", (-0.13, -0.02, 0.06), (0.23, 0.28, 0.12), m_shoe, parent=root)
    add_box(f"{name}_ShoeR", (0.13, -0.02, 0.06), (0.23, 0.28, 0.12), m_shoe, parent=root)
    add_box(f"{name}_LegL", (-0.13, 0, 0.41), (0.22, 0.24, 0.58), m_pants, parent=root)
    add_box(f"{name}_LegR", (0.13, 0, 0.41), (0.22, 0.24, 0.58), m_pants, parent=root)
    add_box(f"{name}_Torso", (0, 0, 0.98), (0.50, 0.28, 0.56), m_shirt, parent=root)
    add_box(f"{name}_ChestStripe", (0, -0.145, 1.04), (0.50, 0.02, 0.09), m_stripe, parent=root)
    add_box(f"{name}_Head", (0, 0, 1.46), (0.38, 0.36, 0.38), m_skin, parent=root)
    add_box(f"{name}_HairTop", (0, 0.02, 1.67), (0.42, 0.40, 0.12), m_hair, parent=root)

    if hat_rgb is not None:
        m_hat = make_mat(f"{name}_Hat", hat_rgb, rough=0.40)
        add_box(f"{name}_HatCrown", (0, 0.0, 1.72), (0.43, 0.42, 0.14), m_hat, parent=root)
        add_box(f"{name}_HatBrim", (0, -0.24, 1.66), (0.40, 0.18, 0.035), m_hat, parent=root)

    if shades:
        add_box(f"{name}_ShadeBridge", (0, -0.19, 1.51), (0.36, 0.03, 0.03), m_black, parent=root)
        add_box(f"{name}_ShadeL", (-0.09, -0.195, 1.49), (0.13, 0.035, 0.08), m_lens, parent=root)
        add_box(f"{name}_ShadeR", (0.09, -0.195, 1.49), (0.13, 0.035, 0.08), m_lens, parent=root)
    else:
        add_box(f"{name}_EyeL", (-0.08, -0.185, 1.50), (0.055, 0.02, 0.045), m_black, parent=root)
        add_box(f"{name}_EyeR", (0.08, -0.185, 1.50), (0.055, 0.02, 0.045), m_black, parent=root)
    add_box(f"{name}_MouthBg", (0, -0.185, 1.38), (0.17, 0.02, 0.08), m_black, parent=root)
    add_box(f"{name}_Teeth", (0, -0.192, 1.40), (0.14, 0.01, 0.03), m_mouth, parent=root)

    add_box(f"{name}_ArmL", (-0.36, 0, 0.98), (0.19, 0.22, 0.54), m_shirt, parent=root)
    add_box(f"{name}_ArmR", (0.36, -0.24, 1.18), (0.19, 0.50, 0.20), m_shirt, rot=(0.28, 0, 0), parent=root)
    add_box(f"{name}_PhoneBody", (0.36, -0.50, 1.28), (0.13, 0.035, 0.22), m_phone, parent=root)
    add_box(f"{name}_PhoneGlow", (0.36, -0.52, 1.28), (0.10, 0.015, 0.18), m_screen, parent=root)
    m_rec = make_mat(f"{name}_RecDot", (1.0, 0.10, 0.12), rough=0.1, emit=3.5)
    add_sphere(f"{name}_Rec", (0.39, -0.53, 1.34), 0.016, m_rec, parent=root)

    b_png = render_sign_png(
        f"laugh_{name}.png",
        [(laugh_txt, 150)],
        bg=(255, 246, 175),
        border=(24, 24, 30),
        colors=[(220, 26, 38)],
        size=(512, 256),
    )
    bubble = add_sign_panel(f"{name}_LaughBubble", (0.0, -0.05, 2.08), 0.62, 0.30, b_png, parent=root, backing_mat=m_stripe)
    return root, bubble


def build_fancy_shopping_mall():
    """Approved Premium Shopping Mall Atrium & Food Court (untouched!)."""
    m_floor = make_marble_floor_mat("MallMarbleFloor")
    m_wall = make_mat("MallCreamWall", (0.95, 0.93, 0.89), rough=0.42, use_ao=True)
    m_column = make_mat("MallPillar", (0.98, 0.97, 0.95), rough=0.30, use_ao=True)
    m_gold = make_mat("MallGoldTrim", (0.98, 0.78, 0.20), rough=0.14, metallic=0.92)
    m_balcony = make_mat("BalconyFascia", (0.16, 0.20, 0.28), rough=0.32, metallic=0.35)
    m_glass = make_mat("MallGlassRail", (0.55, 0.84, 1.0), rough=0.05, metallic=0.15, emit=0.14)
    m_skylight = make_mat("MallSkylight", (0.92, 0.96, 1.0), rough=0.10, emit=2.8)
    m_steel = make_mat("MallSteel", (0.80, 0.82, 0.86), rough=0.18, metallic=0.88)
    m_table_top = make_mat("FoodCourtTop", (0.98, 0.97, 0.95), rough=0.22, use_ao=True)
    m_table_rim = make_mat("FoodCourtRim", (0.88, 0.14, 0.22), rough=0.25)
    m_chair_red = make_mat("FoodChairRed", (0.86, 0.12, 0.20), rough=0.32)
    m_chair_teal = make_mat("FoodChairTeal", (0.10, 0.64, 0.70), rough=0.32)
    m_planter = make_mat("MallPlanter", (0.90, 0.88, 0.84), rough=0.35)
    m_trunk = make_mat("PalmTrunk", (0.44, 0.28, 0.14), rough=0.68)
    m_leaf = make_mat("PalmLeaf", (0.14, 0.60, 0.22), rough=0.52)
    m_shop_blue = make_mat("ShopFrontBlue", (0.12, 0.32, 0.68), rough=0.30, metallic=0.25)
    m_shop_pink = make_mat("ShopFrontPink", (0.86, 0.20, 0.50), rough=0.30, metallic=0.20)
    m_shop_win = make_mat("ShopWindowGlow", (1.0, 0.96, 0.88), rough=0.10, emit=0.60)
    m_exterior_day = make_mat("MallOutsideDay", (0.72, 0.90, 1.0), rough=0.2, emit=1.35)

    add_box("MallFloor", (1.5, 0.5, -0.05), (26.0, 18.0, 0.10), m_floor)
    add_box("MallBackWall", (1.5, 6.05, 3.25), (24.0, 0.28, 6.50), m_wall)
    add_box("MallLeftWall", (-7.65, 0.5, 3.25), (0.28, 18.0, 6.50), m_wall)
    add_box("MallRightWall", (9.35, 0.5, 3.25), (0.28, 18.0, 6.50), m_wall)
    add_box("MallCeiling", (1.5, 0.5, 6.55), (24.0, 18.0, 0.20), m_wall)
    for sx in (-3.6, 1.2, 6.0):
        add_box(f"SkylightFrame_{sx}", (sx, 1.2, 6.42), (3.8, 3.8, 0.08), m_steel)
        add_box(f"SkylightPanel_{sx}", (sx, 1.2, 6.40), (3.5, 3.5, 0.04), m_skylight)

    add_box("BalconySlab", (1.5, 4.95, 3.15), (18.5, 2.1, 0.26), m_balcony)
    add_box("BalconyGoldStrip", (1.5, 3.88, 3.15), (18.5, 0.08, 0.16), m_gold)
    add_box("BalconyGlass", (1.5, 3.95, 3.75), (18.2, 0.05, 0.95), m_glass)
    add_cyl("BalconyTopRail", (1.5, 3.95, 4.24), 0.04, 18.4, m_gold, rot=(0, math.pi / 2, 0))
    for px in (-6.4, -2.6, 2.6, 6.4):
        add_cyl(f"AtriumPillar_{px}", (px, 4.05, 3.20), 0.24, 6.40, m_column)
        add_cyl(f"PillarBase_{px}", (px, 4.05, 0.14), 0.32, 0.28, m_gold)

    mall_png = render_sign_png(
        "mall_grand_banner.png",
        [("GRAND MALL", 122), ("FOOD COURT", 96)],
        bg=(18, 28, 58),
        border=(248, 198, 46),
        colors=[(255, 224, 92), (255, 255, 255)],
        glossy_grad=True,
    )
    add_sign_panel("GrandMallBanner", (0.0, 3.82, 4.55), 3.10, 1.12, mall_png, backing_mat=m_gold, glossy=True)

    add_box("ShopLeftWall", (-4.4, 5.75, 1.55), (3.4, 0.35, 3.10), m_shop_pink)
    add_box("ShopLeftWin", (-4.4, 5.55, 1.25), (2.6, 0.06, 1.80), m_shop_win)
    shake_png = render_sign_png("mall_sweet_shakes.png", [("SWEET SHAKES", 104)], bg=(220, 26, 112), border=(255, 226, 72), colors=[(255, 255, 255)], glossy_grad=True)
    add_sign_panel("SweetShakesSign", (-4.4, 5.48, 2.55), 2.75, 0.68, shake_png, backing_mat=m_gold, glossy=True)

    add_box("ShopMidWall", (0.0, 5.75, 1.55), (3.8, 0.35, 3.10), m_shop_blue)
    add_box("ShopMidWin", (0.0, 5.55, 1.25), (2.9, 0.06, 1.80), m_shop_win)
    burger_png = render_sign_png("mall_burger_plaza.png", [("BURGER PLAZA", 102)], bg=(20, 56, 138), border=(255, 212, 48), colors=[(255, 240, 120)], glossy_grad=True)
    add_sign_panel("BurgerPlazaSign", (0.0, 5.48, 2.55), 2.85, 0.68, burger_png, backing_mat=m_gold, glossy=True)

    add_box("ShopRightWall", (4.4, 5.75, 1.55), (3.4, 0.35, 3.10), m_shop_pink)
    add_box("ShopRightWin", (4.4, 5.55, 1.25), (2.6, 0.06, 1.80), m_shop_win)
    toy_png = render_sign_png("mall_toy_world.png", [("TOY WORLD", 118)], bg=(235, 138, 18), border=(255, 248, 220), colors=[(255, 255, 255)], glossy_grad=True)
    add_sign_panel("ToyWorldSign", (4.4, 5.48, 2.55), 2.65, 0.68, toy_png, backing_mat=m_gold, glossy=True)

    for pi, (px, py) in enumerate([(-3.65, 2.85), (4.05, 2.85)]):
        add_box(f"PalmPot_{pi}", (px, py, 0.35), (0.74, 0.74, 0.70), m_planter)
        add_cyl(f"PalmTrunk_{pi}", (px, py, 1.45), 0.09, 1.65, m_trunk)
        for li in range(5):
            ang = li * (2 * math.pi / 5)
            add_sphere(f"PalmFrond_{pi}_{li}", (px + math.cos(ang) * 0.38, py + math.sin(ang) * 0.38, 2.28), 0.34, m_leaf, scale=(1.35, 0.75, 0.45))

    def build_food_court_table(tname, tx, ty, chair_mat):
        troot = bpy.data.objects.new(tname, None)
        bpy.context.scene.collection.objects.link(troot)
        troot.location = (tx, ty, 0.0)
        add_cyl(f"{tname}_Base", (0, 0, 0.03), 0.38, 0.06, m_steel, parent=troot)
        add_cyl(f"{tname}_Post", (0, 0, 0.43), 0.075, 0.80, m_steel, parent=troot)
        add_cyl(f"{tname}_Top", (0, 0, 0.84), 0.68, 0.08, m_table_top, verts=32, parent=troot)
        add_cyl(f"{tname}_Rim", (0, 0, 0.84), 0.70, 0.05, m_table_rim, verts=32, parent=troot)
        for ci, (cx, cy, crot) in enumerate([(-0.98, 0.45, 0.55), (0.98, 0.45, -0.55)]):
            add_box(f"{tname}_ChSeat_{ci}", (cx, cy, 0.44), (0.44, 0.44, 0.06), chair_mat, rot=(0, 0, crot), parent=troot)
            add_cyl(f"{tname}_ChLeg_{ci}", (cx, cy, 0.22), 0.035, 0.44, m_steel, parent=troot)
        return troot

    center_table = build_food_court_table("CenterFoodTable", 0.0, 0.25, m_chair_red)
    build_food_court_table("SideFoodTableL", -4.15, -0.25, m_chair_teal)
    build_food_court_table("SideFoodTableR", 4.65, 1.55, m_chair_teal)

    add_box("ExitFrameL", (9.15, -1.25, 1.45), (0.20, 0.16, 2.90), m_steel)
    add_box("ExitFrameR", (9.15, 0.75, 1.45), (0.20, 0.16, 2.90), m_steel)
    add_box("ExitHeader", (9.15, -0.25, 2.90), (0.20, 2.18, 0.18), m_steel)
    add_box("ExitOutsideGlow", (9.24, -0.25, 1.42), (0.04, 1.86, 2.78), m_exterior_day)
    door_l = bpy.data.objects.new("MallExitDoorL", None)
    bpy.context.scene.collection.objects.link(door_l)
    door_l.location = (9.12, -1.16, 0.0)
    add_box("ExitGlassL", (0.0, 0.44, 1.40), (0.05, 0.86, 2.72), m_glass, parent=door_l)
    add_box("ExitBarL", (-0.04, 0.44, 1.12), (0.04, 0.72, 0.06), m_steel, parent=door_l)

    door_r = bpy.data.objects.new("MallExitDoorR", None)
    bpy.context.scene.collection.objects.link(door_r)
    door_r.location = (9.12, 0.66, 0.0)
    add_box("ExitGlassR", (0.0, -0.44, 1.40), (0.05, 0.86, 2.72), m_glass, parent=door_r)
    add_box("ExitBarR", (-0.04, -0.44, 1.12), (0.04, 0.72, 0.06), m_steel, parent=door_r)

    exit_png = render_sign_png("mall_exit_sign.png", [("EXIT", 195)], bg=(16, 138, 46), border=(245, 250, 245), colors=[(255, 255, 255)], size=(512, 256), glossy_grad=True)
    add_sign_panel("MallExitSign", (9.02, -0.25, 3.22), 0.96, 0.44, exit_png, rot=(0, 0, -math.pi / 2), backing_mat=m_steel, glossy=True)

    s1, b1 = build_stylish_mall_shopper("Shopper1", (2.65, -0.35, 0.0), -0.30, (0.14, 0.56, 0.94), (0.12, 0.16, 0.26), (0.16, 0.10, 0.06), hat_rgb=(0.92, 0.16, 0.20), shades=True, laugh_txt="HA HA!")
    s2, b2 = build_stylish_mall_shopper("Shopper2", (3.65, -0.15, 0.0), -0.08, (0.94, 0.22, 0.54), (0.18, 0.22, 0.34), (0.94, 0.78, 0.28), hat_rgb=None, shades=True, laugh_txt="LOL!!")
    s3, b3 = build_stylish_mall_shopper("Shopper3", (4.60, -0.38, 0.0),  0.22, (0.14, 0.74, 0.44), (0.14, 0.14, 0.18), (0.06, 0.06, 0.08), hat_rgb=(0.98, 0.76, 0.14), shades=True, laugh_txt="NO WAY!")

    # Fix 7: Animate crowd shoppers bouncing with laughter (small jump loop every 20 frames during 18.86-21.11s)
    for si_idx, sp in enumerate([s1, s2, s3]):
        base_loc = tuple(sp.location)
        key_pose_loc_rot(sp, 1, loc=base_loc, interp="CONSTANT")
        f_start = sec(18.86) + si_idx * 3
        f_end = sec(21.11)
        f = f_start
        while f < f_end:
            key_pose_loc_rot(sp, f, loc=base_loc, interp="BEZIER")
            if f + 6 <= f_end:
                key_pose_loc_rot(sp, f + 6, loc=(base_loc[0], base_loc[1], base_loc[2] + 0.14), interp="BEZIER")
            if f + 12 <= f_end:
                key_pose_loc_rot(sp, f + 12, loc=base_loc, interp="BEZIER")
            f += 20
        key_pose_loc_rot(sp, f_end, loc=base_loc, interp="CONSTANT")

    return {"center_table": center_table, "door_l": door_l, "door_r": door_r, "crowd": [s1, s2, s3], "laugh_bubbles": [b1, b2, b3]}


def build_props_and_fx(narrator, table_brother, gf):
    m_mega_red = make_mat("MegaRed", (0.90, 0.08, 0.14), rough=0.22)
    m_mega_white = make_mat("MegaWhite", (0.98, 0.98, 0.99), rough=0.25)
    m_mega_dark = make_mat("MegaHandle", (0.10, 0.11, 0.14), rough=0.35)
    m_ring_gold = make_mat("SoundRingGold", (1.0, 0.80, 0.12), rough=0.15, emit=2.6)
    m_ring_red = make_mat("SoundRingRed", (1.0, 0.16, 0.24), rough=0.15, emit=2.6)
    m_diaper_white = make_mat("DiaperWhite", (0.99, 0.99, 1.0), rough=0.48)
    m_diaper_band = make_mat("DiaperBlueBand", (0.18, 0.64, 1.0), rough=0.38)
    m_diaper_tab = make_mat("DiaperTabCyan", (0.10, 0.46, 0.92), rough=0.32)
    m_pin_gold = make_mat("SafetyPinGold", (1.0, 0.82, 0.14), rough=0.14, metallic=0.92)
    m_paci_pink = make_mat("PacifierPink", (1.0, 0.20, 0.62), rough=0.18, emit=0.38)
    m_paci_spark = make_mat("PacifierSparkle", (1.0, 0.94, 0.35), rough=0.08, emit=3.6)
    m_paci_nip = make_mat("PacifierNipple", (1.0, 0.78, 0.28), rough=0.22)
    m_shake_pink = make_mat("MilkshakePink", (1.0, 0.42, 0.66), rough=0.18, emit=0.12)
    m_shake_whip = make_mat("MilkshakeWhip", (0.99, 0.98, 0.96), rough=0.40)
    m_straw_red = make_mat("StrawRed", (0.94, 0.08, 0.14), rough=0.22)
    m_sweat = make_mat("SweatDropBlue", (0.16, 0.72, 1.0), rough=0.08, emit=0.60)

    # 1. GIANT MEGAPHONE — Parented to RED-HAIRED BROTHER's RIGHT hand socket (S03-S04)
    megaphone = bpy.data.objects.new("GiantMegaphoneRoot", None)
    bpy.context.scene.collection.objects.link(megaphone)
    megaphone.parent = table_brother.hand_sockets["r_arm"]
    megaphone.location = (0.0, -0.06, 0.04)
    add_box("MegaGrip", (0, 0, -0.02), (0.06, 0.07, 0.18), m_mega_dark, parent=megaphone)
    add_cyl("MegaBack", (0, 0.05, 0.10), 0.09, 0.18, m_mega_red, rot=(math.pi / 2, 0, 0), parent=megaphone)
    add_cone("MegaHorn", (0, -0.18, 0.10), 0.22, 0.09, 0.38, m_mega_white, rot=(-math.pi / 2, 0, 0), parent=megaphone)
    add_torus("MegaRim", (0, -0.37, 0.10), 0.22, 0.024, m_mega_red, rot=(math.pi / 2, 0, 0), parent=megaphone)

    # 2. MAX 3 SOUND RINGS centered on Red-Haired Brother's shout in S05 (fade cleanly within 8 frames!)
    sound_rings = []
    for ri in range(3):
        rmat = m_ring_gold if (ri % 2 == 0) else m_ring_red
        sr = add_torus(f"MegaSoundRing_{ri}", (0.0, 0.05, 2.35), 0.26, 0.030, rmat, rot=(math.pi / 2, 0, 0))
        sound_rings.append(sr)

    # 3. Fix 1: SOFT ROUNDED WHITE DIAPER with small blue tape squares (NO cardboard box!)
    #    rotation_euler=(1.38, 0, 0) cancels the arm's -1.38 pitch so the diaper faces the camera upright!
    diaper = bpy.data.objects.new("GiantDiaperRoot", None)
    bpy.context.scene.collection.objects.link(diaper)
    diaper.parent = table_brother.hand_sockets["l_arm"]
    diaper.location = (0.04, 0.02, -0.06)
    diaper.rotation_euler = (1.38, 0.0, -0.10)
    # Flattened rounded diaper silhouette (clean flat folded diaper shape with blue waistband & tape squares!)
    add_sphere("DiaperFlatTop", (0, 0, 0.06), 0.20, m_diaper_white, scale=(1.28, 0.22, 0.62), parent=diaper)
    add_sphere("DiaperFlatBot", (0, 0, -0.09), 0.15, m_diaper_white, scale=(0.82, 0.24, 0.78), parent=diaper)
    add_sphere("DiaperHipL", (-0.16, 0, 0.04), 0.105, m_diaper_white, scale=(0.88, 0.28, 0.86), parent=diaper)
    add_sphere("DiaperHipR", ( 0.16, 0, 0.04), 0.105, m_diaper_white, scale=(0.88, 0.28, 0.86), parent=diaper)
    # Crisp light-blue waistband + small blue fastening tape squares + gold safety pins
    add_box("DiaperSoftBand", (0, -0.044, 0.11), (0.44, 0.018, 0.062), m_diaper_band, parent=diaper)
    add_box("DiaperTapeL", (-0.20, -0.052, 0.072), (0.076, 0.020, 0.054), m_diaper_tab, parent=diaper)
    add_box("DiaperTapeR", ( 0.20, -0.052, 0.072), (0.076, 0.020, 0.054), m_diaper_tab, parent=diaper)
    add_torus("DiaperPinL", (-0.13, -0.058, -0.01), 0.035, 0.009, m_pin_gold, rot=(math.pi / 2, 0, 0.20), parent=diaper)
    add_torus("DiaperPinR", ( 0.13, -0.058, -0.01), 0.035, 0.009, m_pin_gold, rot=(math.pi / 2, 0, -0.20), parent=diaper)

    # 4. Fix 1: FLAT CIRCULAR PINK PACIFIER with clear ring handle (NO tea kettle!)
    #    rotation_euler=(1.38, 0, 0) keeps the flat pink circle facing straight at the camera!
    pacifier = bpy.data.objects.new("SparklyPacifierRoot", None)
    bpy.context.scene.collection.objects.link(pacifier)
    pacifier.parent = table_brother.hand_sockets["r_arm"]
    pacifier.location = (-0.04, 0.02, -0.06)
    pacifier.rotation_euler = (1.38, 0.0, 0.15)
    # Flat pink circular shield disc + small raised center knob
    add_cyl("PaciFlatDisc", (0, 0, 0.02), 0.175, 0.024, m_paci_pink, rot=(math.pi / 2, 0, 0), parent=pacifier)
    add_cyl("PaciFlatRim", (0, -0.005, 0.02), 0.145, 0.026, m_paci_pink, rot=(math.pi / 2, 0, 0), parent=pacifier)
    add_sphere("PaciCenterKnob", (0, -0.028, 0.02), 0.055, m_paci_pink, scale=(1.0, 0.55, 1.0), parent=pacifier)
    # Clean open circular ring handle hanging right below the center knob (facing camera!)
    add_torus("PaciRingHandle", (0, -0.042, -0.095), 0.095, 0.022, m_paci_pink, rot=(math.pi / 2 - 0.18, 0, 0), parent=pacifier)
    # Small amber silicone nipple tucked behind the disc (never looks like a tea kettle spout!)
    add_sphere("PaciNippleBack", (0, 0.075, 0.02), 0.048, m_paci_nip, scale=(0.85, 1.45, 0.85), parent=pacifier)
    # Crisp sparkling gems around the flat pink circle face
    for si, (sx, sz) in enumerate([(-0.105, 0.085), (0.105, 0.085), (-0.115, -0.030), (0.115, -0.030), (0.0, 0.130)]):
        add_sphere(f"PaciGem_{si}", (sx, -0.020, sz), 0.018, m_paci_spark, parent=pacifier)

    # 5. Fix 3: GF's PINK MILKSHAKE CUP — clearly visible in GF's right hand (S01-S08), drops & splashes on floor in S09!
    milkshake_hand = bpy.data.objects.new("MilkshakeHandRoot", None)
    bpy.context.scene.collection.objects.link(milkshake_hand)
    milkshake_hand.parent = gf.hand_sockets["r_arm"]
    milkshake_hand.location = (0.0, -0.08, 0.08)
    milkshake_hand.rotation_euler = (-1.15, 0.0, 0.0)

    def build_milkshake_meshes(prefix, parent):
        add_cone(f"{prefix}_Cup", (0, 0, 0.08), 0.072, 0.108, 0.32, m_shake_whip, parent=parent)
        add_cyl(f"{prefix}_Band", (0, 0, 0.12), 0.095, 0.11, m_shake_pink, parent=parent)
        add_sphere(f"{prefix}_Whip", (0, 0, 0.26), 0.098, m_shake_pink, scale=(1.0, 1.0, 0.70), parent=parent)
        add_cyl(f"{prefix}_Straw", (0.022, 0, 0.36), 0.015, 0.20, m_straw_red, rot=(0.15, 0.18, 0), parent=parent)

    build_milkshake_meshes("ShakeHand", milkshake_hand)

    milkshake_drop = bpy.data.objects.new("MilkshakeDropRoot", None)
    bpy.context.scene.collection.objects.link(milkshake_drop)
    build_milkshake_meshes("ShakeDrop", milkshake_drop)

    # Fix 2: Small irregular pink splash shape (max radius ~0.35m, well under 0.5m, NOT a huge pool!)
    puddle = bpy.data.objects.new("MilkshakeSplashPuddle", None)
    bpy.context.scene.collection.objects.link(puddle)
    puddle.location = (-1.42, -0.42, 0.010)
    splash_lobes = [
        ( 0.00,  0.00, 0.20, 0.16),
        ( 0.16, -0.07, 0.13, 0.10),
        (-0.15,  0.08, 0.12, 0.11),
        ( 0.09,  0.14, 0.10, 0.08),
        (-0.11, -0.13, 0.09, 0.11),
        ( 0.24,  0.04, 0.05, 0.05),
        (-0.22, -0.02, 0.05, 0.04),
    ]
    for li, (lx, ly, rx, ry) in enumerate(splash_lobes):
        ob = add_cyl(f"SplashLobe_{li}", (lx, ly, 0.0), 1.0, 0.014, m_shake_pink, verts=20, parent=puddle)
        ob.scale = (rx, ry, 1.0)
    splash_drops = [add_sphere(f"ShakeSplash_{i}", (-1.42, -0.42, 0.10), 0.045 + (i % 2) * 0.018, m_shake_pink) for i in range(6)]

    # 6. Rule 8: Blue Sweat Drop parented directly to NARRATOR's HEAD PIVOT at temple level (+0.02 forward!)
    bpy.context.view_layer.update()
    hp = narrator.pivots.get("head") or narrator.root
    h_mn, h_mx = world_bbox(hp)
    tz = (h_mn.z + h_mx.z) * 0.55 if h_mn.x < 1e8 else 1.48
    ty = h_mn.y - 0.02 if h_mn.x < 1e8 else -0.20
    tx = h_mx.x + 0.02 if h_mn.x < 1e8 else 0.20
    sweat_drop = bpy.data.objects.new("NarratorSweatDrop", None)
    bpy.context.scene.collection.objects.link(sweat_drop)
    sweat_drop.parent = hp
    sweat_drop.location = hp.matrix_world.inverted() @ Vector((tx, ty, tz))
    add_sphere("SweatDropMesh", (0, 0, 0), 0.042, m_sweat, scale=(0.75, 0.75, 1.45), parent=sweat_drop)

    return {
        "megaphone": megaphone,
        "sound_rings": sound_rings,
        "diaper": diaper,
        "pacifier": pacifier,
        "milkshake_hand": milkshake_hand,
        "milkshake_drop": milkshake_drop,
        "puddle": puddle,
        "splash_drops": splash_drops,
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

    world = bpy.data.worlds.new("WarmPremiumMallWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (1.0, 0.98, 0.95, 1.0)
        bg.inputs[1].default_value = 0.36

    spot_data = bpy.data.lights.new("CenterTableSpot", type="SPOT")
    spot_data.energy = 680
    spot_data.color = (1.0, 0.90, 0.74)
    spot_data.spot_size = math.radians(52)
    spot_data.spot_blend = 0.45
    spot_data.shadow_soft_size = 0.35
    spot_obj = bpy.data.objects.new("CenterTableSpot", spot_data)
    sc.collection.objects.link(spot_obj)
    spot_obj.location = (0.0, -0.45, 6.10)
    spot_obj.rotation_euler = (0.12, 0.0, 0.0)

    for li, lx in enumerate((-1.2, 3.8, 8.2)):
        ldata = bpy.data.lights.new(f"MallSkylightArea_{li}", type="AREA")
        ldata.energy = 210
        ldata.size = 3.4
        ldata.color = (1.0, 0.96, 0.90)
        lobj = bpy.data.objects.new(f"MallSkylightArea_{li}", ldata)
        sc.collection.objects.link(lobj)
        lobj.location = (lx, 0.2, 6.15)

    fill_data = bpy.data.lights.new("MallFrontFill", type="AREA")
    fill_data.energy = 58
    fill_data.size = 5.0
    fill_data.color = (1.0, 0.98, 0.95)
    fill_obj = bpy.data.objects.new("MallFrontFill", fill_data)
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


def animate_episode(narrator, table_brother, gf, world_objs, props, cam_rig, cam, cdata, tgt):
    # Hide all transient props + laugh bubbles at frame 1
    for obj in [props["megaphone"], props["diaper"], props["pacifier"], props["milkshake_drop"], props["puddle"], props["sweat_drop"]] + props["sound_rings"] + props["splash_drops"] + world_objs["laugh_bubbles"]:
        set_hierarchy_hidden(obj, 1, True)
        key_pose_loc_rot(obj, 1, scale=(0.001, 0.001, 0.001), interp="CONSTANT")

    # Milkshake starts visibly in GF's right hand (S01-S08)
    set_hierarchy_hidden(props["milkshake_hand"], 1, False)
    key_pose_loc_rot(props["milkshake_hand"], 1, scale=(1, 1, 1), interp="CONSTANT")

    # Open mall glass EXIT doors 90 degrees for GF's sprint
    key_pose_loc_rot(world_objs["door_l"], 1, rot=(0, 0, -1.35), interp="CONSTANT")
    key_pose_loc_rot(world_objs["door_r"], 1, rot=(0, 0,  1.35), interp="CONSTANT")

    # =========================================================================
    # 12 AUDIO-SYNCED KINETIC SHOTS (ALL 9 MOTION FIXES + MASTER RULES M1-M9)
    # =========================================================================

    # FIX 1 (0.00 - 3.05s): Hero + GF WALK INTO frame from left (0.0-1.65s), stop at table on "ANNIVERSARY" (~1.65s),
    # GF turns head toward Hero at 2.0s, plus M1 idle sway + blink!
    narrator.walk_in(sec(0.0), sec(1.65), (-2.65, -0.35, 0.0), (-0.85, -0.35, 0.0), rot_z=0.18, keep_r_arm=False)
    narrator.pose(sec(1.65), "idle", head_yaw=-0.12, snap=False)
    narrator.add_idle_alive(sec(1.68), sec(3.00), (-0.85, -0.35, 0.0), 0.18, base_yaw=-0.12, period=26)

    gf.pose(sec(0.0), "hold_shake", head_yaw=0.0, snap=False)
    gf.walk_in(sec(0.0), sec(1.65), (-3.50, -0.30, 0.0), (-1.70, -0.30, 0.0), rot_z=0.35, keep_r_arm=True)
    gf.pose(sec(1.65), "hold_shake", head_yaw=0.0, snap=False)
    # GF turns head toward Hero at 2.0s!
    hp_gf = gf.pivots.get("head")
    if hp_gf:
        key_pose_loc_rot(hp_gf, sec(1.95), rot=(0.0, 0.0, 0.0), interp="BEZIER")
        key_pose_loc_rot(hp_gf, sec(2.15), rot=(0.0, 0.0, -0.42), interp="BEZIER")
    gf.add_idle_alive(sec(2.18), sec(3.00), (-1.70, -0.30, 0.0), 0.35, base_yaw=-0.42, period=26)

    table_brother.place(sec(0.0), (1.05, -0.25, 0.0), rot_z=-0.45)
    table_brother.pose(sec(0.0), "idle", head_yaw=0.0, snap=False)

    # FIX 2 & 3 (3.05 - 6.03s): Cut on word "BROTHER" (3.05s) to 2-shot that INCLUDES Brother;
    # Brother's arms stay IDLE at sides (0 deg) — NO empty raised hands! Hero & Brother have M1 sway + blink.
    table_brother.place(sec(3.05), (0.78, -0.30, 0.0), rot_z=-0.48)
    table_brother.pose(sec(3.05), "idle", head_yaw=-0.18)
    table_brother.add_idle_alive(sec(3.08), sec(5.98), (0.78, -0.30, 0.0), -0.48, base_yaw=-0.18, period=26)

    narrator.place(sec(3.05), (-0.52, -0.35, 0.0), rot_z=0.42)
    narrator.pose(sec(3.05), "idle", head_yaw=0.16)
    narrator.add_idle_alive(sec(3.08), sec(5.98), (-0.52, -0.35, 0.0), 0.42, base_yaw=0.16, period=26)

    # S03 (6.03 - 8.20s): "Suddenly, he jumped on the food court table with a giant megaphone..."
    # Megaphone already in Brother's right hand; Brother leaps onto table (6.03-6.45s) and stays alive on table!
    pop_visible(props["megaphone"], sec(6.03), frame_off=sec(13.30), target_scale=(1, 1, 1))
    table_brother.place(sec(6.03), (0.78, -0.30, 0.0), rot_z=-0.25, interp="BEZIER")
    table_brother.place(sec(6.24), (0.40, 0.02, 1.42), rot_z=-0.12, interp="BEZIER")
    table_brother.place(sec(6.45), (0.0, 0.25, 0.88), rot_z=0.0, interp="CONSTANT")
    table_brother.pose(sec(6.03), "hold_mega", head_yaw=0.0)
    table_brother.add_idle_alive(sec(6.48), sec(8.15), (0.0, 0.25, 0.88), 0.0, base_yaw=0.0, period=24)

    narrator.place(sec(6.03), (-1.15, -0.35, 0.0), rot_z=0.35)
    narrator.pose(sec(6.03), "shock", head_yaw=0.18)
    narrator.add_idle_alive(sec(6.06), sec(8.15), (-1.15, -0.35, 0.0), 0.35, base_yaw=0.18, period=26)

    gf.place(sec(6.03), (-1.92, -0.30, 0.0), rot_z=0.38)
    gf.pose(sec(6.03), "hold_shake", head_yaw=0.15)
    gf.add_idle_alive(sec(6.06), sec(8.15), (-1.92, -0.30, 0.0), 0.38, base_yaw=0.15, period=26)

    # FIX 4 (8.20 - 13.30s): Brother raises megaphone on "screamed" (8.20s), keeps OPEN-MOUTH YELL ("roar")
    # for the ENTIRE 9-12s megaphone beat, and sound rings stay visible 9-12s then fade out at 13.0s!
    table_brother.place(sec(8.20), (0.0, 0.25, 0.88), rot_z=0.0)
    table_brother.pose(sec(8.20), "yell_mega", head_yaw=0.0)
    table_brother.add_idle_alive(sec(8.25), sec(13.25), (0.0, 0.25, 0.88), 0.0, base_yaw=0.0, period=24)

    # S05 (10.23 - 13.30s): Wide shot on "Everyone, my bro still needs a nightlight!" — Hero fully inside frame (FIX 5)!
    narrator.place(sec(10.23), (-1.15, -0.30, 0.0), rot_z=0.18)
    narrator.pose(sec(10.23), "shock", head_yaw=0.12)
    narrator.add_idle_alive(sec(10.26), sec(13.25), (-1.15, -0.30, 0.0), 0.18, base_yaw=0.12, period=26)
    gf.place(sec(10.23), (-1.92, -0.30, 0.0), rot_z=0.32)
    gf.pose(sec(10.23), "hold_shake", head_yaw=0.15)

    # Sound rings visible across the entire 9.0s -> 12.8s megaphone yell beat, fading cleanly by 13.0s!
    for ri, sr in enumerate(props["sound_rings"]):
        f_on = sec(9.0) + ri * 8
        f_peak = sec(11.8) + ri * 4
        f_off = sec(13.0)
        set_hierarchy_hidden(sr, 1, True)
        set_hierarchy_hidden(sr, f_on - 1, True)
        set_hierarchy_hidden(sr, f_on, False)
        set_hierarchy_hidden(sr, f_off, True)
        key_pose_loc_rot(sr, max(1, f_on - 1), loc=(0.0, -0.05, 2.30), scale=(0.001, 0.001, 0.001), interp="CONSTANT")
        key_pose_loc_rot(sr, f_on, loc=(0.0, -0.12, 2.30), scale=(0.90 + ri * 0.25, 0.90 + ri * 0.25, 0.90), interp="BEZIER")
        key_pose_loc_rot(sr, f_peak, loc=(0.0, -0.42, 2.30), scale=(1.85 + ri * 0.35, 1.85 + ri * 0.35, 1.0), interp="BEZIER")
        key_pose_loc_rot(sr, f_off - 4, loc=(0.0, -0.55, 2.30), scale=(0.20, 0.20, 0.20), interp="BEZIER")
        key_pose_loc_rot(sr, f_off, loc=(0.0, -0.60, 2.30), scale=(0.001, 0.001, 0.001), interp="CONSTANT")

    # FIX 6 (13.31 - 16.81s): Diaper + Pacifier close-up with slow push-in;
    # Brother lifts diaper on "DIAPER" (~14.4s) and lifts pacifier on "PACIFIER" (~15.7s)!
    table_brother.place(sec(13.31), (0.0, 0.25, 0.88), rot_z=0.0)
    table_brother.pose(sec(13.31), "show_baby", head_yaw=0.0)
    pop_visible(props["diaper"], sec(13.31), target_scale=(1, 1, 1))
    pop_visible(props["pacifier"], sec(13.31), target_scale=(1, 1, 1))
    # Lift left arm (diaper) on "DIAPER" (14.35s) and right arm (pacifier) on "PACIFIER" (15.65s)
    pv_l = table_brother.pivots.get("l_arm")
    pv_r = table_brother.pivots.get("r_arm")
    if pv_l:
        key_pose_loc_rot(pv_l, sec(14.30), rot=(-1.38, -0.26, 0.0), interp="BEZIER")
        key_pose_loc_rot(pv_l, sec(14.55), rot=(-1.62, -0.22, 0.0), interp="BEZIER")
        key_pose_loc_rot(pv_l, sec(15.20), rot=(-1.42, -0.26, 0.0), interp="BEZIER")
    if pv_r:
        key_pose_loc_rot(pv_r, sec(15.55), rot=(-1.38, 0.26, 0.0), interp="BEZIER")
        key_pose_loc_rot(pv_r, sec(15.80), rot=(-1.62, 0.22, 0.0), interp="BEZIER")
        key_pose_loc_rot(pv_r, sec(16.50), rot=(-1.42, 0.26, 0.0), interp="BEZIER")
    table_brother.add_idle_alive(sec(13.35), sec(16.75), (0.0, 0.25, 0.88), 0.0, base_yaw=0.0, period=24)

    # S07 (16.81 - 18.86s): "yelling, 'Who's a big baby?!'" — Tight horror reaction on Hero + temple sweat drop
    narrator.place(sec(16.81), (-1.15, -0.30, 0.0), rot_z=0.0)
    narrator.pose(sec(16.81), "shock", head_yaw=0.0)
    narrator.add_idle_alive(sec(16.84), sec(18.80), (-1.15, -0.30, 0.0), 0.0, base_yaw=0.0, period=24)
    pop_visible(props["sweat_drop"], sec(16.81), target_scale=(1, 1, 1))

    # FIX 7 (18.86 - 21.11s): Crowd bounces laughing (20-frame jump loop in build_fancy_shopping_mall), phones up,
    # with a fresh crowd angle cut at 20.1s (S08b -> S09)!
    for bi, lb in enumerate(world_objs["laugh_bubbles"]):
        pop_visible(lb, sec(18.90) + bi * 2, frame_off=sec(21.11), target_scale=(1, 1, 1))

    # FIX 8 (21.11 - 24.05s):
    # - 21.11 - 22.35s: GF drops milkshake cup (tumbles into small splash), then GF's HANDS GO TO HER FACE in shock!
    # - 22.35 - 24.05s: GF sprints out the open EXIT doors using the approved fast RUN cycle!
    narrator.place(sec(21.11), (-0.15, 0.35, 0.0), rot_z=0.0)
    gf.place(sec(21.11), (-1.90, -0.25, 0.0), rot_z=0.25)
    gf.pose(sec(21.11), "shock", head_yaw=-0.08)
    # Hands go to face right after dropping the cup (21.45s)!
    gf.pose(sec(21.45), "hands_face", head_yaw=-0.10, snap=False)
    gf.add_idle_alive(sec(21.48), sec(22.30), (-1.90, -0.25, 0.0), 0.25, base_yaw=-0.10, period=24)

    set_hierarchy_hidden(props["milkshake_hand"], sec(21.11) - 1, False)
    set_hierarchy_hidden(props["milkshake_hand"], sec(21.11), True)
    pop_visible(props["milkshake_drop"], sec(21.11), target_scale=(1, 1, 1))
    key_pose_loc_rot(props["milkshake_drop"], sec(21.11), loc=(-1.48, -0.45, 0.96), rot=(0.35, 0.25, 0.10), interp="BEZIER")
    key_pose_loc_rot(props["milkshake_drop"], sec(21.55), loc=(-1.42, -0.44, 0.26), rot=(1.32, 0.55, 0.35), interp="BEZIER")
    key_pose_loc_rot(props["milkshake_drop"], sec(21.75), loc=(-1.38, -0.42, 0.09), rot=(1.58, 0.65, 0.45), interp="CONSTANT")
    pop_visible(props["puddle"], sec(21.45), target_scale=(1, 1, 1))

    for i, sd in enumerate(props["splash_drops"]):
        f_on = sec(21.45)
        f_mid = f_on + 4
        f_off = f_on + 22
        set_hierarchy_hidden(sd, 1, True)
        set_hierarchy_hidden(sd, f_on - 1, True)
        set_hierarchy_hidden(sd, f_on, False)
        set_hierarchy_hidden(sd, f_off, True)
        ang = i * (2 * math.pi / len(props["splash_drops"]))
        x0, y0, z0 = -1.42, -0.42, 0.06
        x1, y1, z1 = -1.42 + math.cos(ang) * 0.28, -0.42 + math.sin(ang) * 0.28, 0.28
        key_pose_loc_rot(sd, max(1, f_on - 1), loc=(x0, y0, z0), scale=(0.001, 0.001, 0.001), interp="CONSTANT")
        key_pose_loc_rot(sd, f_on, loc=(x0, y0, z0), scale=(1.0, 1.0, 1.0), interp="BEZIER")
        key_pose_loc_rot(sd, f_mid, loc=((x0 + x1) * 0.5, (y0 + y1) * 0.5, z1), scale=(1.0, 1.0, 1.0), interp="BEZIER")
        key_pose_loc_rot(sd, f_off - 4, loc=(x1, y1, 0.08), scale=(0.15, 0.15, 0.15), interp="BEZIER")
        key_pose_loc_rot(sd, f_off, loc=(x1, y1, 0.06), scale=(0.001, 0.001, 0.001), interp="CONSTANT")

    # Approved fast sprint/run cycle toward EXIT door (22.35 - 24.00s)
    gf.sprint(sec(22.35), sec(24.00), (5.20, -0.25, 0.0), (9.55, -0.25, 0.0), rot_z=1.57)

    # FIX 9 (24.00 - 25.31s): Cut BACK to Hero ALONE in the food court, SAD face, slow push-in, never ending on empty wall!
    table_brother.place(sec(24.00), (16.0, 4.0, 0.0), rot_z=0.0)
    narrator.place(sec(24.00), (-1.15, -0.30, 0.0), rot_z=0.0)
    narrator.pose(sec(24.00), "shrug", head_yaw=0.0)
    narrator.add_idle_alive(sec(24.03), sec(25.31), (-1.15, -0.30, 0.0), 0.0, base_yaw=0.0, period=26)

    # =========================================================================
    # M4: FACE LOCK (Yelling Brother stays open-mouth "roar" 8.20 -> 13.30s!)
    # =========================================================================
    narrator.set_faces([
        (sec(0.0),   "smile"),
        (sec(3.05),  "smug"),
        (sec(6.03),  "shocked"),
        (sec(16.81), "horror"),
        (sec(24.00), "sad"),
    ])
    table_brother.set_faces([
        (sec(0.0),   "smug"),
        (sec(3.05),  "smile"),
        (sec(6.03),  "evil"),
        (sec(8.20),  "roar"),
        (sec(13.31), "smile"),
    ])
    gf.set_faces([
        (sec(0.0),   "smile"),
        (sec(6.03),  "shocked"),
        (sec(21.11), "shocked"),
    ])

    # =========================================================================
    # M3 & M8: 12 CAMERA SHOTS (<=2.5s cuts, single move per shot, ends on Hero!)
    # =========================================================================
    shots = [
        # S01 (0.00-3.05s): Wide food court — Hero & GF walk in from left & stop at table on "ANNIVERSARY" (5% push-in)
        (0.00,  3.05,  (-1.35, -4.65, 1.30), (-1.35, -4.35, 1.30), (-1.35, -0.30, 1.08), (-1.35, -0.30, 1.08), 31, 33,  0.0, None, 0.0),
        # S02 (3.05-6.03s): Cut on "BROTHER" to 2-shot including Hero & idle-armed Brother (+6 deg tilt, 6% push-in)
        (3.05,  6.03,  (0.12, -4.15, 1.26),  (0.12, -3.88, 1.26),  (0.12, -0.32, 1.08),  (0.12, -0.32, 1.08),  33, 35,  6.0, None, 0.0),
        # S03 (6.03-8.20s): Low-angle wide — Brother leaps onto table with megaphone; Hero & GF fully inside frame!
        (6.03,  8.20,  (-0.55, -5.35, 1.15), (-0.55, -5.02, 1.15), (-0.55, 0.15, 1.66),  (-0.55, 0.15, 1.66),  26, 28,  0.0, None, 0.0),
        # S04 (8.20-10.23s): Low-angle close-up on Brother raising megaphone & open-mouth yelling (-7 deg tilt, 7% push-in)
        (8.20,  10.23, (0.0, -3.25, 1.35),   (0.0, -2.98, 1.35),   (0.0, 0.25, 2.02),    (0.0, 0.25, 2.04),    35, 38, -7.0, None, 0.0),
        # S05 (10.23-13.30s): Wide megaphone yell + sound rings (9-12s), Hero 100% inside frame (no sleeve crop!)
        (10.23, 13.30, (-0.55, -5.45, 1.18), (-0.55, -5.12, 1.18), (-0.55, 0.10, 1.64),  (-0.55, 0.10, 1.64),  26, 28,  6.0, 10.25, 0.10),
        # S06 (13.30-16.81s): Slow push-in on diaper + pacifier close-up as Brother lifts each prop on its word!
        (13.30, 16.81, (0.0, -3.65, 1.44),   (0.0, -3.15, 1.44),   (0.0, 0.25, 1.98),    (0.0, 0.25, 2.02),    33, 38, -6.0, None, 0.0),
        # S07 (16.81-18.86s): Tight horror reaction on Hero with temple sweat drop (+8 deg tilt, 7% push-in)
        (16.81, 18.86, (-1.15, -2.55, 1.24), (-1.15, -2.30, 1.24), (-1.15, -0.30, 1.18), (-1.15, -0.30, 1.20), 39, 42,  8.0, None, 0.0),
        # S08 (18.86-20.05s): Crowd angle 1 — Mall shoppers bouncing laughing & recording on phones (-5.5 deg tilt)
        (18.86, 20.05, (3.62, -4.65, 1.38),  (3.62, -4.42, 1.38),  (3.62, -0.25, 1.22),  (3.62, -0.25, 1.22),  30, 32, -5.5, None, 0.0),
        # S09 (20.05-21.11s): New crowd angle 2 at 20-21s — Low-angle reverse pan across laughing shoppers (+5 deg tilt)
        (20.05, 21.11, (2.35, -3.95, 1.12),  (2.75, -3.75, 1.12),  (3.75, -0.25, 1.28),  (3.95, -0.25, 1.28),  33, 35,  5.0, None, 0.0),
        # S10 (21.11-22.35s): GF drops milkshake into small splash & puts hands to her shocked face (+7 deg tilt)
        (21.11, 22.35, (-1.72, -3.35, 1.18), (-1.72, -3.08, 1.18), (-1.68, -0.28, 0.96), (-1.68, -0.28, 0.98), 37, 40,  7.0, None, 0.0),
        # S11 (22.35-24.00s): GF sprinting out the framed glass EXIT doors (approved fast run cycle!)
        (22.35, 24.00, (5.85, -4.15, 1.18),  (6.25, -3.85, 1.18),  (7.85, -0.25, 1.28),  (8.35, -0.25, 1.28),  30, 32,  0.0, None, 0.0),
        # S12 (24.00-25.31s): Cut BACK to Hero ALONE in food court, sad face, slow push-in, never ending on empty wall!
        (24.00, 25.31, (-1.15, -2.85, 1.24), (-1.15, -2.42, 1.24), (-1.15, -0.30, 1.14), (-1.15, -0.30, 1.16), 37, 42,  0.0, None, 0.0),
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
    world_objs = build_fancy_shopping_mall()

    # Fix 1: Swap actors! Red-Haired / Black-Hoodie / Sunglasses model = table_brother ON TABLE (S03-S06);
    # Clean dark-haired black-outfit model (NO cap, NO teal tie) = narrator (boyfriend) on floor!
    table_brother = ActorRig("TableBrother", build_hero_red(), target_height=1.88)
    attach_sunglasses_to_actor(table_brother)
    narrator = ActorRig("Narrator", build_hero_brother(location=(0, 0, 0), rot_z=0.0, default_face="smile", name="HeroNarrator"), target_height=1.86)
    style_narrator_main_hero(narrator)
    gf = ActorRig("GF", build_hero_gf(location=(0, 0, 0), rot_z=0.0, default_face="smile", name="HeroGF"), target_height=1.78)
    # Remove any default white purse/book prop from GF's hand so she ONLY holds her milkshake cup (and empty hands when dropped!)
    for obj in walk_descendants(gf.root):
        if obj.type == "MESH" and any(k in obj.name.lower() for k in ("bag", "purse", "book", "phone", "clutch", "box", "prop")):
            obj.hide_viewport = True
            obj.hide_render = True

    props = build_props_and_fx(narrator, table_brother, gf)
    cam_rig, cam, cdata, tgt = build_camera()
    animate_episode(narrator, table_brother, gf, world_objs, props, cam_rig, cam, cdata, tgt)

    sc = bpy.context.scene
    sc.frame_start = 1
    sc.frame_end = int(cfg.get("frames", 760))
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
