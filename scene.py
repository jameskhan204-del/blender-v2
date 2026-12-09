import argparse
import json
import math
import os
import random
import sys
import bpy
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFont

REPO_DIR = os.path.dirname(os.path.abspath(__file__))
if REPO_DIR not in sys.path:
    sys.path.insert(0, REPO_DIR)

from hero_red import build_hero_red
from characters.hero_brother import build_hero_brother
from characters.hero_gf import build_hero_gf

FPS = 30
TEX_DIR = "/tmp/ep4_tex"
os.makedirs(TEX_DIR, exist_ok=True)


def sec(s):
    return max(1, int(round(s * FPS)) + 1)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def shade_smooth(obj):
    if obj and obj.type == "MESH" and obj.data:
        for poly in obj.data.polygons:
            poly.use_smooth = True


def make_mat(name, rgba, rough=0.40, metallic=0.0, emit=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if emit > 0.0:
        bsdf.inputs["Emission Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_image_mat(name, img_path, emit=0.35):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(img_path)
    bsdf.inputs["Roughness"].default_value = 0.45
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


def render_sign_png(filename, lines, bg=(255, 252, 235), border=(30, 30, 35), colors=None, size=(1024, 640)):
    path = os.path.join(TEX_DIR, filename)
    img = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(img)
    W, H = size
    d.rectangle([12, 12, W - 12, H - 12], outline=border, width=22)
    n = len(lines)
    y_step = (H - 80) // max(1, n)
    for i, (txt, fsize) in enumerate(lines):
        font = load_font(fsize)
        col = colors[i] if (colors and i < len(colors)) else (20, 20, 25)
        bbox = d.textbbox((0, 0), txt, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x = (W - tw) // 2
        y = 40 + i * y_step + max(0, (y_step - th) // 2)
        d.text((x + 4, y + 4), txt, font=font, fill=(195, 195, 200))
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


def add_sign_panel(name, loc, width, height, img_path, rot=(0, 0, 0), parent=None, backing_mat=None):
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    root.location = loc
    root.rotation_euler = rot
    if parent:
        root.parent = parent
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, -0.025, 0), rotation=(math.pi / 2, 0, 0))
    pl = bpy.context.active_object
    pl.name = name + "_Face"
    pl.scale = (width, height, 1.0)
    pl.data.materials.append(make_image_mat(name + "_Mat", img_path))
    pl.parent = root
    if backing_mat:
        add_box(name + "_Back", (0, 0.02, 0), (width + 0.08, 0.06, height + 0.08), backing_mat, parent=root)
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


def pop_visible(obj, frame_on, frame_off=None, target_scale=(1, 1, 1)):
    key_pose_loc_rot(obj, max(1, frame_on - 1), scale=(0.001, 0.001, 0.001), interp="CONSTANT")
    key_pose_loc_rot(obj, frame_on, scale=(target_scale[0] * 1.12, target_scale[1] * 1.12, target_scale[2] * 1.12), interp="BEZIER")
    key_pose_loc_rot(obj, frame_on + 3, scale=target_scale, interp="BEZIER")
    if frame_off is not None:
        key_pose_loc_rot(obj, frame_off - 1, scale=target_scale, interp="CONSTANT")
        key_pose_loc_rot(obj, frame_off, scale=(0.001, 0.001, 0.001), interp="CONSTANT")


def walk_descendants(obj):
    out = []
    for c in obj.children:
        out.append(c)
        out.extend(walk_descendants(c))
    return out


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

        # Head pivot: 100% LOCKED STILL (zero oscillation/wiggle loops ever!)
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

    def _discover_limbs(self):
        for o in list(self.raw_root.children):
            if o == self.head_group:
                continue
            mn, mx = world_bbox(o)
            if mn.x > 1e8:
                continue
            cx = (mn.x + mx.x) * 0.5
            cz = (mn.z + mx.z) * 0.5
            if abs(cx) < 0.14:
                continue
            if cz > self.height * 0.43:
                key = "r_arm" if cx < 0 else "l_arm"
            else:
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

        hand_local = (0.0, -0.06, -(jz - mn.z) + 0.06)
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
        fallback = "smile" if "smile" in valid_keys else valid_keys[0]
        for frame, fname in events:
            chosen = fname if fname in self.face_map else fallback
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

    def pose(self, frame, style="idle", head_yaw=0.0, snap=True):
        if snap and frame > 1:
            for k in ("l_arm", "r_arm", "l_leg", "r_leg", "head"):
                pv = self.pivots.get(k)
                if pv:
                    set_key(pv, "rotation_euler", frame - 1, interp="CONSTANT")

        presets = {
            "idle":         {"l_arm": (0.0, -0.06, 0.0),   "r_arm": (0.0, 0.06, 0.0),    "l_leg": (0, 0, 0),      "r_leg": (0, 0, 0)},
            "point":        {"l_arm": (-1.35, -0.08, 0.0), "r_arm": (0.05, 0.06, 0.0),   "l_leg": (0, 0, 0),      "r_leg": (0, 0, 0)},
            "point_r":      {"l_arm": (0.05, -0.06, 0.0),  "r_arm": (-1.35, 0.08, 0.0),  "l_leg": (0, 0, 0),      "r_leg": (0, 0, 0)},
            "hold_r":       {"l_arm": (0.0, -0.06, 0.0),   "r_arm": (-1.25, 0.08, 0.0),  "l_leg": (0, 0, 0),      "r_leg": (0, 0, 0)},
            "hold_both":    {"l_arm": (-1.35, 0.16, 0.0),  "r_arm": (-1.35, -0.16, 0.0), "l_leg": (0, 0, 0),      "r_leg": (0, 0, 0)},
            "carry_high":   {"l_arm": (-1.45, 0.22, 0.0),  "r_arm": (-1.45, -0.22, 0.0), "l_leg": (0.08, 0, 0),   "r_leg": (-0.08, 0, 0)},
            "flex":         {"l_arm": (-2.25, -0.35, 0.0), "r_arm": (-2.25, 0.35, 0.0),  "l_leg": (0, -0.04, 0),  "r_leg": (0, 0.04, 0)},
            "panic":        {"l_arm": (-2.15, -0.58, 0.0), "r_arm": (-2.15, 0.58, 0.0),  "l_leg": (0.08, 0, 0),   "r_leg": (-0.08, 0, 0)},
            "shrug":        {"l_arm": (-0.55, -0.68, 0.0), "r_arm": (-0.55, 0.68, 0.0),  "l_leg": (0, 0, 0),      "r_leg": (0, 0, 0)},
            "explain":      {"l_arm": (-1.05, -0.34, 0.0), "r_arm": (-1.05, 0.34, 0.0),  "l_leg": (0, 0, 0),      "r_leg": (0, 0, 0)},
            "crossed":      {"l_arm": (-0.85, 0.38, 0.0),  "r_arm": (-0.85, -0.38, 0.0), "l_leg": (0, 0, 0),      "r_leg": (0, 0, 0)},
            "slap":         {"l_arm": (-0.85, 0.38, 0.0),  "r_arm": (-1.55, 0.05, 0.0),  "l_leg": (0, 0, 0),      "r_leg": (0, 0, 0)},
        }
        p = presets.get(style, presets["idle"])
        for k in ("l_arm", "r_arm", "l_leg", "r_leg"):
            pv = self.pivots.get(k)
            if pv:
                key_pose_loc_rot(pv, frame, rot=p[k], interp="BEZIER")

        # Head stays 100% locked still (only Z yaw, zero X/Y pitch, zero wobble!)
        hp = self.pivots.get("head")
        if hp:
            key_pose_loc_rot(hp, frame, rot=(0.0, 0.0, head_yaw), interp="BEZIER")

    def walk(self, f0, f1, p0, p1, rot_z):
        steps = max(2, (f1 - f0) // 6)
        for i in range(steps + 1):
            t = i / steps
            f = int(round(f0 + t * (f1 - f0)))
            x = p0[0] + (p1[0] - p0[0]) * t
            y = p0[1] + (p1[1] - p0[1]) * t
            bob = (abs(math.sin(i * math.pi * 0.5)) * 0.022) if (0 < i < steps) else 0.0
            self.place(f, (x, y, bob), rot_z=rot_z, lean_x=0.04, interp="LINEAR")
            sw = 0.48 * (1 if i % 2 == 0 else -1) if i < steps else 0.0
            for k, sign in (("l_leg", 1), ("r_leg", -1), ("l_arm", -0.65), ("r_arm", 0.65)):
                pv = self.pivots.get(k)
                if pv:
                    key_pose_loc_rot(pv, f, rot=(sw * sign, 0.0, 0.0), interp="BEZIER")


def build_fake_restaurant_living_room():
    # Rich, high-contrast Roblox materials (warm wood, burgundy carpet, gold trim, crisp white tablecloth)
    m_floor = make_mat("HardwoodFloor", (0.46, 0.27, 0.13), rough=0.32)
    m_plank = make_mat("FloorGroove", (0.28, 0.15, 0.07), rough=0.55)
    m_wall = make_mat("CreamWall", (0.94, 0.88, 0.76), rough=0.55)
    m_wainscot = make_mat("WainscotWood", (0.34, 0.18, 0.09), rough=0.40)
    m_trim = make_mat("CrownWhite", (0.97, 0.97, 0.98), rough=0.35)
    m_burgundy = make_mat("RoyalBurgundy", (0.58, 0.06, 0.12), rough=0.65)
    m_gold = make_mat("BrightGold", (0.96, 0.76, 0.16), rough=0.18, metallic=0.88)
    m_cloth = make_mat("WhiteTablecloth", (0.98, 0.98, 0.99), rough=0.45)
    m_velvet = make_mat("RedVelvet", (0.76, 0.08, 0.14), rough=0.55)
    m_door = make_mat("FrontDoorWood", (0.42, 0.20, 0.09), rough=0.35)
    m_win_sky = make_mat("SunnyWindowSky", (0.45, 0.80, 1.0), rough=0.10, emit=0.85)
    m_win_tree = make_mat("SunnyWindowTree", (0.18, 0.64, 0.22), rough=0.45, emit=0.35)
    m_counter = make_mat("KitchenCounter", (0.24, 0.26, 0.30), rough=0.30)
    m_marble = make_mat("MarbleTop", (0.92, 0.93, 0.95), rough=0.18)
    m_brass = make_mat("BrassLamp", (0.92, 0.72, 0.20), rough=0.20, metallic=0.85)
    m_candle = make_mat("CandleFlame", (1.0, 0.86, 0.28), rough=0.10, emit=2.6)

    # 1. Warm Oak Hardwood Floor with plank seams
    add_box("LivingFloor", (0.0, 0.5, -0.05), (14.0, 14.0, 0.10), m_floor)
    for px in (-4.5, -3.0, -1.5, 0.0, 1.5, 3.0, 4.5):
        add_box(f"FloorSeam_{px}", (px, 0.5, 0.001), (0.025, 13.8, 0.005), m_plank)

    # 2. Living Room Back Wall (y = 3.8) + Left Wall (x = -4.2) + Right Wall (x = 4.2)
    add_box("BackWall", (0.0, 3.95, 2.20), (9.2, 0.24, 4.40), m_wall)
    add_box("BackWainscot", (0.0, 3.81, 0.52), (9.1, 0.08, 1.04), m_wainscot)
    add_box("BackChairRail", (0.0, 3.79, 1.06), (9.15, 0.12, 0.08), m_trim)
    add_box("BackCrown", (0.0, 3.78, 4.28), (9.2, 0.18, 0.20), m_trim)

    add_box("LeftWall", (-4.35, 0.5, 2.20), (0.24, 10.0, 4.40), m_wall)
    add_box("LeftWainscot", (-4.21, 0.5, 0.52), (0.08, 9.8, 1.04), m_wainscot)
    add_box("RightWall", (4.35, 0.5, 2.20), (0.24, 10.0, 4.40), m_wall)
    add_box("RightWainscot", (4.21, 0.5, 0.52), (0.08, 9.8, 1.04), m_wainscot)

    # 3. Large Sunny Living Room Window on Left-Back Wall (y = 3.82, x = -2.35)
    add_box("WinFrame", (-2.35, 3.81, 2.35), (1.85, 0.10, 1.55), m_trim)
    add_box("WinGlass", (-2.35, 3.82, 2.35), (1.65, 0.04, 1.35), m_win_sky)
    add_sphere("WinTree", (-2.35, 3.81, 1.95), 0.45, m_win_tree, scale=(1.5, 0.1, 0.7))
    add_box("WinMullionV", (-2.35, 3.78, 2.35), (0.06, 0.06, 1.38), m_trim)
    add_box("WinMullionH", (-2.35, 3.78, 2.35), (1.68, 0.06, 0.06), m_trim)
    add_box("CurtainL", (-3.32, 3.74, 2.35), (0.34, 0.14, 1.72), m_burgundy)
    add_box("CurtainR", (-1.38, 3.74, 2.35), (0.34, 0.14, 1.72), m_burgundy)

    # 4. Kitchen Pass-Through Counter on Right-Back (x = 1.65, y = 3.15) where Brother grabs the burger tower!
    add_box("KitchenBase", (1.65, 3.25, 0.50), (2.20, 0.85, 1.00), m_counter)
    add_box("KitchenTop", (1.65, 3.25, 1.03), (2.32, 0.95, 0.08), m_marble)
    add_box("KitchenSignBack", (1.65, 3.78, 2.35), (2.25, 0.08, 1.15), m_wainscot)

    # 5. Fake "5-STAR VIP RESTAURANT" Gold-Framed Banner on Back Wall (x = -0.15, y = 2.65)
    banner_png = render_sign_png(
        "fake_restaurant_banner.png",
        [("LE BROTHER", 110), ("5-STAR VIP", 132)],
        bg=(110, 12, 24),
        border=(245, 195, 42),
        colors=[(255, 225, 95), (255, 255, 255)],
        size=(1024, 620),
    )
    add_sign_panel("RestaurantBanner", (-0.15, 3.76, 2.65), 1.95, 1.15, banner_png, backing_mat=m_gold)

    # 6. Front Door on Right Wall (x = 4.18, y = -0.35) where Hero walks in with groceries & GF storms out!
    add_box("EntryJambL", (4.18, -0.92, 1.35), (0.16, 0.12, 2.70), m_trim)
    add_box("EntryJambR", (4.18, 0.22, 1.35), (0.16, 0.12, 2.70), m_trim)
    add_box("EntryHeader", (4.18, -0.35, 2.66), (0.16, 1.26, 0.14), m_trim)
    door_pivot = bpy.data.objects.new("LivingDoorPivot", None)
    bpy.context.scene.collection.objects.link(door_pivot)
    door_pivot.location = (4.16, 0.16, 0.0)
    add_box("LivingDoorMesh", (0.0, -0.50, 1.30), (0.08, 0.98, 2.58), m_door, parent=door_pivot)
    add_sphere("LivingDoorKnob", (-0.07, -0.86, 1.15), 0.055, m_gold, parent=door_pivot)

    # 7. Ornate Red & Gold Rug in Center-Right aisle (y = -0.15, x = 0.75) that Brother TRIPS on!
    rug = bpy.data.objects.new("TripRugRoot", None)
    bpy.context.scene.collection.objects.link(rug)
    rug.location = (0.75, -0.15, 0.008)
    add_box("RugBorder", (0, 0, 0), (1.85, 2.45, 0.016), m_gold, parent=rug)
    add_box("RugCenter", (0, 0, 0.004), (1.62, 2.20, 0.018), m_burgundy, parent=rug)
    # Rolled trip-lip on the rug edge that kicks up when Brother trips!
    rug_lip = add_cyl("RugTripLip", (0.75, 0.85, 0.03), 0.035, 1.65, m_burgundy, rot=(0, math.pi / 2, 0), verts=20)

    # 8. VIP Dining Table (left-center at x = -1.25, y = 0.25) with crisp white tablecloth, gold candelabra, & red velvet chair
    table = bpy.data.objects.new("VipTableRoot", None)
    bpy.context.scene.collection.objects.link(table)
    table.location = (-1.25, 0.25, 0.0)
    add_cyl("TablePedestal", (0, 0, 0.42), 0.10, 0.84, m_gold, parent=table)
    add_cyl("TableBase", (0, 0, 0.03), 0.42, 0.06, m_gold, parent=table)
    add_cyl("TableTop", (0, 0, 0.86), 0.78, 0.08, m_cloth, verts=36, parent=table)
    add_cyl("TableClothSkirt", (0, 0, 0.64), 0.77, 0.42, m_cloth, verts=36, parent=table)
    add_cyl("TableGoldTrim", (0, 0, 0.83), 0.79, 0.03, m_gold, verts=36, parent=table)
    # Fancy gold candle + silver dinner plate on table
    add_cyl("DinnerPlate", (0.28, -0.10, 0.91), 0.20, 0.025, m_trim, parent=table)
    add_cyl("CandleHolder", (-0.25, 0.18, 0.96), 0.05, 0.16, m_gold, parent=table)
    add_sphere("CandleGlow", (-0.25, 0.18, 1.08), 0.045, m_candle, parent=table)

    # Red Velvet VIP Chair on left side of table (GF sits/stands right at the VIP table!)
    add_box("VipChairSeat", (-2.15, 0.25, 0.46), (0.58, 0.58, 0.10), m_velvet)
    add_box("VipChairBack", (-2.40, 0.25, 0.92), (0.10, 0.58, 0.86), m_velvet)
    add_box("VipChairTrim", (-2.40, 0.25, 1.36), (0.12, 0.62, 0.08), m_gold)
    for lx, ly in ((-2.38, 0.02), (-2.38, 0.48), (-1.92, 0.02), (-1.92, 0.48)):
        add_cyl(f"ChairLeg_{lx}_{ly}", (lx, ly, 0.22), 0.03, 0.44, m_gold)

    # 9. Gold Stanchion Posts + Red Velvet VIP Rope framing the restaurant corner
    for si, (sx, sy) in enumerate([(-2.85, -1.35), (-0.15, -1.55)]):
        add_cyl(f"StanchionBase_{si}", (sx, sy, 0.03), 0.18, 0.06, m_gold)
        add_cyl(f"StanchionPost_{si}", (sx, sy, 0.52), 0.035, 0.96, m_gold)
        add_sphere(f"StanchionBall_{si}", (sx, sy, 1.02), 0.065, m_gold)
    add_cyl("VelvetRope", (-1.50, -1.45, 0.86), 0.028, 2.70, m_velvet, rot=(0, math.pi / 2, -0.07))

    return {"door_pivot": door_pivot, "rug_lip": rug_lip, "table": table}


def build_props(hero, brother, gf):
    m_gold = make_mat("TrophyGold", (0.98, 0.78, 0.14), rough=0.14, metallic=0.90)
    m_water = make_mat("TapWaterBlue", (0.28, 0.76, 1.0), rough=0.06, emit=0.35)
    m_cash = make_mat("DollarGreen", (0.14, 0.66, 0.22), rough=0.50)
    m_bun = make_mat("BurgerBun", (0.86, 0.54, 0.20), rough=0.45)
    m_patty = make_mat("BurgerPatty", (0.30, 0.14, 0.07), rough=0.65)
    m_cheese = make_mat("BurgerCheese", (1.0, 0.80, 0.10), rough=0.35)
    m_lettuce = make_mat("BurgerLettuce", (0.16, 0.72, 0.20), rough=0.50)
    m_silver = make_mat("PlatterSilver", (0.86, 0.88, 0.92), rough=0.18, metallic=0.90)
    m_bag = make_mat("GroceryKraft", (0.76, 0.56, 0.32), rough=0.65)
    m_carrot = make_mat("GroceryCarrot", (0.98, 0.44, 0.08), rough=0.45)
    m_milk = make_mat("GroceryMilk", (0.96, 0.97, 1.0), rough=0.25)
    m_apple = make_mat("GroceryApple", (0.88, 0.10, 0.12), rough=0.25)

    # 1. Giant "$5,000" Cash Stack / Bill held by Brother in S03
    cash_stack = bpy.data.objects.new("CashStackRoot", None)
    bpy.context.scene.collection.objects.link(cash_stack)
    cash_stack.parent = brother.hand_sockets["r_arm"]
    cash_stack.location = (0.0, -0.06, 0.0)
    add_box("CashBills", (0, 0, 0), (0.28, 0.16, 0.12), m_cash, parent=cash_stack)
    add_box("CashBand", (0, 0, 0), (0.06, 0.17, 0.13), m_gold, parent=cash_stack)

    # 2. Gold Trophy filled with Tap Water ("DIAMOND SOUP") — starts in Brother's hand (S04), lands on VIP table (S05)!
    trophy = bpy.data.objects.new("GoldTrophyRoot", None)
    bpy.context.scene.collection.objects.link(trophy)
    trophy.location = (-1.10, 0.25, 0.90)
    add_cyl("TrophyBase", (0, 0, 0.04), 0.13, 0.08, m_gold, parent=trophy)
    add_cyl("TrophyStem", (0, 0, 0.15), 0.045, 0.16, m_gold, parent=trophy)
    add_cyl("TrophyCup", (0, 0, 0.34), 0.16, 0.24, m_gold, parent=trophy)
    add_cyl("TrophyWater", (0, 0, 0.44), 0.145, 0.04, m_water, parent=trophy)

    # 3. Giant Tower of 30 Burgers on a Silver Platter (Brother carries it in S06, trips in S07!)
    burger_tower = bpy.data.objects.new("BurgerTowerRoot", None)
    bpy.context.scene.collection.objects.link(burger_tower)
    add_cyl("SilverPlatter", (0, 0, 0.02), 0.42, 0.04, m_silver, verts=32, parent=burger_tower)

    def make_single_burger(name, loc, parent=None, scale_val=1.0):
        b = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(b)
        b.location = loc
        b.scale = (scale_val, scale_val, scale_val)
        if parent:
            b.parent = parent
        add_cyl(name + "_Bot", (0, 0, 0.02), 0.13, 0.035, m_bun, verts=20, parent=b)
        add_cyl(name + "_Pat", (0, 0, 0.045), 0.135, 0.03, m_patty, verts=20, parent=b)
        add_box(name + "_Chz", (0, 0, 0.065), (0.21, 0.21, 0.015), m_cheese, rot=(0, 0, 0.4), parent=b)
        add_cyl(name + "_Let", (0, 0, 0.078), 0.14, 0.016, m_lettuce, verts=16, parent=b)
        add_sphere(name + "_Top", (0, 0, 0.09), 0.13, m_bun, scale=(1.0, 1.0, 0.55), parent=b)
        return b

    # Build 3 stacked columns of 10 burgers = 30 burgers on the tower!
    cols = [(-0.14, -0.08), (0.14, -0.08), (0.0, 0.14)]
    for ci, (cx, cy) in enumerate(cols):
        for layer in range(10):
            make_single_burger(f"TowerBurger_{ci}_{layer}", (cx, cy, 0.04 + layer * 0.115), parent=burger_tower, scale_val=0.88)

    # 30 Loose Flying / Lap-Piled Burgers for S07-S14!
    flying_burgers = [make_single_burger(f"FlyBurger_{i}", (-1.6, 0.25, 0.65), scale_val=0.95) for i in range(30)]

    # 4. Two Full Brown Paper Grocery Bags held by Hero in S09-S10
    bag_l = bpy.data.objects.new("GroceryBagL", None)
    bpy.context.scene.collection.objects.link(bag_l)
    bag_l.parent = hero.hand_sockets["l_arm"]
    bag_l.location = (0.0, -0.05, -0.14)
    add_box("BagMeshL", (0, 0, 0), (0.28, 0.22, 0.36), m_bag, parent=bag_l)
    add_cyl("BaguetteL", (-0.06, 0, 0.24), 0.04, 0.26, m_bun, rot=(0.15, -0.15, 0), parent=bag_l)
    add_sphere("AppleL", (0.06, 0.03, 0.20), 0.065, m_apple, parent=bag_l)

    bag_r = bpy.data.objects.new("GroceryBagR", None)
    bpy.context.scene.collection.objects.link(bag_r)
    bag_r.parent = hero.hand_sockets["r_arm"]
    bag_r.location = (0.0, -0.05, -0.14)
    add_box("BagMeshR", (0, 0, 0), (0.28, 0.22, 0.36), m_bag, parent=bag_r)
    add_box("MilkCartonR", (-0.05, 0, 0.22), (0.10, 0.10, 0.22), m_milk, parent=bag_r)
    add_cyl("CarrotR", (0.06, -0.02, 0.23), 0.032, 0.22, m_carrot, rot=(-0.2, 0.1, 0), parent=bag_r)

    # 5. Giant "1 STAR" Sticker slapped onto Hero's Forehead in S11-S14!
    star_png = render_sign_png(
        "one_star_sticker.png",
        [("★ 1 STAR ★", 138), ("WORST FOOD!", 96)],
        bg=(255, 232, 36),
        border=(220, 22, 22),
        colors=[(220, 20, 20), (20, 20, 25)],
        size=(1024, 512),
    )
    star_sticker = bpy.data.objects.new("OneStarSticker", None)
    bpy.context.scene.collection.objects.link(star_sticker)
    star_sticker.parent = hero.pivots["head"]
    # Placed right on the upper forehead above his eyes so his eyes & sad mouth stay 100% visible!
    star_sticker.location = (0.0, -0.275, 0.42)
    add_sign_panel("StarStickerFace", (0, 0, 0), 0.46, 0.23, star_png, parent=star_sticker)

    return {
        "cash_stack": cash_stack,
        "trophy": trophy,
        "burger_tower": burger_tower,
        "flying_burgers": flying_burgers,
        "bag_l": bag_l,
        "bag_r": bag_r,
        "star_sticker": star_sticker,
    }


def setup_lighting_and_render(cfg):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x = int(cfg.get("width", 720))
    sc.render.resolution_y = int(cfg.get("height", 1280))
    sc.render.resolution_percentage = 100
    sc.render.fps = int(cfg.get("fps", 30))
    sc.render.image_settings.file_format = "PNG"

    # Neutral bright Roblox color grading (0.0 exposure, zero blue shadow tint!)
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0

    sc.eevee.taa_render_samples = int(cfg.get("samples", 16))
    if hasattr(sc.eevee, "use_raytracing"):
        sc.eevee.use_raytracing = False
    if hasattr(sc.eevee, "use_volumetric_shadows"):
        sc.eevee.use_volumetric_shadows = False
    if hasattr(sc.eevee, "shadow_resolution_scale"):
        sc.eevee.shadow_resolution_scale = 0.5

    # Split World Shader via Light Path: Camera sees sunny sky blue, Scene lighting gets PURE NEUTRAL WHITE!
    world = bpy.data.worlds.new("NeutralBrightWorld")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    mix = nt.nodes.new("ShaderNodeMixShader")
    lp = nt.nodes.new("ShaderNodeLightPath")
    bg_lit = nt.nodes.new("ShaderNodeBackground")
    bg_lit.inputs[0].default_value = (1.0, 0.99, 0.97, 1.0)
    bg_lit.inputs[1].default_value = 0.65
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs[0].default_value = (0.35, 0.72, 1.0, 1.0)
    bg_cam.inputs[1].default_value = 0.90
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg_lit.outputs["Background"], mix.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    # Warm crisp key sun + clean neutral front fill
    sun_data = bpy.data.lights.new("SunKey", type="SUN")
    sun_data.energy = 2.15
    sun_data.color = (1.0, 0.96, 0.90)
    sun_obj = bpy.data.objects.new("SunKey", sun_data)
    sc.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (0.68, 0.25, -0.52)

    fill_data = bpy.data.lights.new("FrontFill", type="AREA")
    fill_data.energy = 38
    fill_data.size = 5.0
    fill_data.color = (1.0, 0.99, 0.98)
    fill_obj = bpy.data.objects.new("FrontFill", fill_data)
    sc.collection.objects.link(fill_obj)
    fill_obj.location = (0.2, -3.6, 2.7)
    fill_obj.rotation_euler = (0.55, 0.0, 0.0)


def build_camera():
    sc = bpy.context.scene
    cdata = bpy.data.cameras.new("MainCam")
    cdata.clip_start = 0.05
    cdata.clip_end = 100.0
    cam = bpy.data.objects.new("MainCam", cdata)
    sc.collection.objects.link(cam)
    sc.camera = cam

    tgt = bpy.data.objects.new("CamTarget", None)
    sc.collection.objects.link(tgt)
    con = cam.constraints.new(type="TRACK_TO")
    con.target = tgt
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    return cam, cdata, tgt


def animate_episode(hero, brother, gf, world_objs, props, cam, cdata, tgt):
    # Hide all transient props at frame 1
    for obj in [props["cash_stack"], props["trophy"], props["burger_tower"], props["bag_l"], props["bag_r"], props["star_sticker"]] + props["flying_burgers"]:
        key_pose_loc_rot(obj, 1, scale=(0.001, 0.001, 0.001), interp="CONSTANT")
    key_pose_loc_rot(world_objs["door_pivot"], 1, rot=(0, 0, 0), interp="CONSTANT")
    key_pose_loc_rot(world_objs["rug_lip"], 1, loc=(0.75, 0.85, 0.03), rot=(0, math.pi / 2, 0), interp="CONSTANT")

    # ---------- 14 AUDIO-SYNCED SCENES (ZERO HEAD WIGGLE, 3/4 FRONT ANGLES) ----------

    # S01 (0.00 - 1.22s): "While I went grocery shopping," — Hero exits through living room door on right
    key_pose_loc_rot(world_objs["door_pivot"], sec(0.0), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(1.05), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(1.22), rot=(0, 0, 0), interp="BEZIER")
    hero.walk(sec(0.0), sec(1.10), (2.55, -0.35, 0.0), (4.65, -0.35, 0.0), rot_z=math.pi / 2)
    hero.place(sec(1.20), (6.5, -0.35, 0.0), rot_z=math.pi / 2)
    brother.place(sec(0.0), (0.35, 0.35, 0.0), rot_z=-0.25)
    brother.pose(sec(0.0), "flex", snap=False)
    gf.place(sec(0.0), (6.5, -2.5, 0.0), rot_z=0.0)
    gf.pose(sec(0.0), "idle", snap=False)

    # S02 (1.22 - 4.18s): "...my brother turned our living room into a fake five-star restaurant and invited my girlfriend as a VIP."
    brother.place(sec(1.22), (-0.15, 0.25, 0.0), rot_z=-0.35)
    brother.pose(sec(1.25), "explain", head_yaw=-0.12)
    gf.walk(sec(1.25), sec(2.85), (-0.45, -2.45, 0.0), (-1.95, -0.25, 0.0), rot_z=-0.55)
    gf.place(sec(2.90), (-1.95, -0.25, 0.0), rot_z=-0.65)
    gf.pose(sec(2.92), "idle", head_yaw=0.15)

    # S03 (4.18 - 8.46s): "He charged her five thousand dollars" — Brother holds thick $5,000 cash stack out to GF
    brother.place(sec(4.18), (-0.30, 0.15, 0.0), rot_z=-0.75)
    gf.place(sec(4.18), (-1.95, -0.15, 0.0), rot_z=-0.55)
    brother.pose(sec(4.22), "hold_r", head_yaw=-0.15)
    gf.pose(sec(4.22), "crossed", head_yaw=0.18)
    pop_visible(props["cash_stack"], sec(4.25), frame_off=sec(8.46), target_scale=(1, 1, 1))

    # S04 (8.46 - 10.68s): "and served tap water in a gold trophy," — Brother carries shiny gold trophy with blue tap water to table
    brother.place(sec(8.46), (-0.25, 0.25, 0.0), rot_z=-0.80)
    brother.pose(sec(8.50), "hold_both", head_yaw=-0.10)
    pop_visible(props["trophy"], sec(8.50), target_scale=(1, 1, 1))
    key_pose_loc_rot(props["trophy"], sec(8.50), loc=(-0.62, 0.22, 1.02), rot=(0, 0, 0), interp="BEZIER")
    key_pose_loc_rot(props["trophy"], sec(10.30), loc=(-1.08, 0.25, 0.90), rot=(0, 0, 0), interp="BEZIER")

    # S05 (10.68 - 12.26s): "calling it diamond soup!" — Trophy sits on VIP table while Brother gestures proudly & GF looks confused
    brother.place(sec(10.68), (-0.20, 0.25, 0.0), rot_z=-0.65)
    brother.pose(sec(10.72), "explain", head_yaw=-0.12)
    gf.pose(sec(10.72), "idle", head_yaw=0.15)

    # S06 (12.26 - 14.65s): "Then he tried carrying a giant tower of thirty burgers," — Brother walks from kitchen carrying 30-burger tower!
    pop_visible(props["burger_tower"], sec(12.30), frame_off=sec(15.35), target_scale=(1, 1, 1))
    brother.walk(sec(12.26), sec(14.55), (1.45, 2.25, 0.0), (0.85, 0.85, 0.0), rot_z=0.35)
    brother.pose(sec(12.30), "carry_high", head_yaw=-0.10)
    # Keep tower riding right in Brother's hands as he walks!
    for f in range(sec(12.26), sec(14.60), 4):
        t = (f - sec(12.26)) / max(1, sec(14.55) - sec(12.26))
        bx = 1.45 + (0.85 - 1.45) * t - 0.14
        by = 2.25 + (0.85 - 2.25) * t - 0.42
        key_pose_loc_rot(props["burger_tower"], f, loc=(bx, by, 1.05), rot=(0, 0, 0.35), interp="LINEAR")

    # S07 (14.65 - 16.30s): "tripped on the rug," — Brother's foot catches the red rug lip and pitches forward!
    key_pose_loc_rot(world_objs["rug_lip"], sec(14.65), loc=(0.75, 0.85, 0.03), rot=(0, math.pi / 2, 0), interp="BEZIER")
    key_pose_loc_rot(world_objs["rug_lip"], sec(15.05), loc=(0.65, 0.55, 0.16), rot=(0.35, math.pi / 2, 0.25), interp="BEZIER")
    brother.place(sec(14.65), (0.85, 0.85, 0.0), rot_z=-0.65, lean_x=0.05)
    brother.place(sec(15.25), (0.45, 0.55, 0.05), rot_z=-0.75, lean_x=0.58, interp="BEZIER")
    brother.place(sec(16.10), (0.25, 0.45, 0.0), rot_z=-0.75, lean_x=0.68, interp="BEZIER")
    brother.pose(sec(14.70), "panic", head_yaw=0.0)
    # Tower tilts & breaks apart at 15.30s!
    key_pose_loc_rot(props["burger_tower"], sec(14.65), loc=(0.68, 0.45, 1.05), rot=(0, 0, -0.65), interp="BEZIER")
    key_pose_loc_rot(props["burger_tower"], sec(15.32), loc=(0.15, 0.35, 1.25), rot=(0.55, -0.45, -0.65), interp="BEZIER")

    # S08 (16.30 - 19.20s): "and launched every single one straight onto her lap!" — 30 burgers fly across room & pile on GF's lap/table!
    gf.place(sec(16.30), (-1.95, -0.15, 0.0), rot_z=-0.55)
    gf.pose(sec(16.35), "panic", head_yaw=0.15)
    rng_b = random.Random(42)
    for i, fb in enumerate(props["flying_burgers"]):
        f_launch = sec(15.35) + (i % 6)
        f_land = sec(16.55) + (i % 8)
        pop_visible(fb, f_launch, target_scale=(1, 1, 1))
        sx = 0.10 + rng_b.uniform(-0.18, 0.18)
        sy = 0.35 + rng_b.uniform(-0.18, 0.18)
        sz = 1.25 + (i % 10) * 0.09
        # Target: piled high onto GF's lap (-1.85, -0.15, 0.65..1.25) & VIP table edge
        lx = -1.78 + rng_b.uniform(-0.32, 0.35)
        ly = -0.15 + rng_b.uniform(-0.28, 0.32)
        lz = 0.66 + (i // 6) * 0.10
        mx = (sx + lx) * 0.5
        my = (sy + ly) * 0.5
        mz = max(sz, lz) + 0.55 + (i % 4) * 0.12
        key_pose_loc_rot(fb, f_launch, loc=(sx, sy, sz), rot=(0, 0, 0), interp="BEZIER")
        key_pose_loc_rot(fb, (f_launch + f_land) // 2, loc=(mx, my, mz), rot=(rng_b.uniform(-2, 2), rng_b.uniform(-2, 2), rng_b.uniform(-2, 2)), interp="BEZIER")
        key_pose_loc_rot(fb, f_land, loc=(lx, ly, lz), rot=(rng_b.uniform(-0.25, 0.25), rng_b.uniform(-0.25, 0.25), rng_b.uniform(0, 6.28)), interp="BEZIER")

    # S09 (19.20 - 21.08s): "Right when I walked in holding groceries," — Door opens, Hero walks in holding 2 grocery bags!
    key_pose_loc_rot(world_objs["door_pivot"], sec(19.20), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(20.75), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(21.05), rot=(0, 0, 0), interp="BEZIER")
    hero.walk(sec(19.20), sec(20.85), (3.85, -0.35, 0.0), (1.75, -0.35, 0.0), rot_z=math.pi / 2)
    hero.place(sec(20.90), (1.75, -0.35, 0.0), rot_z=0.55)
    hero.pose(sec(19.25), "hold_both", head_yaw=0.15)
    pop_visible(props["bag_l"], sec(19.25), frame_off=sec(23.80), target_scale=(1, 1, 1))
    pop_visible(props["bag_r"], sec(19.25), frame_off=sec(23.80), target_scale=(1, 1, 1))
    # Brother stands up quickly at (0.35, 0.15)
    brother.place(sec(19.20), (0.35, 0.15, 0.0), rot_z=-0.55, lean_x=0.0)
    brother.pose(sec(19.25), "idle", head_yaw=-0.10)

    # S10 (21.08 - 23.80s): "my brother yelled, 'Hero cooked it!'" — Brother points right at Hero while GF glares from left!
    brother.place(sec(21.08), (0.25, -0.15, 0.0), rot_z=-1.35)  # Pointing right toward Hero at (1.75, -0.35)!
    hero.place(sec(21.08), (1.75, -0.35, 0.0), rot_z=0.45)
    gf.place(sec(21.08), (-1.65, -0.25, 0.0), rot_z=-0.55)
    brother.pose(sec(21.12), "point", head_yaw=0.0)
    hero.pose(sec(21.12), "hold_both", head_yaw=0.15)
    gf.pose(sec(21.12), "crossed", head_yaw=-0.15)

    # S11 (23.80 - 26.58s): "My girlfriend slapped a giant one-star sticker on my forehead" — GF marches up & slaps 1 STAR sticker onto Hero's forehead!
    gf.walk(sec(23.80), sec(25.10), (-1.45, -0.35, 0.0), (0.72, -0.35, 0.0), rot_z=-math.pi / 2)
    gf.place(sec(25.15), (0.72, -0.35, 0.0), rot_z=-1.35)
    gf.pose(sec(25.18), "slap", head_yaw=0.0)
    hero.place(sec(23.80), (1.65, -0.35, 0.0), rot_z=0.45)
    hero.pose(sec(25.18), "panic", head_yaw=0.10)
    brother.place(sec(23.80), (-0.45, 0.65, 0.0), rot_z=-0.45)
    brother.pose(sec(25.18), "flex", head_yaw=-0.10)
    pop_visible(props["star_sticker"], sec(25.25), target_scale=(1, 1, 1))

    # S12 (26.58 - 27.60s): "and walked out." — GF storms out through the front door on the right!
    key_pose_loc_rot(world_objs["door_pivot"], sec(26.58), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(27.50), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(27.70), rot=(0, 0, 0), interp="BEZIER")
    gf.walk(sec(26.58), sec(27.55), (1.85, -0.35, 0.0), (4.45, -0.35, 0.0), rot_z=-math.pi / 2)
    gf.place(sec(27.62), (6.5, -0.35, 0.0), rot_z=-math.pi / 2)
    hero.place(sec(26.58), (1.15, -0.35, 0.0), rot_z=0.0)
    hero.pose(sec(26.62), "sad" if False else "idle", head_yaw=0.0)

    # S13 & S14 (27.60 - 29.27s): "Comment what you'd do!" — Sad Hero with giant 1 STAR sticker on forehead shrugging in messy burger-covered restaurant!
    hero.place(sec(27.60), (0.35, -0.35, 0.0), rot_z=0.0)
    hero.pose(sec(27.65), "shrug", head_yaw=0.0)
    brother.place(sec(27.60), (-0.75, 0.55, 0.0), rot_z=-0.35)
    brother.pose(sec(27.65), "flex", head_yaw=0.0)

    # ---------- NON-STOP XENOST FACE SWAPS ----------
    hero.set_faces([
        (sec(0.0), "smile"),
        (sec(19.20), "smile"),
        (sec(21.08), "shocked"),
        (sec(25.18), "shocked"),
        (sec(26.58), "sad"),
        (sec(27.60), "disbelief"),
    ])
    brother.set_faces([
        (sec(0.0), "smirk"),
        (sec(4.18), "evil"),
        (sec(10.68), "laugh"),
        (sec(12.26), "smile"),
        (sec(14.65), "shocked"),
        (sec(16.30), "nervous"),
        (sec(21.08), "angry"),
        (sec(25.18), "laugh"),
    ])
    gf.set_faces([
        (sec(0.0), "smile"),
        (sec(4.18), "surprised"),
        (sec(10.68), "disbelief"),
        (sec(16.30), "shocked"),
        (sec(21.08), "angry"),
        (sec(25.18), "angry"),
    ])

    # ---------- 14 CLEAN 3/4 FRONT CAMERA SHOTS ----------
    # (s0, s1, cam0, cam1, tgt0, tgt1, lens0, lens1, shake)
    shots = [
        (0.00,  1.22,  (1.85, -3.55, 1.48), (2.05, -3.25, 1.48), (2.75, -0.35, 1.05), (3.15, -0.35, 1.05), 26, 28, 0.0),   # S01 Hero leaves through door
        (1.22,  4.18,  (-0.55, -4.45, 1.52),(-0.65, -4.05, 1.50),(-0.95, 0.15, 1.05), (-1.05, 0.15, 1.05), 24, 26, 0.0),   # S02 Fake 5-star restaurant + VIP GF
        (4.18,  8.46,  (-1.05, -3.55, 1.42),(-1.05, -3.15, 1.42),(-1.10, 0.05, 1.12), (-1.10, 0.05, 1.12), 28, 31, 0.0),   # S03 Brother charges $5,000 cash
        (8.46,  10.68, (-0.75, -3.35, 1.42),(-0.80, -3.00, 1.42),(-0.75, 0.25, 1.08), (-0.80, 0.25, 1.08), 28, 31, 0.0),   # S04 Gold trophy with tap water
        (10.68, 12.26, (-1.05, -3.25, 1.40),(-1.10, -2.90, 1.40),(-1.10, 0.20, 1.05), (-1.10, 0.20, 1.05), 30, 33, 0.0),   # S05 "Diamond soup" on VIP table
        (12.26, 14.65, (0.95, -3.55, 1.52), (0.85, -3.15, 1.50), (1.05, 1.25, 1.15),  (0.95, 1.05, 1.15),  26, 28, 0.0),   # S06 Carrying 30-burger tower
        (14.65, 16.30, (0.45, -3.45, 1.45), (0.35, -3.10, 1.42), (0.55, 0.60, 0.85),  (0.50, 0.55, 0.85),  26, 28, 0.08),  # S07 Tripping on the red rug!
        (16.30, 19.20, (-0.85, -4.35, 1.52),(-0.95, -3.95, 1.50),(-1.25, 0.05, 0.98), (-1.30, 0.05, 0.98), 24, 26, 0.10),  # S08 30 burgers launched onto GF's lap!
        (19.20, 21.08, (1.85, -3.55, 1.45), (1.75, -3.15, 1.45), (2.25, -0.35, 1.08), (1.95, -0.35, 1.08), 27, 29, 0.0),   # S09 Hero walks in with groceries
        (21.08, 23.80, (0.15, -4.85, 1.48), (0.15, -4.45, 1.46), (0.15, -0.25, 1.05), (0.15, -0.25, 1.05), 24, 26, 0.03),  # S10 Brother yells "Hero cooked it!"
        (23.80, 26.58, (1.15, -3.35, 1.42), (1.15, -2.95, 1.42), (1.18, -0.35, 1.12), (1.18, -0.35, 1.12), 28, 31, 0.0),   # S11 GF slaps 1 STAR sticker on Hero!
        (26.58, 27.60, (2.15, -3.65, 1.45), (2.30, -3.30, 1.45), (2.55, -0.35, 1.08), (2.85, -0.35, 1.08), 26, 28, 0.0),   # S12 GF storms out front door
        (27.60, 28.45, (-0.15, -4.25, 1.45),(-0.15, -3.90, 1.45),(-0.35, 0.05, 1.02), (-0.35, 0.05, 1.02), 25, 27, 0.0),   # S13 Hero + 1 STAR sticker + burger mess
        (28.45, 29.27, (0.35, -3.05, 1.42), (0.35, -2.75, 1.42), (0.35, -0.35, 1.15), (0.35, -0.35, 1.18), 30, 33, 0.0),   # S14 Hero shrugging CTA with 1 STAR sticker
    ]

    for s0, s1, c0, c1, t0, t1, l0, l1, shake in shots:
        f0 = sec(s0)
        f1 = max(f0 + 1, sec(s1) - 1)
        key_pose_loc_rot(cam, f0, loc=c0, interp="LINEAR")
        key_pose_loc_rot(cam, f1, loc=c1, interp="CONSTANT")
        key_pose_loc_rot(tgt, f0, loc=t0, interp="LINEAR")
        key_pose_loc_rot(tgt, f1, loc=t1, interp="CONSTANT")
        cdata.lens = l0
        cdata.keyframe_insert(data_path="lens", frame=f0)
        cdata.lens = l1
        cdata.keyframe_insert(data_path="lens", frame=f1)
        if shake > 0.0:
            for f in range(f0 + 2, f1, 2):
                u = (f - f0) / max(1, f1 - f0)
                tx = t0[0] + (t1[0] - t0[0]) * u + math.sin(f * 3.7) * shake
                ty = t0[1] + (t1[1] - t0[1]) * u
                tz = t0[2] + (t1[2] - t0[2]) * u + math.cos(f * 4.3) * shake
                key_pose_loc_rot(tgt, f, loc=(tx, ty, tz), interp="LINEAR")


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
    world_objs = build_fake_restaurant_living_room()

    hero = ActorRig("Hero", build_hero_red(), target_height=1.85)
    brother = ActorRig("Brother", build_hero_brother(location=(0, 0, 0), rot_z=0.0, default_face="smirk", name="HeroBrother"), target_height=1.90)
    gf = ActorRig("GF", build_hero_gf(location=(0, 0, 0), rot_z=0.0, default_face="smile", name="HeroGF"), target_height=1.78)
    # Keep GF's blonde hair shifted 0.15 units behind her front face (-Y) so her eyes & face decals are 100% uncovered!
    bpy.context.view_layer.update()
    face_objs = set()
    for fv in gf.face_map.values():
        if isinstance(fv, (list, tuple)):
            face_objs.update(fv)
        elif fv is not None:
            face_objs.add(fv)
    hair_keywords = ("hair", "bang", "strand", "lock", "wig", "fringe", "ponytail", "curl")
    back_world = Vector((0.0, 0.15, 0.0))
    for obj in walk_descendants(gf.root):
        if obj.type != "MESH" or obj in face_objs:
            continue
        nm = obj.name.lower()
        is_hair = any(k in nm for k in hair_keywords)
        if not is_hair:
            for slot in obj.material_slots:
                if slot.material and any(k in slot.material.name.lower() for k in ("hair", "blonde", "blond")):
                    is_hair = True
                    break
        if is_hair:
            if obj.parent:
                delta_local = obj.parent.matrix_world.inverted().to_3x3() @ back_world
            else:
                delta_local = back_world
            obj.location = (obj.location.x + delta_local.x, obj.location.y + delta_local.y, obj.location.z + delta_local.z)
    bpy.context.view_layer.update()

    props = build_props(hero, brother, gf)
    cam, cdata, tgt = build_camera()
    animate_episode(hero, brother, gf, world_objs, props, cam, cdata, tgt)

    sc = bpy.context.scene
    sc.frame_start = 1
    sc.frame_end = int(cfg.get("frames", 878))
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
