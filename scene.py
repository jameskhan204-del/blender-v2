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


def render_star_badge_png(filename, size=(1024, 512)):
    path = os.path.join(TEX_DIR, filename)
    img = Image.new("RGB", size, (255, 224, 24))
    d = ImageDraw.Draw(img)
    W, H = size
    d.rectangle([10, 10, W - 10, H - 10], outline=(215, 24, 24), width=26)
    # Draw bold red 5-point star on left
    cx, cy, r_out, r_in = 175, H // 2, 118, 48
    pts = []
    for k in range(10):
        ang = -math.pi / 2 + k * (math.pi / 5)
        r = r_out if k % 2 == 0 else r_in
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    d.polygon(pts, fill=(220, 24, 24), outline=(25, 20, 20))
    font = load_font(175)
    txt = "1 STAR"
    bbox = d.textbbox((0, 0), txt, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = 315 + (W - 350 - tw) // 2
    ty = (H - th) // 2 - 14
    d.text((tx + 6, ty + 6), txt, font=font, fill=(170, 130, 0))
    d.text((tx, ty), txt, font=font, fill=(20, 18, 22))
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
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, -0.018, 0), rotation=(math.pi / 2, 0, 0))
    pl = bpy.context.active_object
    pl.name = name + "_Face"
    pl.scale = (width, height, 1.0)
    pl.data.materials.append(make_image_mat(name + "_Mat", img_path))
    pl.parent = root
    if backing_mat:
        add_box(name + "_Back", (0, 0.018, 0), (width + 0.05, 0.04, height + 0.05), backing_mat, parent=root)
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
            # Natural relaxed standing (NEVER stiff 45-degree A-pose!)
            "idle":         {"l_arm": (0.0, -0.04, 0.0),    "r_arm": (0.0, 0.04, 0.0),     "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "point":        {"l_arm": (-1.45, -0.06, 0.0),  "r_arm": (0.06, 0.04, 0.0),    "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "point_r":      {"l_arm": (0.06, -0.04, 0.0),   "r_arm": (-1.45, 0.06, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "hold_l":       {"l_arm": (-1.28, -0.06, 0.0),  "r_arm": (0.04, 0.04, 0.0),    "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "hold_r":       {"l_arm": (0.04, -0.04, 0.0),   "r_arm": (-1.28, 0.06, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "hold_bags":    {"l_arm": (-0.38, -0.14, 0.0),  "r_arm": (-0.38, 0.14, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "hold_both":    {"l_arm": (-1.30, 0.16, 0.0),   "r_arm": (-1.30, -0.16, 0.0),  "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "carry_tower":  {"l_arm": (-1.42, 0.22, 0.0),   "r_arm": (-1.42, -0.22, 0.0),  "l_leg": (0.08, 0, 0),    "r_leg": (-0.08, 0, 0)},
            "gesture_one":  {"l_arm": (-1.32, -0.22, 0.0),  "r_arm": (-0.15, 0.08, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "panic":        {"l_arm": (-2.05, -0.52, 0.0),  "r_arm": (-2.05, 0.52, 0.0),   "l_leg": (0.08, 0, 0),    "r_leg": (-0.08, 0, 0)},
            # 25-degree outward shrug at waist/chest level so white sleeves NEVER clip Hero's head!
            "shrug_wide":   {"l_arm": (-0.42, -0.44, 0.0),  "r_arm": (-0.42, 0.44, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "explain":      {"l_arm": (-1.05, -0.28, 0.0),  "r_arm": (-1.05, 0.28, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "slap":         {"l_arm": (-0.55, 0.18, 0.0),   "r_arm": (-1.62, 0.04, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            # Seated GF poses: hips bent 90 degrees (-1.52 rad) so legs extend straight forward forming a clear lap!
            "sit_idle":     {"l_arm": (-0.65, 0.10, 0.0),   "r_arm": (-0.65, -0.10, 0.0),  "l_leg": (-1.52, 0.04, 0), "r_leg": (-1.52, -0.04, 0)},
            "sit_pay":      {"l_arm": (-0.55, 0.10, 0.0),   "r_arm": (-1.35, -0.05, 0.0),  "l_leg": (-1.52, 0.04, 0), "r_leg": (-1.52, -0.04, 0)},
            "sit_confused": {"l_arm": (-0.85, -0.25, 0.0),  "r_arm": (-0.85, 0.25, 0.0),   "l_leg": (-1.52, 0.04, 0), "r_leg": (-1.52, -0.04, 0)},
            "sit_angry":    {"l_arm": (-2.10, -0.42, 0.0),  "r_arm": (-2.10, 0.42, 0.0),   "l_leg": (-1.52, 0.04, 0), "r_leg": (-1.52, -0.04, 0)},
        }
        p = presets.get(style, presets["idle"])
        for k in ("l_arm", "r_arm", "l_leg", "r_leg"):
            pv = self.pivots.get(k)
            if pv:
                key_pose_loc_rot(pv, frame, rot=p[k], interp="BEZIER")

        # Head stays 100% locked still (only deliberate Z yaw, zero X/Y pitch, zero wobble!)
        hp = self.pivots.get("head")
        if hp:
            key_pose_loc_rot(hp, frame, rot=(0.0, 0.0, head_yaw), interp="BEZIER")

    def walk(self, f0, f1, p0, p1, rot_z, keep_arms=False):
        steps = max(2, (f1 - f0) // 6)
        for i in range(steps + 1):
            t = i / steps
            f = int(round(f0 + t * (f1 - f0)))
            x = p0[0] + (p1[0] - p0[0]) * t
            y = p0[1] + (p1[1] - p0[1]) * t
            bob = (abs(math.sin(i * math.pi * 0.5)) * 0.022) if (0 < i < steps) else 0.0
            self.place(f, (x, y, bob), rot_z=rot_z, lean_x=0.04, interp="LINEAR")
            sw = 0.48 * (1 if i % 2 == 0 else -1) if i < steps else 0.0
            pairs = (("l_leg", 1), ("r_leg", -1)) if keep_arms else (("l_leg", 1), ("r_leg", -1), ("l_arm", -0.60), ("r_arm", 0.60))
            for k, sign in pairs:
                pv = self.pivots.get(k)
                if pv:
                    key_pose_loc_rot(pv, f, rot=(sw * sign, 0.0, 0.0), interp="BEZIER")


def build_fake_restaurant_living_room():
    m_floor = make_mat("HardwoodFloor", (0.46, 0.27, 0.13), rough=0.32)
    m_plank = make_mat("FloorGroove", (0.28, 0.15, 0.07), rough=0.55)
    m_wall = make_mat("CreamWall", (0.94, 0.88, 0.76), rough=0.55)
    m_wainscot = make_mat("WainscotWood", (0.34, 0.18, 0.09), rough=0.40)
    m_trim = make_mat("CrownWhite", (0.97, 0.97, 0.98), rough=0.35)
    m_burgundy = make_mat("RoyalBurgundy", (0.58, 0.06, 0.12), rough=0.65)
    m_gold = make_mat("BrightGold", (0.96, 0.76, 0.16), rough=0.18, metallic=0.88)
    m_cloth = make_mat("WhiteTablecloth", (0.98, 0.98, 0.99), rough=0.45)
    m_white_chair = make_mat("WhiteDiningChair", (0.96, 0.96, 0.98), rough=0.32)
    m_velvet = make_mat("RedVelvet", (0.76, 0.08, 0.14), rough=0.55)
    m_door = make_mat("FrontDoorWood", (0.42, 0.20, 0.09), rough=0.35)
    m_win_sky = make_mat("SunnyWindowSky", (0.45, 0.80, 1.0), rough=0.10, emit=0.85)
    m_win_tree = make_mat("SunnyWindowTree", (0.18, 0.64, 0.22), rough=0.45, emit=0.35)
    m_counter = make_mat("KitchenCounter", (0.24, 0.26, 0.30), rough=0.30)
    m_marble = make_mat("MarbleTop", (0.92, 0.93, 0.95), rough=0.18)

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

    # 3. Large Sunny Living Room Window on Left-Back Wall
    add_box("WinFrame", (-2.45, 3.81, 2.35), (1.75, 0.10, 1.55), m_trim)
    add_box("WinGlass", (-2.45, 3.82, 2.35), (1.55, 0.04, 1.35), m_win_sky)
    add_sphere("WinTree", (-2.45, 3.81, 1.95), 0.45, m_win_tree, scale=(1.5, 0.1, 0.7))
    add_box("WinMullionV", (-2.45, 3.78, 2.35), (0.06, 0.06, 1.38), m_trim)
    add_box("WinMullionH", (-2.45, 3.78, 2.35), (1.58, 0.06, 0.06), m_trim)
    add_box("CurtainL", (-3.38, 3.74, 2.35), (0.32, 0.14, 1.72), m_burgundy)
    add_box("CurtainR", (-1.52, 3.74, 2.35), (0.32, 0.14, 1.72), m_burgundy)

    # 4. Kitchen Counter on Right-Back
    add_box("KitchenBase", (1.95, 3.25, 0.50), (2.20, 0.85, 1.00), m_counter)
    add_box("KitchenTop", (1.95, 3.25, 1.03), (2.32, 0.95, 0.08), m_marble)

    # 5. Gold-Framed "LE BROTHER 5-STAR VIP" Banner on Back Wall
    banner_png = render_sign_png(
        "fake_restaurant_banner.png",
        [("LE BROTHER", 110), ("5-STAR VIP", 132)],
        bg=(110, 12, 24),
        border=(245, 195, 42),
        colors=[(255, 225, 95), (255, 255, 255)],
        size=(1024, 620),
    )
    add_sign_panel("RestaurantBanner", (-0.15, 3.76, 2.65), 1.95, 1.15, banner_png, backing_mat=m_gold)

    # 6. Front Door on Right Wall (x = 4.18, y = -0.35) with dark outdoor recess
    m_exterior = make_mat("ExteriorLight", (0.55, 0.78, 0.96), rough=0.8, emit=0.55)
    add_box("EntryJambL", (4.18, -0.92, 1.35), (0.16, 0.12, 2.70), m_trim)
    add_box("EntryJambR", (4.18, 0.22, 1.35), (0.16, 0.12, 2.70), m_trim)
    add_box("EntryHeader", (4.18, -0.35, 2.66), (0.16, 1.26, 0.14), m_trim)
    add_box("EntryOutside", (4.26, -0.35, 1.32), (0.04, 1.00, 2.58), m_exterior)
    door_pivot = bpy.data.objects.new("LivingDoorPivot", None)
    bpy.context.scene.collection.objects.link(door_pivot)
    door_pivot.location = (4.16, 0.16, 0.0)
    add_box("LivingDoorMesh", (0.0, -0.50, 1.30), (0.08, 0.98, 2.58), m_door, parent=door_pivot)
    add_sphere("LivingDoorKnob", (-0.07, -0.86, 1.15), 0.055, m_gold, parent=door_pivot)

    # 7. Ornate Red & Gold Rug in Center-Right aisle (x = 0.75, y = 0.15) that Brother TRIPS on!
    rug = bpy.data.objects.new("TripRugRoot", None)
    bpy.context.scene.collection.objects.link(rug)
    rug.location = (0.75, 0.15, 0.008)
    add_box("RugBorder", (0, 0, 0), (1.75, 2.35, 0.016), m_gold, parent=rug)
    add_box("RugCenter", (0, 0, 0.004), (1.52, 2.10, 0.018), m_burgundy, parent=rug)
    # Rolled trip-lip on the left-center edge of the rug (x = 0.35) where Brother's foot catches walking LEFT!
    rug_lip = add_cyl("RugTripLip", (0.25, 0.15, 0.03), 0.035, 1.85, m_burgundy, rot=(math.pi / 2, 0, 0), verts=20)

    # 8. VIP Round Dining Table (x = -1.25, y = 0.25) — COMPLETELY CLEAN TOP (NO pre-spawned gold cup/candle!)
    table = bpy.data.objects.new("VipTableRoot", None)
    bpy.context.scene.collection.objects.link(table)
    table.location = (-1.25, 0.25, 0.0)
    add_cyl("TablePedestal", (0, 0, 0.42), 0.10, 0.84, m_gold, parent=table)
    add_cyl("TableBase", (0, 0, 0.03), 0.42, 0.06, m_gold, parent=table)
    add_cyl("TableTop", (0, 0, 0.86), 0.68, 0.08, m_cloth, verts=36, parent=table)
    add_cyl("TableClothSkirt", (0, 0, 0.64), 0.67, 0.42, m_cloth, verts=36, parent=table)
    add_cyl("TableGoldTrim", (0, 0, 0.83), 0.69, 0.03, m_gold, verts=36, parent=table)
    add_cyl("DinnerPlate", (-0.34, 0.0, 0.91), 0.18, 0.022, m_trim, parent=table)

    # 9. Crisp WHITE Dining Chair on the LEFT side of the round table (x = -2.42, y = 0.25) so GF sits with a clear lap!
    add_box("WhiteChairSeat", (-2.42, 0.25, 0.45), (0.58, 0.58, 0.09), m_white_chair)
    add_box("WhiteChairBack", (-2.68, 0.25, 0.94), (0.09, 0.58, 0.92), m_white_chair)
    add_box("WhiteChairRail", (-2.68, 0.25, 1.40), (0.11, 0.62, 0.08), m_gold)
    for lx, ly in ((-2.64, 0.01), (-2.64, 0.49), (-2.18, 0.01), (-2.18, 0.49)):
        add_cyl(f"ChairLeg_{lx}_{ly}", (lx, ly, 0.22), 0.032, 0.44, m_white_chair)

    # 10. Gold Stanchion Posts + Red Velvet VIP Rope placed cleanly BEHIND the VIP table (NEVER clips GF or blocks camera!)
    for si, (sx, sy) in enumerate([(-3.25, 1.85), (-0.85, 2.25)]):
        add_cyl(f"StanchionBase_{si}", (sx, sy, 0.03), 0.18, 0.06, m_gold)
        add_cyl(f"StanchionPost_{si}", (sx, sy, 0.52), 0.035, 0.96, m_gold)
        add_sphere(f"StanchionBall_{si}", (sx, sy, 1.02), 0.065, m_gold)
    add_cyl("VelvetRopeBack", (-2.05, 2.05, 0.84), 0.028, 2.45, m_velvet, rot=(0, math.pi / 2, 0.16))

    return {"door_pivot": door_pivot, "rug_lip": rug_lip, "table": table}


def build_props(hero, brother, gf):
    m_gold = make_mat("TrophyGold", (1.0, 0.80, 0.12), rough=0.12, metallic=0.92)
    m_water = make_mat("TapWaterBlue", (0.18, 0.72, 1.0), rough=0.05, emit=0.55)
    m_cash = make_mat("DollarGreen", (0.12, 0.68, 0.20), rough=0.45)
    m_bun = make_mat("BurgerBun", (0.86, 0.54, 0.20), rough=0.45)
    m_patty = make_mat("BurgerPatty", (0.30, 0.14, 0.07), rough=0.65)
    m_cheese = make_mat("BurgerCheese", (1.0, 0.80, 0.10), rough=0.35)
    m_lettuce = make_mat("BurgerLettuce", (0.16, 0.72, 0.20), rough=0.50)
    m_silver = make_mat("PlatterSilver", (0.86, 0.88, 0.92), rough=0.18, metallic=0.90)
    m_bag = make_mat("GroceryKraft", (0.74, 0.52, 0.28), rough=0.65)
    m_carrot = make_mat("GroceryCarrot", (0.98, 0.44, 0.08), rough=0.45)
    m_milk = make_mat("GroceryMilk", (0.96, 0.97, 1.0), rough=0.25)
    m_apple = make_mat("GroceryApple", (0.88, 0.10, 0.12), rough=0.25)
    m_white_paper = make_mat("BillPaperWhite", (0.98, 0.98, 0.99), rough=0.40)

    # 1. Empty Brown Paper Bag held by Hero walking OUT in S01
    empty_bag = bpy.data.objects.new("EmptyGroceryBag", None)
    bpy.context.scene.collection.objects.link(empty_bag)
    empty_bag.parent = hero.hand_sockets["r_arm"]
    empty_bag.location = (0.0, -0.05, -0.14)
    add_box("EmptyBagMesh", (0, 0, 0), (0.28, 0.18, 0.36), m_bag, parent=empty_bag)

    # 2. Readable White "VIP BILL: $5,000" Sign held in front of GF in S03-S04
    bill_png = render_sign_png(
        "vip_bill_5000.png",
        [("VIP BILL:", 128), ("$5,000", 185)],
        bg=(255, 255, 255),
        border=(24, 24, 28),
        colors=[(20, 20, 24), (16, 145, 38)],
        size=(1024, 620),
    )
    vip_bill = bpy.data.objects.new("VipBillRoot", None)
    bpy.context.scene.collection.objects.link(vip_bill)
    # Placed right in front of Brother's hands facing the camera cleanly in S03 & S04
    vip_bill.location = (-0.70, -0.08, 1.32)
    vip_bill.rotation_euler = (0.0, 0.0, 0.08)
    add_sign_panel("VipBillPanel", (0, 0, 0), 0.72, 0.44, bill_png, parent=vip_bill, backing_mat=m_white_paper)

    # 3. Green Stack of Cash handed by seated GF to Brother in S03-S04!
    cash_stack = bpy.data.objects.new("CashStackRoot", None)
    bpy.context.scene.collection.objects.link(cash_stack)
    cash_stack.parent = gf.hand_sockets["r_arm"]
    cash_stack.location = (0.0, -0.08, 0.02)
    add_box("CashBills", (0, 0, 0), (0.30, 0.18, 0.13), m_cash, parent=cash_stack)
    add_box("CashBand", (0, 0, 0), (0.07, 0.19, 0.14), m_gold, parent=cash_stack)

    # 4. ONLY ONE Large Shiny Gold Trophy filled with Blue Water on the center of the table (S05-S14)!
    trophy = bpy.data.objects.new("GoldTrophyRoot", None)
    bpy.context.scene.collection.objects.link(trophy)
    trophy.location = (-1.25, 0.25, 0.90)
    add_cyl("TrophyBase", (0, 0, 0.05), 0.17, 0.10, m_gold, parent=trophy)
    add_cyl("TrophyStem", (0, 0, 0.20), 0.055, 0.22, m_gold, parent=trophy)
    add_cyl("TrophyCup", (0, 0, 0.44), 0.22, 0.32, m_gold, parent=trophy)
    add_cyl("TrophyHandleL", (-0.23, 0, 0.44), 0.028, 0.22, m_gold, rot=(0, 0.35, 0), parent=trophy)
    add_cyl("TrophyHandleR", (0.23, 0, 0.44), 0.028, 0.22, m_gold, rot=(0, -0.35, 0), parent=trophy)
    add_cyl("TrophyWater", (0, 0, 0.59), 0.20, 0.05, m_water, parent=trophy)

    # 5. Giant Tower of 30 Burgers on a Silver Platter (Brother carries it LEFT toward table in S07!)
    burger_tower = bpy.data.objects.new("BurgerTowerRoot", None)
    bpy.context.scene.collection.objects.link(burger_tower)
    add_cyl("SilverPlatter", (0, 0, 0.02), 0.40, 0.04, m_silver, verts=32, parent=burger_tower)

    def make_single_burger(name, loc, parent=None, scale_val=1.0):
        b = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(b)
        b.location = loc
        b.scale = (scale_val, scale_val, scale_val)
        if parent:
            b.parent = parent
        add_cyl(name + "_Bot", (0, 0, 0.02), 0.125, 0.035, m_bun, verts=18, parent=b)
        add_cyl(name + "_Pat", (0, 0, 0.045), 0.13, 0.03, m_patty, verts=18, parent=b)
        add_box(name + "_Chz", (0, 0, 0.065), (0.20, 0.20, 0.015), m_cheese, rot=(0, 0, 0.4), parent=b)
        add_cyl(name + "_Let", (0, 0, 0.078), 0.135, 0.016, m_lettuce, verts=14, parent=b)
        add_sphere(name + "_Top", (0, 0, 0.09), 0.125, m_bun, scale=(1.0, 1.0, 0.55), parent=b)
        return b

    cols = [(-0.13, -0.08), (0.13, -0.08), (0.0, 0.13)]
    for ci, (cx, cy) in enumerate(cols):
        for layer in range(10):
            make_single_burger(f"TowerBurger_{ci}_{layer}", (cx, cy, 0.04 + layer * 0.11), parent=burger_tower, scale_val=0.86)

    # 30 Loose Flying Burgers (fly FORWARD in S08, land messily on GF's LAP & chair in S09!)
    flying_burgers = [make_single_burger(f"FlyBurger_{i}", (-2.10, 0.25, 0.65), scale_val=0.92) for i in range(30)]

    # 6. Two Full Brown Paper Grocery Bags held by Hero in S10-S12 (with baguette, milk, carrot, apple sticking out!)
    bag_l = bpy.data.objects.new("GroceryBagL", None)
    bpy.context.scene.collection.objects.link(bag_l)
    bag_l.parent = hero.hand_sockets["l_arm"]
    bag_l.location = (0.0, -0.06, -0.15)
    add_box("BagMeshL", (0, 0, 0), (0.30, 0.24, 0.40), m_bag, parent=bag_l)
    add_cyl("BaguetteL", (-0.07, 0, 0.28), 0.045, 0.34, m_bun, rot=(0.15, -0.18, 0), parent=bag_l)
    add_sphere("AppleL", (0.07, 0.03, 0.23), 0.075, m_apple, parent=bag_l)

    bag_r = bpy.data.objects.new("GroceryBagR", None)
    bpy.context.scene.collection.objects.link(bag_r)
    bag_r.parent = hero.hand_sockets["r_arm"]
    bag_r.location = (0.0, -0.06, -0.15)
    add_box("BagMeshR", (0, 0, 0), (0.30, 0.24, 0.40), m_bag, parent=bag_r)
    add_box("MilkCartonR", (-0.06, 0, 0.25), (0.11, 0.11, 0.26), m_milk, parent=bag_r)
    add_cyl("CarrotR", (0.07, -0.02, 0.27), 0.038, 0.26, m_carrot, rot=(-0.2, 0.12, 0), parent=bag_r)

    # 7. GIANT Yellow "1 STAR" Badge slapped onto Hero's Forehead (offset +0.03 forward of head/hair so ZERO clipping!)
    star_png = render_star_badge_png("one_star_badge.png", size=(1024, 512))
    bpy.context.view_layer.update()
    h_mn, h_mx = world_bbox(hero.pivots["head"])
    hp_w = hero.pivots["head"].matrix_world.translation
    # Front-most surface of Hero's head/hair is at h_mn.y (facing -Y); offset 0.035 further forward toward -Y!
    forehead_y = (h_mn.y - hp_w.y) - 0.035
    forehead_z = (h_mn.z - hp_w.z) + 0.64 * (h_mx.z - h_mn.z)
    star_sticker = bpy.data.objects.new("OneStarSticker", None)
    bpy.context.scene.collection.objects.link(star_sticker)
    star_sticker.parent = hero.pivots["head"]
    star_sticker.location = (0.0, forehead_y, forehead_z)
    m_yellow_back = make_mat("StickerYellowBack", (1.0, 0.88, 0.08), rough=0.35)
    add_sign_panel("StarStickerFace", (0, 0, 0), 0.44, 0.22, star_png, parent=star_sticker, backing_mat=m_yellow_back)

    return {
        "empty_bag": empty_bag,
        "vip_bill": vip_bill,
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

    # Neutral bright Roblox color grading (0.0 exposure, zero blue tint!)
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
    for obj in [props["empty_bag"], props["vip_bill"], props["cash_stack"], props["trophy"], props["burger_tower"], props["bag_l"], props["bag_r"], props["star_sticker"]] + props["flying_burgers"]:
        key_pose_loc_rot(obj, 1, scale=(0.001, 0.001, 0.001), interp="CONSTANT")
    key_pose_loc_rot(world_objs["door_pivot"], 1, rot=(0, 0, 0), interp="CONSTANT")
    key_pose_loc_rot(world_objs["rug_lip"], 1, loc=(0.25, 0.15, 0.03), rot=(math.pi / 2, 0, 0), interp="CONSTANT")

    # Seated GF constant coordinates on the white dining chair (left of table, facing right +X toward table!)
    GF_SEAT_LOC = (-2.34, 0.25, -0.18)
    GF_SEAT_ROT = math.pi / 2  # Faces +X (right toward round table & Brother)

    # ---------- 14 AUDIO-SYNCED SCENES (ALL 8 USER REQUIREMENTS LOCKED IN) ----------

    # 1. S01 (0.00 - 3.20s): Open front door 90 deg, Hero walks OUT (back facing camera) carrying empty brown bag,
    #    while Brother is visible inside living room setting up the red velvet ropes & LE BROTHER 5-STAR VIP sign!
    key_pose_loc_rot(world_objs["door_pivot"], sec(0.0), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(2.85), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(3.15), rot=(0, 0, 0), interp="BEZIER")
    pop_visible(props["empty_bag"], sec(0.0), frame_off=sec(3.20), target_scale=(1, 1, 1))
    hero.walk(sec(0.0), sec(2.80), (2.25, -0.35, 0.0), (4.55, -0.35, 0.0), rot_z=2.15, keep_arms=True)
    hero.pose(sec(0.0), "hold_r", head_yaw=0.0, snap=False)
    hero.place(sec(3.10), (7.0, -0.35, 0.0), rot_z=2.15)
    brother.place(sec(0.0), (-0.45, 1.55, 0.0), rot_z=-0.35)
    brother.pose(sec(0.0), "explain", head_yaw=0.12, snap=False)
    gf.place(sec(0.0), (7.5, -2.5, 0.0), rot_z=0.0)
    gf.pose(sec(0.0), "idle", snap=False)

    # 2. S02 (3.20 - 5.92s): GF SITTING in white dining chair facing right toward table (clear lap, zero rope clipping!)
    gf.place(sec(3.20), GF_SEAT_LOC, rot_z=GF_SEAT_ROT)
    gf.pose(sec(3.25), "sit_idle", head_yaw=-0.18)
    brother.place(sec(3.20), (-0.05, 0.25, 0.0), rot_z=-0.65)
    brother.pose(sec(3.25), "gesture_one", head_yaw=-0.10)

    # 3. S03 & S04 (5.92 - 8.46s): Brother holds readable "VIP BILL: $5,000" sign in front of seated GF, GF hands him green cash stack!
    gf.place(sec(5.92), GF_SEAT_LOC, rot_z=GF_SEAT_ROT)
    gf.pose(sec(5.96), "sit_pay", head_yaw=-0.15)
    brother.place(sec(5.92), (-0.05, 0.25, 0.0), rot_z=-0.75)
    brother.pose(sec(5.96), "hold_l", head_yaw=-0.12)
    pop_visible(props["vip_bill"], sec(5.96), frame_off=sec(8.46), target_scale=(1, 1, 1))
    pop_visible(props["cash_stack"], sec(5.96), frame_off=sec(8.46), target_scale=(1, 1, 1))

    # 4. S05 & S06 (8.46 - 12.26s): ONLY ONE large shiny gold trophy with blue water on center of table!
    #    Wide framing in S06 keeps BOTH seated GF (confused) & Brother (gesturing proudly with one arm) fully inside frame!
    gf.place(sec(8.46), GF_SEAT_LOC, rot_z=GF_SEAT_ROT)
    gf.pose(sec(8.50), "sit_confused", head_yaw=-0.15)
    brother.place(sec(8.46), (-0.05, 0.25, 0.0), rot_z=-0.65)
    brother.pose(sec(8.50), "hold_both", head_yaw=-0.10)
    pop_visible(props["trophy"], sec(8.50), target_scale=(1, 1, 1))
    key_pose_loc_rot(props["trophy"], sec(8.50), loc=(-0.60, 0.25, 1.02), rot=(0, 0, 0), interp="BEZIER")
    key_pose_loc_rot(props["trophy"], sec(9.85), loc=(-1.25, 0.25, 0.90), rot=(0, 0, 0), interp="BEZIER")
    # S06 proud gesture with one arm
    brother.pose(sec(10.68), "gesture_one", head_yaw=-0.12)

    # 5. S07 (12.26 - 14.65s): Table & seated GF stay visible on LEFT; Brother walks LEFT toward table holding 30-burger tower in front of chest!
    gf.place(sec(12.26), GF_SEAT_LOC, rot_z=GF_SEAT_ROT)
    gf.pose(sec(12.30), "sit_confused", head_yaw=-0.10)
    pop_visible(props["burger_tower"], sec(12.30), frame_off=sec(15.20), target_scale=(1, 1, 1))
    # Brother walks LEFT (x = 2.05 -> 0.55) facing -X (rot_z = -math.pi / 2)
    brother.walk(sec(12.26), sec(14.60), (2.05, 0.25, 0.0), (0.55, 0.25, 0.0), rot_z=-math.pi / 2, keep_arms=True)
    brother.pose(sec(12.30), "carry_tower", head_yaw=0.0)
    for f in range(sec(12.26), sec(14.65), 4):
        t = (f - sec(12.26)) / max(1, sec(14.60) - sec(12.26))
        bx = 2.05 + (0.55 - 2.05) * t - 0.52  # Directly in front of Brother's chest along -X!
        key_pose_loc_rot(props["burger_tower"], f, loc=(bx, 0.25, 1.02), rot=(0, 0, -math.pi / 2), interp="LINEAR")

    # 5. S08 (14.65 - 16.50s): Brother trips FORWARD (leftward) on red rug edge while all 30 burgers fly FORWARD toward seated GF!
    key_pose_loc_rot(world_objs["rug_lip"], sec(14.65), loc=(0.25, 0.15, 0.03), rot=(math.pi / 2, 0, 0), interp="BEZIER")
    key_pose_loc_rot(world_objs["rug_lip"], sec(15.10), loc=(0.05, 0.15, 0.15), rot=(math.pi / 2, 0.35, 0.20), interp="BEZIER")
    brother.place(sec(14.65), (0.55, 0.25, 0.0), rot_z=-math.pi / 2, lean_x=0.05)
    brother.place(sec(15.20), (0.25, 0.25, 0.04), rot_z=-math.pi / 2, lean_x=0.62, interp="BEZIER")
    brother.place(sec(16.20), (0.10, 0.25, 0.0), rot_z=-math.pi / 2, lean_x=0.72, interp="BEZIER")
    brother.pose(sec(14.70), "panic", head_yaw=0.0)
    key_pose_loc_rot(props["burger_tower"], sec(14.65), loc=(0.03, 0.25, 1.02), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(props["burger_tower"], sec(15.18), loc=(-0.25, 0.25, 1.18), rot=(0, -0.55, -math.pi / 2), interp="BEZIER")

    # 30 burgers launch FORWARD (from x = -0.25 across room -> GF's LAP & chair at x = -2.28..-1.82!)
    # Preview frame S08 is 472 (15.70s) -> mid-flight clearly arcing in front of Brother between x = -0.6 and -1.7!
    rng_b = random.Random(42)
    for i, fb in enumerate(props["flying_burgers"]):
        f_launch = sec(15.20) + (i % 5)
        f_mid = sec(15.70) + (i % 4)
        f_land = sec(16.45) + (i % 6)
        pop_visible(fb, f_launch, target_scale=(1, 1, 1))
        sx = -0.25 + rng_b.uniform(-0.15, 0.15)
        sy = 0.25 + rng_b.uniform(-0.16, 0.16)
        sz = 1.15 + (i % 8) * 0.08
        # Mid-flight arc strictly FORWARD of Brother (x in -1.55..-0.55)
        mx = -1.05 + rng_b.uniform(-0.48, 0.45)
        my = 0.22 + rng_b.uniform(-0.25, 0.25)
        mz = 1.55 + rng_b.uniform(-0.22, 0.42)
        # Land messily directly on GF's LAP & white chair (x in -2.32..-1.85, y in 0.02..0.48, z in 0.54..1.05 — NOT on table!)
        lx = -2.08 + rng_b.uniform(-0.24, 0.22)
        ly = 0.25 + rng_b.uniform(-0.22, 0.22)
        lz = 0.56 + (i // 6) * 0.105
        key_pose_loc_rot(fb, f_launch, loc=(sx, sy, sz), rot=(0, 0, 0), interp="BEZIER")
        key_pose_loc_rot(fb, f_mid, loc=(mx, my, mz), rot=(rng_b.uniform(-2, 2), rng_b.uniform(-2, 2), rng_b.uniform(-2, 2)), interp="BEZIER")
        key_pose_loc_rot(fb, f_land, loc=(lx, ly, lz), rot=(rng_b.uniform(-0.30, 0.30), rng_b.uniform(-0.30, 0.30), rng_b.uniform(0, 6.28)), interp="BEZIER")

    # 5. S09 (16.50 - 19.20s): Burgers piled messily on GF's LAP & chair while GF raises hands in anger!
    gf.place(sec(16.50), GF_SEAT_LOC, rot_z=GF_SEAT_ROT)
    gf.pose(sec(16.55), "sit_angry", head_yaw=-0.12)

    # 6. S10 (19.20 - 21.08s): Open front door 90 deg, Hero walks IN facing LEFT (-math.pi/2) holding TWO full grocery bags!
    key_pose_loc_rot(world_objs["door_pivot"], sec(19.20), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(20.75), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(21.05), rot=(0, 0, 0), interp="BEZIER")
    hero.walk(sec(19.20), sec(20.85), (3.85, -0.35, 0.0), (1.75, -0.35, 0.0), rot_z=-math.pi / 2, keep_arms=True)
    hero.pose(sec(19.24), "hold_bags", head_yaw=0.0)
    pop_visible(props["bag_l"], sec(19.24), frame_off=sec(23.80), target_scale=(1, 1, 1))
    pop_visible(props["bag_r"], sec(19.24), frame_off=sec(23.80), target_scale=(1, 1, 1))
    # Brother scrambles back up on left of Hero
    brother.place(sec(19.20), (0.30, -0.25, 0.0), rot_z=0.55, lean_x=0.0)
    brother.pose(sec(19.25), "idle", head_yaw=0.10)

    # 6. S11 & S12 (21.08 - 23.80s): Medium 2-shot showing BOTH brothers clearly in frame together!
    #    Brother on LEFT pointing arm directly at Hero; Hero on RIGHT holding 2 grocery bags with shocked face!
    brother.place(sec(21.08), (0.35, -0.25, 0.0), rot_z=1.18)   # Angled right toward Hero (pointing right!)
    hero.place(sec(21.08), (1.65, -0.25, 0.0), rot_z=-0.45)     # Angled 3/4 left toward Brother/camera
    brother.pose(sec(21.12), "point_r", head_yaw=0.0)
    hero.pose(sec(21.12), "hold_bags", head_yaw=0.10)
    gf.place(sec(21.08), GF_SEAT_LOC, rot_z=GF_SEAT_ROT)
    gf.pose(sec(21.12), "sit_angry", head_yaw=-0.10)

    # 7. S13 (23.80 - 27.45s): BOTH GF & Hero standing near the OPEN front door —
    #    GF reaches up & slaps big bright yellow "1 STAR" badge onto center of Hero's forehead, then turns to walk out!
    key_pose_loc_rot(world_objs["door_pivot"], sec(23.80), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(27.35), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(27.60), rot=(0, 0, 0), interp="BEZIER")
    hero.place(sec(23.80), (2.75, -0.35, 0.0), rot_z=-0.55)
    hero.pose(sec(23.85), "panic", head_yaw=0.10)
    # GF marches up to Hero near the open door, slaps sticker at 25.15s (visible at S13 preview frame 760 = 25.30s!), then walks out!
    gf.walk(sec(23.80), sec(24.95), (0.85, -0.35, 0.0), (1.92, -0.35, 0.0), rot_z=math.pi / 2)
    gf.place(sec(25.00), (1.92, -0.35, 0.0), rot_z=1.25)
    gf.pose(sec(25.05), "slap", head_yaw=0.0)
    pop_visible(props["star_sticker"], sec(25.10), target_scale=(1, 1, 1))
    gf.walk(sec(26.10), sec(27.35), (2.05, -0.35, 0.0), (4.55, -0.35, 0.0), rot_z=math.pi / 2)
    gf.place(sec(27.42), (7.5, -0.35, 0.0), rot_z=math.pi / 2)
    brother.place(sec(23.80), (-0.45, 0.85, 0.0), rot_z=0.35)
    brother.pose(sec(23.85), "explain", head_yaw=0.0)

    # 7. S14 (27.45 - 29.27s): Chest-up close-up of Hero facing camera with GIANT yellow "1 STAR" sticker clearly on forehead,
    #    sad/shocked face, shrugging arms outward at 25-degree wide angle (sleeves NEVER clip head!)
    hero.place(sec(27.45), (1.25, -0.35, 0.0), rot_z=0.0)
    hero.pose(sec(27.48), "shrug_wide", head_yaw=0.0)

    # ---------- NON-STOP XENOST FACE SWAPS ----------
    hero.set_faces([
        (sec(0.0), "smile"),
        (sec(19.20), "smile"),
        (sec(21.08), "shocked"),
        (sec(23.80), "nervous"),
        (sec(25.05), "shocked"),
        (sec(27.45), "sad"),
    ])
    brother.set_faces([
        (sec(0.0), "smirk"),
        (sec(5.92), "evil"),
        (sec(10.68), "laugh"),
        (sec(12.26), "smile"),
        (sec(14.65), "shocked"),
        (sec(16.50), "nervous"),
        (sec(21.08), "angry"),
        (sec(25.05), "laugh"),
    ])
    gf.set_faces([
        (sec(0.0), "smile"),
        (sec(5.92), "surprised"),
        (sec(8.46), "disbelief"),
        (sec(14.65), "shocked"),
        (sec(16.50), "angry"),
        (sec(23.80), "angry"),
    ])

    # ---------- 14 DYNAMIC CAMERA SHOTS (EVERY SHOT HAS SUBTLE ZOOM/PUSH!) ----------
    # (s0, s1, cam0, cam1, tgt0, tgt1, lens0, lens1, shake)
    shots = [
        # S01: Wide living room showing open front door + Hero walking out (right) AND Brother + ropes + VIP banner (left-center)
        (0.00,  3.20,  (1.25, -4.95, 1.55), (1.25, -4.55, 1.52), (1.35, 0.45, 1.15),  (1.45, 0.45, 1.15),  22, 24, 0.0),
        # S02: Medium-wide showing GF sitting in white dining chair facing right toward clean round table
        (3.20,  5.92,  (-1.35, -3.95, 1.42),(-1.35, -3.55, 1.40),(-1.40, 0.25, 0.98), (-1.40, 0.25, 0.98), 26, 29, 0.0),
        # S03: Brother holding "VIP BILL: $5,000" sign + seated GF handing green cash stack
        (5.92,  7.20,  (-1.15, -3.75, 1.40),(-1.15, -3.40, 1.40),(-1.15, 0.15, 1.05), (-1.15, 0.15, 1.05), 26, 28, 0.0),
        # S04: Push-in on $5,000 bill & cash exchange
        (7.20,  8.46,  (-1.15, -3.40, 1.40),(-1.15, -3.05, 1.40),(-1.15, 0.15, 1.05), (-1.15, 0.15, 1.05), 28, 31, 0.0),
        # S05: Placing ONE large shiny gold trophy with blue water on center of table
        (8.46,  10.68, (-1.15, -3.75, 1.42),(-1.15, -3.40, 1.42),(-1.15, 0.25, 1.05), (-1.15, 0.25, 1.05), 26, 28, 0.0),
        # S06: Wide enough so BOTH seated GF (left) & Brother gesturing proudly (right) stay 100% inside frame!
        (10.68, 12.26, (-1.15, -4.35, 1.45),(-1.15, -4.00, 1.44),(-1.15, 0.25, 1.05), (-1.15, 0.25, 1.05), 24, 26, 0.0),
        # S07: Wide side view — table & seated GF visible on LEFT, Brother walking LEFT carrying 30-burger tower!
        (12.26, 14.65, (-0.55, -5.25, 1.52),(-0.65, -4.85, 1.50),(-0.65, 0.25, 1.10), (-0.70, 0.25, 1.10), 22, 24, 0.0),
        # S08: Wide side view — Brother tripping FORWARD on red rug while 30 burgers fly FORWARD toward seated GF!
        (14.65, 16.50, (-0.75, -5.05, 1.50),(-0.85, -4.70, 1.48),(-0.95, 0.25, 1.08), (-1.00, 0.25, 1.08), 22, 24, 0.07),
        # S09: Burgers piled messily on seated GF's LAP & chair while GF raises hands in anger!
        (16.50, 19.20, (-1.55, -3.85, 1.40),(-1.60, -3.45, 1.38),(-1.85, 0.25, 0.92), (-1.90, 0.25, 0.92), 26, 29, 0.05),
        # S10: Open front door, Hero walking IN facing LEFT holding 2 full grocery bags
        (19.20, 21.08, (2.25, -3.75, 1.45), (2.15, -3.35, 1.44), (2.45, -0.35, 1.05), (2.25, -0.35, 1.05), 26, 29, 0.0),
        # S11: Medium 2-shot showing BOTH Brother pointing (left) & shocked Hero with 2 grocery bags (right)
        (21.08, 22.45, (1.00, -3.85, 1.42), (1.00, -3.55, 1.42), (1.00, -0.25, 1.08), (1.00, -0.25, 1.08), 26, 28, 0.02),
        # S12: Subtle push-in STILL keeping BOTH Brother pointing & Hero with bags cleanly inside frame!
        (22.45, 23.80, (1.00, -3.55, 1.42), (1.00, -3.30, 1.42), (1.00, -0.25, 1.08), (1.00, -0.25, 1.08), 28, 30, 0.02),
        # S13: BOTH GF & Hero near OPEN front door — GF slaps giant yellow "1 STAR" badge onto Hero's forehead & walks out!
        (23.80, 27.45, (2.45, -3.75, 1.44), (2.55, -3.40, 1.44), (2.55, -0.35, 1.12), (2.65, -0.35, 1.12), 26, 29, 0.0),
        # S14: Close-up chest-up shot of Hero facing camera with GIANT yellow "1 STAR" sticker on forehead & 25-deg wide shrug!
        (27.45, 29.27, (1.25, -2.05, 1.46), (1.25, -1.78, 1.46), (1.25, -0.35, 1.38), (1.25, -0.35, 1.40), 36, 40, 0.0),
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
    # Keep GF's blonde hair shifted 0.15 units behind her front face (-Y) so her eyes & face decals stay 100% uncovered!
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
