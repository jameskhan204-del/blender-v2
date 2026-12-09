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
TEX_DIR = "/tmp/ep3_tex"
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


def make_image_mat(name, img_path, emit=0.45):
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
        d.text((x + 4, y + 4), txt, font=font, fill=(210, 210, 210))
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
    key_pose_loc_rot(obj, frame_on, scale=(target_scale[0] * 1.15, target_scale[1] * 1.15, target_scale[2] * 1.15), interp="BEZIER")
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

        # Wrap ALL meshes of each limb in an exact shoulder/hip pivot so even multi-part GF arms stay 100% joined!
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

        # Head pivot: ONLY ever rotate on Z (yaw) so face decal NEVER clips into the head mesh!
        if self.head_group is not None:
            self.pivots["head"] = self._make_head_pivot(self.head_group)

        # EXACT SHOE GROUNDING: measure actual leg vertices in world space so feet ALWAYS touch z = 0.000!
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
        # Collect ALL direct children (handles both single-mesh R6 limbs AND multi-mesh GF arms/elbows/hands!)
        for o in list(self.raw_root.children):
            if o == self.head_group:
                continue
            mn, mx = world_bbox(o)
            if mn.x > 1e8:
                continue
            cx = (mn.x + mx.x) * 0.5
            cz = (mn.z + mx.z) * 0.5
            # Torso/pelvis/hoodie/hair are centered around x=0 (|cx| < 0.14)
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

    def pose(self, frame, style="idle", talk_end=None, snap=True):
        # Hold previous pose right up to frame-1 so arms SNAP cleanly on cuts!
        if snap and frame > 1:
            for k in ("l_arm", "r_arm", "l_leg", "r_leg", "head"):
                pv = self.pivots.get(k)
                if pv:
                    set_key(pv, "rotation_euler", frame - 1, interp="CONSTANT")

        presets = {
            "idle":       {"l_arm": (0.0, -0.05, 0.0),   "r_arm": (0.0, 0.05, 0.0),    "l_leg": (0, 0, 0),     "r_leg": (0, 0, 0),     "head_z": 0.0},
            "point":      {"l_arm": (-1.35, -0.08, 0.0), "r_arm": (0.05, 0.06, 0.0),   "l_leg": (0, 0, 0),     "r_leg": (0, 0, 0),     "head_z": 0.12},
            "hold_r":     {"l_arm": (0.0, -0.05, 0.0),   "r_arm": (-1.25, 0.08, 0.0),  "l_leg": (0, 0, 0),     "r_leg": (0, 0, 0),     "head_z": -0.06},
            "hold_both":  {"l_arm": (-1.35, 0.14, 0.0),  "r_arm": (-1.35, -0.14, 0.0), "l_leg": (0, 0, 0),     "r_leg": (0, 0, 0),     "head_z": 0.0},
            "flex":       {"l_arm": (-2.30, -0.25, 0.0), "r_arm": (-2.30, 0.25, 0.0),  "l_leg": (0, -0.04, 0), "r_leg": (0, 0.04, 0),  "head_z": 0.0},
            "scrub":      {"l_arm": (-1.15, 0.12, 0.0),  "r_arm": (-1.30, -0.10, 0.0), "l_leg": (0.08, 0, 0),  "r_leg": (-0.08, 0, 0), "head_z": 0.0},
            "panic":        {"l_arm": (-2.15, -0.58, 0.0), "r_arm": (-2.15, 0.58, 0.0),  "l_leg": (0.08, 0, 0),  "r_leg": (-0.08, 0, 0), "head_z": 0.0},
            "panic_hold_r": {"l_arm": (-2.15, -0.58, 0.0), "r_arm": (-1.28, 0.18, 0.0),  "l_leg": (0.06, 0, 0),  "r_leg": (-0.06, 0, 0), "head_z": 0.0},
            "shrug":        {"l_arm": (-0.55, -0.68, 0.0), "r_arm": (-0.55, 0.68, 0.0),  "l_leg": (0, 0, 0),     "r_leg": (0, 0, 0),     "head_z": 0.0},
            "explain":      {"l_arm": (-1.05, -0.32, 0.0), "r_arm": (-1.05, 0.32, 0.0),  "l_leg": (0, 0, 0),     "r_leg": (0, 0, 0),     "head_z": 0.10},
            "crossed":      {"l_arm": (-0.85, 0.38, 0.0),  "r_arm": (-0.85, -0.38, 0.0), "l_leg": (0, 0, 0),     "r_leg": (0, 0, 0),     "head_z": 0.0},
        }
        p = presets.get(style, presets["idle"])
        for k in ("l_arm", "r_arm", "l_leg", "r_leg"):
            pv = self.pivots.get(k)
            if pv:
                key_pose_loc_rot(pv, frame, rot=p[k], interp="BEZIER")

        hp = self.pivots.get("head")
        if hp:
            hz = p["head_z"]
            # ONLY rotate on Z (yaw) — NEVER X/Y pitch, so face decal stays 100% visible!
            key_pose_loc_rot(hp, frame, rot=(0.0, 0.0, hz), interp="BEZIER")
            if talk_end and talk_end > frame + 8:
                step = 7
                f = frame + step
                flip = 1
                while f < talk_end:
                    key_pose_loc_rot(hp, f, rot=(0.0, 0.0, hz + 0.08 * flip), interp="BEZIER")
                    flip *= -1
                    f += step
                key_pose_loc_rot(hp, talk_end, rot=(0.0, 0.0, hz), interp="BEZIER")

    def walk(self, f0, f1, p0, p1, rot_z, step_up_y=None, step_up_z=0.12):
        steps = max(2, (f1 - f0) // 6)
        for i in range(steps + 1):
            t = i / steps
            f = int(round(f0 + t * (f1 - f0)))
            x = p0[0] + (p1[0] - p0[0]) * t
            y = p0[1] + (p1[1] - p0[1]) * t
            base_z = step_up_z if (step_up_y is not None and y >= step_up_y) else 0.0
            bob = (abs(math.sin(i * math.pi * 0.5)) * 0.025) if (0 < i < steps) else 0.0
            self.place(f, (x, y, base_z + bob), rot_z=rot_z, lean_x=0.04, interp="LINEAR")
            sw = 0.48 * (1 if i % 2 == 0 else -1) if i < steps else 0.0
            for k, sign in (("l_leg", 1), ("r_leg", -1), ("l_arm", -0.65), ("r_arm", 0.65)):
                pv = self.pivots.get(k)
                if pv:
                    key_pose_loc_rot(pv, f, rot=(sw * sign, 0.0, 0.0), interp="BEZIER")


def build_suburban_driveway():
    # Rich, saturated Xenost Roblox daylight palette (deep contrast, zero bleached whites!)
    m_concrete = make_mat("DrivewayConcrete", (0.36, 0.39, 0.44), rough=0.72)
    m_joint = make_mat("DrivewayJoint", (0.20, 0.22, 0.26), rough=0.80)
    m_curb = make_mat("WhiteCurb", (0.78, 0.80, 0.84), rough=0.50)
    m_grass = make_mat("VibrantGrass", (0.10, 0.48, 0.14), rough=0.75)
    m_house = make_mat("HouseSiding", (0.86, 0.74, 0.54), rough=0.58)
    m_brick = make_mat("HouseFoundation", (0.44, 0.26, 0.18), rough=0.70)
    m_roof = make_mat("HouseRoof", (0.26, 0.13, 0.08), rough=0.55)
    m_door = make_mat("FrontDoor", (0.38, 0.16, 0.07), rough=0.36)
    m_interior = make_mat("DoorInteriorDark", (0.05, 0.04, 0.05), rough=0.95)
    m_garage = make_mat("GarageDoor", (0.72, 0.75, 0.80), rough=0.42)
    m_garage_line = make_mat("GarageGroove", (0.45, 0.48, 0.54), rough=0.60)
    m_trim = make_mat("TrimWhite", (0.90, 0.91, 0.94), rough=0.38)
    m_win = make_mat("WindowBlue", (0.08, 0.34, 0.66), rough=0.08, metallic=0.15, emit=0.08)
    m_shutter = make_mat("ShutterNavy", (0.14, 0.24, 0.40), rough=0.45)
    m_knob = make_mat("KnobGold", (0.95, 0.74, 0.14), rough=0.20, metallic=0.85)
    m_fence = make_mat("WoodFence", (0.52, 0.32, 0.14), rough=0.60)
    m_trunk = make_mat("TreeTrunk", (0.34, 0.20, 0.10), rough=0.75)
    m_leaf1 = make_mat("TreeLeafDark", (0.07, 0.36, 0.11), rough=0.65)
    m_leaf2 = make_mat("TreeLeafBright", (0.14, 0.52, 0.16), rough=0.60)
    m_cloud = make_mat("SkyCloud", (0.98, 0.99, 1.0), rough=0.90, emit=0.35)
    m_bucket = make_mat("WashBucketBlue", (0.08, 0.42, 0.88), rough=0.25)
    m_foam = make_mat("SoapFoam", (0.95, 0.98, 1.0), rough=0.35, emit=0.12)

    # Ground: medium-grey driveway + crisp curbs + expansion joint lines + lush green lawns
    add_box("Driveway", (0.0, 0.2, -0.05), (5.2, 14.0, 0.10), m_concrete)
    for jy in (-4.5, -2.0, 0.5, 3.0):
        add_box(f"DriveJoint_{jy}", (0.0, jy, 0.002), (5.16, 0.04, 0.008), m_joint)
    add_box("DriveJointMid", (0.0, 0.2, 0.002), (0.04, 13.8, 0.008), m_joint)
    add_box("CurbLeft", (-2.68, 0.2, -0.02), (0.18, 14.0, 0.14), m_curb)
    add_box("CurbRight", (2.68, 0.2, -0.02), (0.18, 14.0, 0.14), m_curb)
    add_box("LawnLeft", (-8.5, 0.2, -0.06), (11.5, 16.0, 0.10), m_grass)
    add_box("LawnRight", (8.5, 0.2, -0.06), (11.5, 16.0, 0.10), m_grass)

    # Suburban House across back (y = 3.6) with brick base trim, siding, & overhanging roof
    add_box("HouseMain", (0.0, 5.1, 1.90), (9.2, 2.8, 3.8), m_house)
    add_box("HouseBaseTrim", (0.0, 3.66, 0.24), (9.24, 0.10, 0.48), m_brick)
    add_box("HouseRoof", (0.0, 5.0, 4.10), (9.8, 3.5, 0.72), m_roof)
    add_box("HouseFascia", (0.0, 3.28, 3.74), (9.85, 0.10, 0.16), m_trim)

    # Detailed Garage Door with horizontal slat grooves
    add_box("GarageFrame", (-0.95, 3.66, 1.38), (3.15, 0.14, 2.74), m_trim)
    add_box("GarageDoor", (-0.95, 3.68, 1.35), (2.92, 0.08, 2.58), m_garage)
    for gz in (0.55, 1.05, 1.55, 2.05):
        add_box(f"GarageLine_{gz}", (-0.95, 3.63, gz), (2.86, 0.02, 0.035), m_garage_line)

    # Detailed Front Window with dark glossy glass, white crossbars, and navy shutters
    add_box("HouseWinFrame", (3.25, 3.66, 2.05), (1.20, 0.14, 1.12), m_trim)
    add_box("HouseWinGlass", (3.25, 3.64, 2.05), (1.02, 0.06, 0.94), m_win)
    add_box("HouseWinCrossV", (3.25, 3.60, 2.05), (0.05, 0.04, 0.96), m_trim)
    add_box("HouseWinCrossH", (3.25, 3.60, 2.05), (1.04, 0.04, 0.05), m_trim)
    add_box("HouseWinSill", (3.25, 3.58, 1.48), (1.30, 0.16, 0.08), m_trim)
    add_box("ShutterL", (2.48, 3.64, 2.05), (0.30, 0.08, 1.08), m_shutter)
    add_box("ShutterR", (4.02, 3.64, 2.05), (0.30, 0.08, 1.08), m_shutter)

    # Front Doorway with hollow 3-piece white frame + DARK INTERIOR RECESS + raised grey porch floor (top at z = 0.40)
    add_box("DoorJambL", (1.10, 3.62, 1.62), (0.12, 0.18, 2.48), m_trim)
    add_box("DoorJambR", (2.20, 3.62, 1.62), (0.12, 0.18, 2.48), m_trim)
    add_box("DoorLintel", (1.65, 3.62, 2.84), (1.22, 0.18, 0.14), m_trim)
    add_box("DoorInteriorBack", (1.65, 3.67, 1.58), (1.00, 0.06, 2.40), m_interior)
    add_box("PorchStep", (1.65, 3.22, 0.20), (1.50, 0.86, 0.40), m_curb)
    door_pivot = bpy.data.objects.new("HouseDoorPivot", None)
    bpy.context.scene.collection.objects.link(door_pivot)
    door_pivot.location = (1.16, 3.56, 0.40)
    add_box("HouseDoorMesh", (0.49, 0.0, 1.18), (0.98, 0.08, 2.36), m_door, parent=door_pivot)
    add_sphere("HouseDoorKnob", (0.86, -0.07, 1.06), 0.055, m_knob, parent=door_pivot)

    # Front Sidewalk & Asphalt Street at the bottom of the driveway (where GF enters from!)
    m_asphalt = make_mat("StreetAsphalt", (0.14, 0.15, 0.18), rough=0.82)
    add_box("FrontSidewalk", (0.0, -5.0, -0.02), (24.0, 1.45, 0.12), m_curb)
    add_box("FrontStreet", (0.0, -7.8, -0.08), (28.0, 4.4, 0.10), m_asphalt)

    # Wood backyard fences + posts
    add_box("BackFenceL", (-6.8, 3.85, 0.90), (4.6, 0.14, 1.8), m_fence)
    add_box("BackFenceR", (6.8, 3.85, 0.90), (4.6, 0.14, 1.8), m_fence)
    for px in (-8.5, -6.8, -5.1, 5.1, 6.8, 8.5):
        add_box(f"FencePost_{px}", (px, 3.80, 0.98), (0.18, 0.18, 1.96), m_trunk)

    # Stylized Roblox Trees & Bushes on lawns (gives depth and rich green framing!)
    for ti, (tx, ty, ts) in enumerate([(-4.4, 2.4, 1.15), (-5.8, -1.2, 0.95), (4.6, 2.1, 1.10), (5.5, -1.6, 0.90)]):
        add_cyl(f"TreeTrunk_{ti}", (tx, ty, 0.95 * ts), 0.22 * ts, 1.9 * ts, m_trunk, smooth=True)
        add_sphere(f"TreeLeafA_{ti}", (tx, ty, 2.35 * ts), 1.05 * ts, m_leaf1, scale=(1.05, 1.05, 0.92), smooth=True)
        add_sphere(f"TreeLeafB_{ti}", (tx + 0.45 * ts, ty - 0.25 * ts, 2.65 * ts), 0.72 * ts, m_leaf2, smooth=True)
        add_sphere(f"TreeLeafC_{ti}", (tx - 0.40 * ts, ty + 0.20 * ts, 2.85 * ts), 0.65 * ts, m_leaf2, smooth=True)

    # Lush front bushes along house edge
    for bi, (bx, by, br) in enumerate([(-3.2, 3.15, 0.52), (-3.8, 3.05, 0.42), (3.3, 3.15, 0.48), (4.0, 3.10, 0.40)]):
        add_sphere(f"Bush_{bi}", (bx, by, br * 0.72), br, m_leaf1 if bi % 2 == 0 else m_leaf2, scale=(1.15, 0.95, 0.80), smooth=True)

    # Fluffy cartoon clouds in the sky
    for ci, (cx, cy, cz, cs) in enumerate([(-4.5, 14.0, 7.6, 1.2), (0.8, 15.5, 8.4, 1.4), (5.6, 14.5, 7.4, 1.1)]):
        add_sphere(f"CloudA_{ci}", (cx, cy, cz), 0.95 * cs, m_cloud, scale=(1.4, 0.7, 0.75), smooth=True)
        add_sphere(f"CloudB_{ci}", (cx + 0.85 * cs, cy, cz - 0.15 * cs), 0.72 * cs, m_cloud, scale=(1.3, 0.7, 0.7), smooth=True)
        add_sphere(f"CloudC_{ci}", (cx - 0.80 * cs, cy, cz - 0.12 * cs), 0.68 * cs, m_cloud, scale=(1.2, 0.7, 0.7), smooth=True)

    # Car-wash soapy bucket sitting beside the driveway curb (props the scene!)
    add_cyl("WashBucket", (-2.25, -1.15, 0.24), 0.22, 0.46, m_bucket, smooth=True)
    for fi, (fx, fy, fz, fr) in enumerate([(-2.25, -1.15, 0.48, 0.14), (-2.15, -1.08, 0.50, 0.10), (-2.33, -1.20, 0.49, 0.11)]):
        add_sphere(f"BucketFoam_{fi}", (fx, fy, fz), fr, m_foam, smooth=True)

    return {"door_pivot": door_pivot}


def build_sports_car():
    m_red = make_mat("CarGlossRed", (0.88, 0.06, 0.06), rough=0.14, metallic=0.25)
    m_pink = make_mat("CarNeonPink", (1.0, 0.14, 0.62), rough=0.18, metallic=0.15)
    m_metal = make_mat("CarBareTin", (0.68, 0.70, 0.74), rough=0.35, metallic=0.80)
    m_scratch = make_mat("CarScratchDark", (0.18, 0.19, 0.22), rough=0.65)
    m_glass = make_mat("CarWindshield", (0.14, 0.22, 0.34), rough=0.10, metallic=0.3)
    m_tire = make_mat("CarTire", (0.07, 0.07, 0.08), rough=0.75)
    m_rim = make_mat("CarRim", (0.85, 0.87, 0.92), rough=0.20, metallic=0.85)
    m_headlight = make_mat("HeadlightGlow", (1.0, 0.96, 0.78), rough=0.1, emit=2.4)
    m_grille = make_mat("GrilleBlack", (0.08, 0.08, 0.10), rough=0.5)

    car_root = bpy.data.objects.new("SportsCarRoot", None)
    bpy.context.scene.collection.objects.link(car_root)
    # Parked slightly left of center facing camera-left-front (-0.55 rad) so hood, side, and wheels all read clearly!
    car_root.location = (-1.05, 1.05, 0.0)
    car_root.rotation_euler = (0.0, 0.0, -0.35)

    body_holder = bpy.data.objects.new("CarBodyHolder", None)
    bpy.context.scene.collection.objects.link(body_holder)
    body_holder.parent = car_root

    def make_painted_shell(tag, mat, with_scratches=False):
        grp = bpy.data.objects.new(f"Shell_{tag}", None)
        bpy.context.scene.collection.objects.link(grp)
        grp.parent = body_holder
        # Main lower chassis (length Y=3.3, width X=1.68)
        add_box(f"{tag}_Chassis", (0, 0, 0.56), (1.68, 3.25, 0.54), mat, parent=grp)
        # Sleek sloping hood
        add_box(f"{tag}_Hood", (0, -0.98, 0.76), (1.58, 1.25, 0.22), mat, rot=(0.10, 0, 0), parent=grp)
        # Cabin roof
        add_box(f"{tag}_Cabin", (0, 0.25, 1.06), (1.36, 1.35, 0.48), mat, parent=grp)
        # Rear spoiler wing
        add_box(f"{tag}_Wing", (0, 1.52, 1.08), (1.64, 0.26, 0.08), mat, parent=grp)
        add_box(f"{tag}_WingPostL", (-0.55, 1.48, 0.92), (0.08, 0.14, 0.26), m_grille, parent=grp)
        add_box(f"{tag}_WingPostR", (0.55, 1.48, 0.92), (0.08, 0.14, 0.26), m_grille, parent=grp)
        if with_scratches:
            for si, (sx, sy, sz, rotz) in enumerate([
                (-0.25, -1.05, 0.88, 0.35), (0.22, -0.88, 0.88, -0.45), (0.0, -1.25, 0.86, 0.20),
                (-0.85, -0.20, 0.62, 0.15), (0.85, -0.35, 0.60, -0.25), (0.85, 0.45, 0.64, 0.30),
            ]):
                add_box(f"Scratch_{si}", (sx, sy, sz), (0.42, 0.05, 0.05), m_scratch, rot=(0, 0, rotz), parent=grp)
        return grp

    shell_red = make_painted_shell("Red", m_red, with_scratches=False)
    shell_tin = make_painted_shell("Tin", m_metal, with_scratches=True)
    shell_pink = make_painted_shell("Pink", m_pink, with_scratches=False)

    # Windshield, side windows, headlights, grille (shared across all 3 paint states)
    add_box("Windshield", (0, -0.38, 1.04), (1.28, 0.52, 0.42), m_glass, rot=(0.55, 0, 0), parent=body_holder)
    add_box("SideGlass", (0, 0.26, 1.06), (1.40, 1.05, 0.34), m_glass, parent=body_holder)
    add_box("FrontGrille", (0, -1.64, 0.48), (1.05, 0.06, 0.24), m_grille, parent=body_holder)
    add_box("HeadlightL", (-0.62, -1.62, 0.62), (0.34, 0.08, 0.14), m_headlight, parent=body_holder)
    add_box("HeadlightR", (0.62, -1.62, 0.62), (0.34, 0.08, 0.14), m_headlight, parent=body_holder)

    # Detachable Front Bumper
    bumper = add_box("FrontBumper", (0, -1.70, 0.36), (1.72, 0.16, 0.22), m_grille, parent=car_root)

    # 4 Separate Wheels so they can fall off and roll away!
    wheel_specs = {
        "FL": (-0.88, -1.02, 0.34),
        "FR": (0.88, -1.02, 0.34),
        "RL": (-0.88, 1.02, 0.34),
        "RR": (0.88, 1.02, 0.34),
    }
    wheels = {}
    for wk, wloc in wheel_specs.items():
        w = bpy.data.objects.new(f"Wheel_{wk}", None)
        bpy.context.scene.collection.objects.link(w)
        w.parent = car_root
        w.location = wloc
        add_cyl(f"Tire_{wk}", (0, 0, 0), 0.34, 0.24, m_tire, rot=(0, math.pi / 2, 0), verts=28, parent=w, smooth=True)
        add_cyl(f"Rim_{wk}", (0, 0, 0), 0.20, 0.25, m_rim, rot=(0, math.pi / 2, 0), verts=20, parent=w, smooth=True)
        wheels[wk] = w

    return {
        "root": car_root,
        "body_holder": body_holder,
        "shell_red": shell_red,
        "shell_tin": shell_tin,
        "shell_pink": shell_pink,
        "bumper": bumper,
        "wheels": wheels,
        "wheel_specs": wheel_specs,
    }


def build_props(hero, brother, car):
    m_sponge = make_mat("YellowSponge", (1.0, 0.86, 0.12), rough=0.65)
    m_wood = make_mat("WoodHandle", (0.62, 0.38, 0.16), rough=0.50)
    m_silver_bright = make_mat("SilverWireBrush", (0.86, 0.89, 0.94), rough=0.18, metallic=0.92)
    m_steel_bristle = make_mat("SteelBristles", (0.76, 0.80, 0.86), rough=0.25, metallic=0.90)
    m_pink = make_mat("PinkCan", (1.0, 0.14, 0.62), rough=0.25, metallic=0.2)
    m_silver = make_mat("CanCap", (0.82, 0.85, 0.90), rough=0.2, metallic=0.8)
    m_plunger_red = make_mat("PlungerRubber", (0.85, 0.12, 0.12), rough=0.35)
    m_spark = make_mat("MetalSpark", (1.0, 0.88, 0.18), rough=0.2, emit=2.2)
    m_pink_mist = make_mat("PinkMist", (1.0, 0.25, 0.70), rough=0.65, emit=0.55)

    # 1a. Yellow Sponge held in Hero's right hand (S02)
    sponge = bpy.data.objects.new("YellowSpongeRoot", None)
    bpy.context.scene.collection.objects.link(sponge)
    sponge.parent = hero.hand_sockets["r_arm"]
    sponge.location = (0.0, -0.06, -0.04)
    add_box("YellowSpongeMesh", (0, 0, 0), (0.24, 0.15, 0.10), m_sponge, parent=sponge)

    # 1b. Tossed Yellow Sponge flying through the air in S04!
    tossed_sponge = bpy.data.objects.new("TossedSpongeRoot", None)
    bpy.context.scene.collection.objects.link(tossed_sponge)
    add_box("TossedSpongeMesh", (0, 0, 0), (0.28, 0.18, 0.12), m_sponge, parent=tossed_sponge)

    # 2. Large Silver Wire Brush (parented directly to Brother's right hand!)
    brush = bpy.data.objects.new("GiantSteelBrush", None)
    bpy.context.scene.collection.objects.link(brush)
    brush.parent = brother.hand_sockets["r_arm"]
    brush.location = (0.0, -0.04, -0.02)
    brush.rotation_euler = (-0.38, 0.0, 0.0)
    add_cyl("BrushHandle", (0, -0.24, 0), 0.042, 0.54, m_silver_bright, rot=(math.pi / 2, 0, 0), parent=brush)
    add_box("BrushHead", (0, -0.56, 0), (0.38, 0.24, 0.10), m_silver_bright, parent=brush)
    add_box("BrushBristles", (0, -0.56, -0.09), (0.36, 0.22, 0.11), m_steel_bristle, parent=brush)

    # 3. Neon Pink Spray Paint Can (Brother holds it in S05, Hero holds it in S10-S11)
    spray_bro = bpy.data.objects.new("SprayCanBro", None)
    bpy.context.scene.collection.objects.link(spray_bro)
    spray_bro.parent = brother.hand_sockets["r_arm"]
    spray_bro.location = (0.0, -0.06, 0.02)
    add_cyl("SprayBodyB", (0, 0, 0), 0.075, 0.28, m_pink, parent=spray_bro)
    add_cyl("SprayNozzleB", (0, 0, 0.17), 0.035, 0.06, m_silver, parent=spray_bro)

    spray_hero = bpy.data.objects.new("SprayCanHero", None)
    bpy.context.scene.collection.objects.link(spray_hero)
    spray_hero.parent = hero.hand_sockets["r_arm"]
    spray_hero.location = (0.0, -0.10, 0.04)
    add_cyl("SprayBodyH", (0, 0, 0), 0.095, 0.34, m_pink, parent=spray_hero)
    add_cyl("SprayNozzleH", (0, 0, 0.20), 0.042, 0.07, m_silver, parent=spray_hero)

    # 4. Toilet Plunger stuck vertically on right-center of hood (reachable by Brother's hands in S06!)
    plunger = bpy.data.objects.new("HoodPlunger", None)
    bpy.context.scene.collection.objects.link(plunger)
    plunger.parent = car["body_holder"]
    plunger.location = (0.40, -0.98, 0.88)
    add_sphere("PlungerCup", (0, 0, 0.08), 0.18, m_plunger_red, scale=(1.0, 1.0, 0.75), parent=plunger)
    add_cyl("PlungerStick", (0, 0, 0.40), 0.032, 0.66, m_wood, parent=plunger)

    # 5. Sparks (S04) & 15 Tiny Fast-Fading Pink Mist Particles (radius 0.08, S05)
    sparks = [add_sphere(f"Spark_{i}", (-0.5, 0.2, 1.0), 0.06, m_spark) for i in range(10)]
    pink_puffs = [add_sphere(f"PinkMist_{i}", (-0.5, 0.2, 1.0), 0.08, m_pink_mist) for i in range(15)]

    # 6. Standing "GROUNDED: 1 MONTH!" Sign placed on Hero's RIGHT side in S12 (NEVER blocks his body or face!)
    grounded_png = render_sign_png(
        "grounded_sign.png",
        [("GROUNDED:", 118), ("1 MONTH!", 155)],
        bg=(255, 250, 215),
        border=(220, 28, 28),
        colors=[(22, 22, 28), (220, 24, 24)],
        size=(1024, 620),
    )
    grounded_sign = bpy.data.objects.new("GroundedSign", None)
    bpy.context.scene.collection.objects.link(grounded_sign)
    grounded_sign.location = (2.42, -0.35, 0.88)
    grounded_sign.rotation_euler = (0.0, 0.0, 0.15)
    add_cyl("GroundedStick", (0, 0, -0.44), 0.036, 0.88, m_wood, parent=grounded_sign)
    add_sign_panel("GroundedBoard", (0, 0, 0.12), 0.90, 0.56, grounded_png, parent=grounded_sign, backing_mat=m_wood)

    return {
        "sponge": sponge,
        "tossed_sponge": tossed_sponge,
        "brush": brush,
        "spray_bro": spray_bro,
        "spray_hero": spray_hero,
        "plunger": plunger,
        "sparks": sparks,
        "pink_puffs": pink_puffs,
        "grounded_sign": grounded_sign,
    }


def setup_lighting_and_render(cfg):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x = int(cfg.get("width", 720))
    sc.render.resolution_y = int(cfg.get("height", 1280))
    sc.render.resolution_percentage = 100
    sc.render.fps = int(cfg.get("fps", 30))
    sc.render.image_settings.file_format = "PNG"

    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = -0.28

    sc.eevee.taa_render_samples = int(cfg.get("samples", 16))
    if hasattr(sc.eevee, "use_raytracing"):
        sc.eevee.use_raytracing = False
    if hasattr(sc.eevee, "use_volumetric_shadows"):
        sc.eevee.use_volumetric_shadows = False
    if hasattr(sc.eevee, "shadow_resolution_scale"):
        sc.eevee.shadow_resolution_scale = 0.5

    # Vibrant Roblox sunny blue sky (not pale washed-out grey!)
    world = bpy.data.worlds.new("XenostDaylightWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.16, 0.54, 0.98, 1.0)
        bg.inputs[1].default_value = 0.42

    # Warm crisp afternoon Sun (casts clean diagonal shadows & makes colors pop!)
    sun_data = bpy.data.lights.new("SunKey", type="SUN")
    sun_data.energy = 1.55
    sun_data.color = (1.0, 0.94, 0.84)
    sun_obj = bpy.data.objects.new("SunKey", sun_data)
    sc.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (0.72, 0.28, -0.58)

    # Gentle cool sky fill (keeps faces readable without bleaching the house or driveway!)
    fill_data = bpy.data.lights.new("FrontFill", type="AREA")
    fill_data.energy = 26
    fill_data.size = 4.5
    fill_data.color = (0.84, 0.92, 1.0)
    fill_obj = bpy.data.objects.new("FrontFill", fill_data)
    sc.collection.objects.link(fill_obj)
    fill_obj.location = (-0.8, -3.8, 2.8)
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


def animate_episode(hero, brother, gf, world_objs, car, props, cam, cdata, tgt):
    # Initial visibility at frame 1
    key_pose_loc_rot(car["shell_red"], 1, scale=(1, 1, 1), interp="CONSTANT")
    key_pose_loc_rot(car["shell_tin"], 1, scale=(0.001, 0.001, 0.001), interp="CONSTANT")
    key_pose_loc_rot(car["shell_pink"], 1, scale=(0.001, 0.001, 0.001), interp="CONSTANT")
    key_pose_loc_rot(car["body_holder"], 1, loc=(0, 0, 0), rot=(0, 0, 0), interp="CONSTANT")
    key_pose_loc_rot(car["bumper"], 1, loc=(0, -1.70, 0.36), rot=(0, 0, 0), interp="CONSTANT")
    for wk, wloc in car["wheel_specs"].items():
        key_pose_loc_rot(car["wheels"][wk], 1, loc=wloc, rot=(0, 0, 0), interp="CONSTANT")

    for obj in [props["sponge"], props["tossed_sponge"], props["brush"], props["spray_bro"], props["spray_hero"], props["plunger"], props["grounded_sign"]] + props["sparks"] + props["pink_puffs"]:
        key_pose_loc_rot(obj, 1, scale=(0.001, 0.001, 0.001), interp="CONSTANT")

    key_pose_loc_rot(world_objs["door_pivot"], 1, rot=(0, 0, 0), interp="CONSTANT")

    # ---------- EXACT AUDIO-SYNCED CHOREOGRAPHY (ALL 9 FIXES APPLIED) ----------

    # 1. S01 (0.00 - 1.85s): Narrator & Brother turned 45 deg toward each other and the red car!
    hero.place(sec(0.0), (0.65, 0.15, 0.0), rot_z=0.785)      # +45 deg toward Brother
    brother.place(sec(0.0), (1.60, 0.28, 0.0), rot_z=-0.785)  # -45 deg toward Hero & red car
    gf.place(sec(0.0), (2.40, -5.20, 0.0), rot_z=math.pi)     # Waiting down on sidewalk
    hero.pose(sec(0.0), "flex", talk_end=sec(1.75), snap=False)
    brother.pose(sec(0.0), "idle", snap=False)
    gf.pose(sec(0.0), "idle", snap=False)

    # 1. S02 (1.85 - 4.45s): Narrator & Brother turned 45 deg toward each other (Hero hands sponge to Brother)
    hero.place(sec(1.85), (0.72, -0.35, 0.0), rot_z=0.785)
    brother.place(sec(1.85), (1.78, -0.35, 0.0), rot_z=-0.785)
    hero.pose(sec(1.90), "hold_r", talk_end=sec(4.20))
    brother.pose(sec(1.90), "idle")
    pop_visible(props["sponge"], sec(1.95), frame_off=sec(4.45), target_scale=(1, 1, 1))

    # 2. S03 (4.45 - 5.80s): Front door opens 90 degrees (-pi/2 outward on left hinge) while Narrator enters facing the door!
    key_pose_loc_rot(world_objs["door_pivot"], sec(4.45), rot=(0, 0, 0), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(4.75), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(5.65), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(5.85), rot=(0, 0, 0), interp="BEZIER")
    hero.walk(sec(4.45), sec(5.65), (1.68, 1.45, 0.0), (1.68, 3.85, 0.0), rot_z=math.pi, step_up_y=2.45, step_up_z=0.40)
    hero.place(sec(5.78), (1.68, 5.10, 0.40), rot_z=math.pi)
    brother.place(sec(4.45), (-2.65, 0.45, 0.0), rot_z=-0.55)
    brother.pose(sec(4.50), "idle")

    # 3. S04 (5.80 - 10.25s): Yellow sponge flies off to the LEFT + Brother's right arm & wire brush lowered directly onto car hood surface!
    brother.place(sec(5.80), (0.08, -0.18, 0.0), rot_z=-1.65)  # Close beside hood facing straight onto it
    brother.pose(sec(5.85), "hold_r")

    # Yellow sponge tossed high and flying off to the LEFT (clearly visible above left side of car at preview frame 240 = 7.97s!)
    pop_visible(props["tossed_sponge"], sec(5.90), frame_off=sec(9.20), target_scale=(1, 1, 1))
    key_pose_loc_rot(props["tossed_sponge"], sec(5.95), loc=(0.15, -0.15, 1.25), rot=(0.0, 0.0, 0.0), interp="BEZIER")
    key_pose_loc_rot(props["tossed_sponge"], sec(7.10), loc=(-0.70, -0.35, 2.35), rot=(1.6, 2.0, 1.2), interp="BEZIER")
    key_pose_loc_rot(props["tossed_sponge"], sec(8.00), loc=(-1.40, -0.45, 2.00), rot=(3.0, 3.6, 2.4), interp="BEZIER")
    key_pose_loc_rot(props["tossed_sponge"], sec(9.15), loc=(-2.45, -0.60, 0.12), rot=(5.0, 5.4, 3.8), interp="BEZIER")

    # Large silver wire brush lowered directly onto the car hood surface (r_arm X = -0.86 rad) scrubbing back-and-forth!
    pop_visible(props["brush"], sec(6.40), frame_off=sec(10.25), target_scale=(1, 1, 1))
    for idx, f in enumerate(range(sec(6.45), sec(10.15), 5)):
        yaw_scrub = 0.28 if (idx % 2 == 0) else -0.28
        key_pose_loc_rot(brother.pivots["r_arm"], f, rot=(-0.86, yaw_scrub, 0.0), interp="BEZIER")
    for i, sp in enumerate(props["sparks"]):
        f_sp = sec(6.70) + (i % 5) * 8
        pop_visible(sp, f_sp, frame_off=sec(10.20), target_scale=(1, 1, 1))
        a = (i / len(props["sparks"])) * math.tau
        key_pose_loc_rot(sp, f_sp, loc=(-0.75, 0.15, 0.90), interp="BEZIER")
        key_pose_loc_rot(sp, f_sp + 10, loc=(-0.75 + math.cos(a) * 0.65, 0.15 + math.sin(a) * 0.55, 1.38), interp="BEZIER")
    # Paint turns into scratched bare metal at 7.80s
    key_pose_loc_rot(car["shell_red"], sec(7.79), scale=(1, 1, 1), interp="CONSTANT")
    key_pose_loc_rot(car["shell_red"], sec(7.80), scale=(0.001, 0.001, 0.001), interp="CONSTANT")
    key_pose_loc_rot(car["shell_tin"], sec(7.79), scale=(0.001, 0.001, 0.001), interp="CONSTANT")
    key_pose_loc_rot(car["shell_tin"], sec(7.80), scale=(1, 1, 1), interp="CONSTANT")

    # 4. S05 (10.25 - 12.80s): 15 tiny fast-fading pink mist particles (radius 0.08) streaming onto the car!
    brother.place(sec(10.25), (0.55, -0.15, 0.0), rot_z=-1.35)
    brother.pose(sec(10.30), "hold_r")
    pop_visible(props["spray_bro"], sec(10.30), frame_off=sec(12.80), target_scale=(1, 1, 1))
    rng_mist = random.Random(77)
    for i, pf in enumerate(props["pink_puffs"]):
        f_start = sec(10.35) + i * 4
        f_end = min(sec(12.78), f_start + 12)
        key_pose_loc_rot(pf, max(1, f_start - 1), scale=(0.001, 0.001, 0.001), interp="CONSTANT")
        key_pose_loc_rot(pf, f_start, loc=(0.05, -0.05, 1.15), scale=(1.0, 1.0, 1.0), interp="BEZIER")
        tx = -0.85 + rng_mist.uniform(-0.35, 0.35)
        ty = 0.25 + rng_mist.uniform(-0.45, 0.45)
        tz = 0.95 + rng_mist.uniform(-0.18, 0.28)
        key_pose_loc_rot(pf, f_start + 5, loc=((0.05 + tx) * 0.5, (-0.05 + ty) * 0.5, (1.15 + tz) * 0.5), scale=(1.1, 1.1, 1.1), interp="BEZIER")
        key_pose_loc_rot(pf, f_end, loc=(tx, ty, tz), scale=(0.001, 0.001, 0.001), interp="BEZIER")
    # Car body turns NEON PINK at 11.10s
    key_pose_loc_rot(car["shell_tin"], sec(11.09), scale=(1, 1, 1), interp="CONSTANT")
    key_pose_loc_rot(car["shell_tin"], sec(11.10), scale=(0.001, 0.001, 0.001), interp="CONSTANT")
    key_pose_loc_rot(car["shell_pink"], sec(11.09), scale=(0.001, 0.001, 0.001), interp="CONSTANT")
    key_pose_loc_rot(car["shell_pink"], sec(11.10), scale=(1, 1, 1), interp="CONSTANT")

    # 5. S06 (12.80 - 15.05s): Brother right against hood gripping the wooden plunger handle directly with both hands!
    # Plunger at car local (0.40, -0.98, 0.88) -> world (-1.01, -0.01, 0.88); Brother at (-0.48, -0.20, 0.0) (0.56m away!)
    brother.place(sec(12.80), (-0.48, -0.20, 0.0), rot_z=-1.92, lean_x=-0.14)
    brother.pose(sec(12.85), "hold_both")
    key_pose_loc_rot(brother.pivots["l_arm"], sec(12.86), rot=(-1.48, 0.18, 0.0), interp="BEZIER")
    key_pose_loc_rot(brother.pivots["r_arm"], sec(12.86), rot=(-1.48, -0.18, 0.0), interp="BEZIER")
    pop_visible(props["plunger"], sec(12.85), target_scale=(1, 1, 1))
    for idx, f in enumerate(range(sec(12.90), sec(15.00), 6)):
        lean = -0.18 if (idx % 2 == 0) else -0.08
        brother.place(f, (-0.48, -0.20, 0.0), rot_z=-1.92, lean_x=lean, interp="BEZIER")
        wob = 0.14 if (idx % 2 == 0) else -0.10
        key_pose_loc_rot(props["plunger"], f, rot=(0.0, wob, 0.0), interp="BEZIER")
    key_pose_loc_rot(props["plunger"], sec(15.05), rot=(0.04, 0.0, 0.0), interp="CONSTANT")

    # 2. S07 (15.05 - 16.40s): Front door opens 90 degrees (-pi/2) as Narrator exits with ARMS RAISED IN SHOCK looking toward the pink car!
    key_pose_loc_rot(world_objs["door_pivot"], sec(15.05), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(16.25), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(16.45), rot=(0, 0, 0), interp="BEZIER")
    hero.place(sec(15.05), (1.68, 3.25, 0.40), rot_z=-0.55)
    hero.place(sec(15.55), (1.58, 2.25, 0.0), rot_z=-0.65, interp="LINEAR")
    hero.place(sec(16.30), (1.45, 1.55, 0.0), rot_z=-0.72, interp="LINEAR")
    hero.pose(sec(15.08), "panic")  # Arms raised in shock!
    brother.place(sec(15.05), (0.65, -0.85, 0.0), rot_z=0.15)
    brother.pose(sec(15.10), "idle")

    # 6. S08 (16.40 - 18.15s): Detach all 4 wheels completely (lay FLAT on ground rotated 90 deg) + drop pink chassis onto driveway floor!
    hero.place(sec(16.40), (0.85, -1.15, 0.0), rot_z=-0.45)
    brother.place(sec(16.40), (1.70, -0.95, 0.0), rot_z=-0.35)
    hero.pose(sec(16.45), "panic")
    brother.pose(sec(16.45), "idle")
    # Drop pink car body flush onto the concrete driveway (z = -0.29 puts bottom of chassis at z = 0.00!)
    key_pose_loc_rot(car["body_holder"], sec(16.40), loc=(0, 0, 0), rot=(0, 0, 0), interp="BEZIER")
    key_pose_loc_rot(car["body_holder"], sec(16.68), loc=(0, 0, -0.29), rot=(0.02, -0.02, 0), interp="BEZIER")
    key_pose_loc_rot(car["bumper"], sec(16.40), loc=(0, -1.70, 0.36), rot=(0, 0, 0), interp="BEZIER")
    key_pose_loc_rot(car["bumper"], sec(16.75), loc=(0.05, -2.02, 0.11), rot=(0.22, 0.06, 0.10), interp="BEZIER")
    # All 4 wheels detach and lay 90 DEGREES FLAT (rot_y = pi/2, z = 0.12) on the ground beside the car!
    wheel_flat_targets = {
        "FL": ((-1.65, -1.55, 0.12), (0.0, math.pi / 2, 0.35)),
        "FR": ((1.45, -1.55, 0.12),  (0.0, math.pi / 2, -0.25)),
        "RL": ((-1.65, 1.35, 0.12),  (0.0, math.pi / 2, 0.60)),
        "RR": ((1.45, 1.25, 0.12),   (0.0, math.pi / 2, -0.50)),
    }
    for wk, wloc in car["wheel_specs"].items():
        tloc, trot = wheel_flat_targets[wk]
        key_pose_loc_rot(car["wheels"][wk], sec(16.40), loc=wloc, rot=(0, 0, 0), interp="BEZIER")
        key_pose_loc_rot(car["wheels"][wk], sec(17.15), loc=tloc, rot=trot, interp="BEZIER")

    # 7. S09 (18.15 - 19.45s): Girlfriend enters from the SIDEWALK/STREET (walking up driveway from y = -4.5 toward y = -1.75)!
    gf.walk(sec(18.15), sec(19.35), (2.20, -4.55, 0.0), (1.95, -1.75, 0.0), rot_z=2.85)
    gf.place(sec(19.40), (1.95, -1.75, 0.0), rot_z=-0.65)
    gf.pose(sec(19.42), "crossed")
    hero.place(sec(18.15), (0.90, -1.55, 0.0), rot_z=0.35)
    brother.place(sec(18.15), (-0.05, -1.75, 0.0), rot_z=0.45)

    # 7. S10 (19.45 - 21.85s): Brother shoves spray paint into Hero's right hand while GF faces clearly forward from right!
    brother.place(sec(19.45), (-0.05, -1.75, 0.0), rot_z=0.65)
    hero.place(sec(19.45), (0.95, -1.55, 0.0), rot_z=-0.10)
    gf.place(sec(19.45), (2.05, -1.75, 0.0), rot_z=-0.15)
    hero.pose(sec(19.50), "hold_r")
    brother.pose(sec(19.50), "point", talk_end=sec(21.80))
    gf.pose(sec(19.50), "crossed")
    pop_visible(props["spray_hero"], sec(19.65), frame_off=sec(23.40), target_scale=(1, 1, 1))

    # 7. S11 (21.85 - 23.35s): MEDIUM SHOT — Brother pointing at Narrator (holding pink spray can + left arm raised wide in shock) with GF facing forward & ruined pink car behind!
    brother.place(sec(21.85), (-0.15, -2.25, 0.0), rot_z=0.65)
    hero.place(sec(21.85), (0.95, -1.45, 0.0), rot_z=-0.12)
    gf.place(sec(21.85), (1.95, -1.15, 0.0), rot_z=-0.12)
    brother.pose(sec(21.90), "point", talk_end=sec(23.30))
    hero.pose(sec(21.90), "panic_hold_r")
    gf.pose(sec(21.90), "crossed")

    # 8. S12 (23.35 - 25.05s): "GROUNDED: 1 MONTH!" sign on Hero's RIGHT side (never blocks his body or face!) + SAD expression!
    hero.place(sec(23.35), (1.35, -0.35, 0.0), rot_z=0.0)
    brother.place(sec(23.35), (7.5, 0.5, 0.0), rot_z=0.0)
    gf.place(sec(23.35), (8.5, 0.5, 0.0), rot_z=0.0)
    hero.pose(sec(23.40), "idle", talk_end=sec(25.00))
    pop_visible(props["grounded_sign"], sec(23.40), frame_off=sec(25.05), target_scale=(1, 1, 1))

    # 9. S13 - S14 (25.05 - 27.27s): Narrator standing next to broken pink car on driveway in a MEDIUM SHOT (no empty car or extreme close-up!)
    hero.place(sec(25.05), (0.55, -0.55, 0.0), rot_z=-0.20)
    hero.pose(sec(25.10), "explain", talk_end=sec(26.10))
    hero.place(sec(26.15), (0.55, -0.55, 0.0), rot_z=0.0)
    hero.pose(sec(26.20), "shrug", talk_end=sec(27.15))

    # ---------- NON-STOP XENOST FACE SWAPS ----------
    hero.set_faces([
        (sec(0.0), "smile"),
        (sec(1.85), "cool"),
        (sec(15.05), "shocked"),
        (sec(16.40), "shocked"),
        (sec(17.10), "roar"),
        (sec(19.45), "nervous"),
        (sec(21.85), "shocked"),
        (sec(23.35), "sad"),
        (sec(25.05), "sad"),
        (sec(26.15), "disbelief"),
    ])
    brother.set_faces([
        (sec(0.0), "smirk"),
        (sec(4.45), "evil"),
        (sec(6.40), "laugh"),
        (sec(10.25), "evil"),
        (sec(12.80), "surprised"),
        (sec(13.60), "nervous"),
        (sec(19.45), "evil"),
        (sec(21.85), "angry"),
    ])
    gf.set_faces([
        (sec(0.0), "smile"),
        (sec(18.15), "surprised"),
        (sec(19.40), "angry"),
        (sec(21.85), "angry"),
    ])

    # ---------- 14 PROPERLY FRAMED XENOST SHOTS (ALL 9 FIXES APPLIED) ----------
    # (s0, s1, cam0, cam1, tgt0, tgt1, lens0, lens1, shake)
    shots = [
        (0.00,  1.85,  (0.05, -5.35, 1.55), (0.05, -4.85, 1.50), (-0.15, 0.55, 0.92), (-0.10, 0.55, 0.92), 24, 26, 0.0),   # S01 WIDE: Red car + Hero & Bro at 45 deg
        (1.85,  4.45,  (1.25, -3.75, 1.40), (1.25, -3.35, 1.40), (1.25, -0.35, 1.05), (1.25, -0.35, 1.05), 28, 31, 0.0),   # S02 MEDIUM 2-SHOT: Hero & Bro at 45 deg
        (4.45,  5.80,  (1.65, -1.85, 1.50), (1.65, -1.35, 1.50), (1.65, 3.10, 1.20),  (1.65, 3.45, 1.20),  26, 29, 0.0),   # S03 MEDIUM-WIDE: Door open 90 deg, Hero enters
        (5.80,  10.25, (0.20, -4.45, 1.55), (0.10, -4.05, 1.52), (-0.25, 0.45, 1.15), (-0.30, 0.45, 1.15), 24, 26, 0.03),  # S04 MEDIUM-WIDE: Sponge flying + silver brush scrubbing
        (10.25, 12.80, (0.25, -4.15, 1.48), (0.15, -3.70, 1.45), (-0.35, 0.55, 0.95), (-0.40, 0.55, 0.95), 25, 28, 0.0),   # S05 MEDIUM-WIDE: 15 tiny pink mist particles
        (12.80, 15.05, (0.15, -4.15, 1.48), (0.05, -3.75, 1.46), (-0.65, 0.15, 1.05), (-0.65, 0.15, 1.05), 26, 29, 0.0),   # S06 MEDIUM-WIDE: Bro leaning back gripping plunger
        (15.05, 16.40, (1.55, -2.05, 1.48), (1.55, -1.65, 1.48), (1.55, 2.35, 1.15),  (1.50, 2.05, 1.15),  26, 29, 0.0),   # S07 MEDIUM: Door open 90 deg, Hero exits shocked
        (16.40, 18.15, (0.25, -5.25, 1.62), (0.25, -4.75, 1.58), (0.05, 0.25, 0.85),  (0.05, 0.25, 0.85),  23, 25, 0.12),  # S08 WIDE: 4 flat detached wheels + dropped chassis
        (18.15, 19.45, (0.45, -6.25, 1.55), (0.65, -5.75, 1.50), (2.05, -3.20, 1.05), (1.95, -2.35, 1.05), 26, 29, 0.0),   # S09 MEDIUM-WIDE: GF entering from sidewalk/street
        (19.45, 21.85, (0.90, -5.45, 1.45), (0.90, -4.95, 1.42), (0.90, -1.65, 1.02), (0.90, -1.65, 1.02), 24, 26, 0.0),   # S10 WIDE 3-SHOT: Bro + Hero(can) + GF
        (21.85, 23.35, (0.35, -5.65, 1.48), (0.40, -5.20, 1.45), (0.45, -1.25, 1.08), (0.50, -1.25, 1.08), 25, 28, 0.02),  # S11 MEDIUM SHOT: Bro pointing at Hero, GF + pink car behind
        (23.35, 25.05, (1.85, -4.15, 1.38), (1.85, -3.75, 1.38), (1.85, -0.35, 1.05), (1.85, -0.35, 1.05), 26, 29, 0.0),   # S12 MEDIUM: Sad Hero + GROUNDED sign on his right
        (25.05, 26.15, (-0.15, -4.75, 1.45),(-0.15, -4.40, 1.42),(-0.20, 0.25, 0.92), (-0.20, 0.25, 0.92), 25, 27, 0.0),   # S13 MEDIUM SHOT: Hero beside broken pink car
        (26.15, 27.27, (0.20, -3.35, 1.40), (0.26, -3.05, 1.40), (0.25, -0.35, 1.05), (0.28, -0.35, 1.05), 31, 34, 0.0),   # S14 CLOSER MEDIUM SHOT: Hero shrugging beside broken pink car (CTA)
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
    world_objs = build_suburban_driveway()

    hero = ActorRig("Hero", build_hero_red(), target_height=1.85)
    brother = ActorRig("Brother", build_hero_brother(location=(0, 0, 0), rot_z=0.0, default_face="smirk", name="HeroBrother"), target_height=1.90)
    gf = ActorRig("GF", build_hero_gf(location=(0, 0, 0), rot_z=0.0, default_face="smile", name="HeroGF"), target_height=1.78)
    # Shift ONLY GF's blonde hair mesh(es) 0.15 units backward (away from her -Y face) without rotating her body!
    bpy.context.view_layer.update()
    face_objs = set()
    for fv in gf.face_map.values():
        if isinstance(fv, (list, tuple)):
            face_objs.update(fv)
        elif fv is not None:
            face_objs.add(fv)
    hair_keywords = ("hair", "bang", "strand", "lock", "wig", "fringe", "ponytail", "curl")
    # In gf.root space, front face is -Y, so backward behind her face is +Y = (0, 0.15, 0)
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

    car = build_sports_car()
    props = build_props(hero, brother, car)
    cam, cdata, tgt = build_camera()
    animate_episode(hero, brother, gf, world_objs, car, props, cam, cdata, tgt)

    sc = bpy.context.scene
    sc.frame_start = 1
    sc.frame_end = int(cfg.get("frames", 818))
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
