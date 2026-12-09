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
TEX_DIR = "/tmp/ep2_tex"
os.makedirs(TEX_DIR, exist_ok=True)


def sec(s):
    return max(1, int(round(s * FPS)) + 1)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def shade_smooth(obj):
    if obj and obj.type == "MESH" and obj.data:
        for poly in obj.data.polygons:
            poly.use_smooth = True


def make_mat(name, rgba, rough=0.45, metallic=0.0, emit=0.0):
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


def make_image_mat(name, img_path, emit=0.42):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(img_path)
    bsdf.inputs["Roughness"].default_value = 0.5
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


def render_sign_png(filename, lines, bg=(255, 252, 235), border=(30, 30, 35), colors=None, size=(1024, 640), arrow_left=False):
    path = os.path.join(TEX_DIR, filename)
    img = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(img)
    W, H = size
    d.rectangle([12, 12, W - 12, H - 12], outline=border, width=22)
    n = len(lines)
    y_step = (H - (170 if arrow_left else 90)) // max(1, n)
    for i, (txt, fsize) in enumerate(lines):
        font = load_font(fsize)
        col = colors[i] if (colors and i < len(colors)) else (20, 20, 25)
        bbox = d.textbbox((0, 0), txt, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x = (W - tw) // 2
        y = 45 + i * y_step + max(0, (y_step - th) // 2)
        d.text((x + 4, y + 4), txt, font=font, fill=(210, 210, 210))
        d.text((x, y), txt, font=font, fill=col)
    if arrow_left:
        ay = H - 95
        d.polygon([(140, ay), (260, ay - 55), (260, ay - 22), (860, ay - 22), (860, ay + 22), (260, ay + 22), (260, ay + 55)], fill=(230, 30, 30), outline=(20, 20, 20))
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


def add_cyl(name, loc, rad, depth, mat, rot=(0, 0, 0), verts=24, parent=None, smooth=False):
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
    key_pose_loc_rot(obj, frame_on, scale=(target_scale[0] * 1.18, target_scale[1] * 1.18, target_scale[2] * 1.18), interp="BEZIER")
    key_pose_loc_rot(obj, frame_on + 4, scale=target_scale, interp="BEZIER")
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
        self.raw_limbs = {"l_arm": None, "r_arm": None, "l_leg": None, "r_leg": None}
        self._discover_limbs()

        # Wrap every limb + head in an exact shoulder/hip/neck pivot so limbs NEVER detach!
        self.pivots = {}
        for k, o in self.raw_limbs.items():
            if o is not None:
                self.pivots[k] = self._make_joint_pivot(k, o, is_head=False)
        if self.head_group is not None:
            self.pivots["head"] = self._make_joint_pivot("head", self.head_group, is_head=True)

    def _discover_limbs(self):
        candidates = list(self.raw_root.children)
        for o in candidates:
            nm = o.name.lower()
            if o == self.head_group:
                continue
            if "arm" in nm or "sleeve" in nm:
                if "left" in nm or "_l" in nm or nm.endswith("l"):
                    self.raw_limbs["l_arm"] = o
                elif "right" in nm or "_r" in nm or nm.endswith("r"):
                    self.raw_limbs["r_arm"] = o
            elif "leg" in nm or "pant" in nm:
                if "left" in nm or "_l" in nm or nm.endswith("l"):
                    self.raw_limbs["l_leg"] = o
                elif "right" in nm or "_r" in nm or nm.endswith("r"):
                    self.raw_limbs["r_leg"] = o

        if any(v is None for v in self.raw_limbs.values()):
            for o in candidates:
                if o == self.head_group or o in self.raw_limbs.values():
                    continue
                mn, mx = world_bbox(o)
                if mn.x > 1e8:
                    continue
                cx = (mn.x + mx.x) * 0.5
                cz = (mn.z + mx.z) * 0.5
                if abs(cx) < 0.14:
                    continue
                if cz > self.height * 0.45:
                    key = "r_arm" if cx < 0 else "l_arm"
                else:
                    key = "r_leg" if cx < 0 else "l_leg"
                if self.raw_limbs[key] is None:
                    self.raw_limbs[key] = o

    def _make_joint_pivot(self, key, obj, is_head=False):
        bpy.context.view_layer.update()
        mn, mx = world_bbox(obj)
        if mn.x > 1e8:
            return None
        cx = (mn.x + mx.x) * 0.5
        cy = (mn.y + mx.y) * 0.5
        if is_head:
            jz = mn.z + 0.02
        else:
            # Top of arm/leg = shoulder/hip socket
            jz = mx.z - (mx.z - mn.z) * 0.14

        pivot = bpy.data.objects.new(f"{self.name}_{key}_Pivot", None)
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

    def pose(self, frame, style="idle", talk_end=None):
        # Clean shoulder/hip rotations in character space (facing -Y):
        # -X = swing arm forward/up; -Y (l_arm) / +Y (r_arm) = spread outward
        presets = {
            "idle":      {"l_arm": (0.0, -0.05, 0.0),   "r_arm": (0.0, 0.05, 0.0),    "l_leg": (0, 0, 0),     "r_leg": (0, 0, 0),     "head": (0, 0, 0)},
            "point":     {"l_arm": (-1.35, -0.08, 0.0), "r_arm": (0.05, 0.06, 0.0),   "l_leg": (0, 0, 0),     "r_leg": (0, 0, 0),     "head": (-0.06, 0, 0.12)},
            "flex":      {"l_arm": (-2.35, -0.25, 0.0), "r_arm": (-2.35, 0.25, 0.0),  "l_leg": (0, -0.04, 0), "r_leg": (0, 0.04, 0),  "head": (-0.10, 0, 0)},
            "shove":     {"l_arm": (-1.25, 0.12, 0.0),  "r_arm": (-1.25, -0.12, 0.0), "l_leg": (0.10, 0, 0),  "r_leg": (-0.10, 0, 0), "head": (0.16, 0, 0)},
            "panic":     {"l_arm": (-2.65, -0.22, 0.0), "r_arm": (-2.65, 0.22, 0.0),  "l_leg": (0.12, 0, 0),  "r_leg": (-0.12, 0, 0), "head": (-0.12, 0, 0)},
            "yell":      {"l_arm": (-1.65, -0.28, 0.0), "r_arm": (-1.55, 0.28, 0.0),  "l_leg": (0.08, 0, 0),  "r_leg": (-0.08, 0, 0), "head": (-0.08, 0, 0)},
            "hold_sign": {"l_arm": (-1.40, 0.12, 0.0),  "r_arm": (-1.40, -0.12, 0.0), "l_leg": (0, 0, 0),     "r_leg": (0, 0, 0),     "head": (0, 0, -0.08)},
            "explain":   {"l_arm": (-1.05, -0.35, 0.0), "r_arm": (-1.05, 0.35, 0.0),  "l_leg": (0, 0, 0),     "r_leg": (0, 0, 0),     "head": (0.05, 0, 0.12)},
            "wash":      {"l_arm": (-0.95, 0.14, 0.0),  "r_arm": (-0.80, -0.14, 0.0), "l_leg": (0, 0, 0),     "r_leg": (0, 0, 0),     "head": (0.20, 0, 0)},
            "crossed":   {"l_arm": (-0.85, 0.38, 0.0),  "r_arm": (-0.85, -0.38, 0.0), "l_leg": (0, 0, 0),     "r_leg": (0, 0, 0),     "head": (0.05, 0, 0)},
        }
        p = presets.get(style, presets["idle"])
        for k in ("l_arm", "r_arm", "l_leg", "r_leg"):
            pv = self.pivots.get(k)
            if pv:
                key_pose_loc_rot(pv, frame, rot=p[k], interp="BEZIER")
        hp = self.pivots.get("head")
        if hp:
            dh = p["head"]
            key_pose_loc_rot(hp, frame, rot=dh, interp="BEZIER")
            if talk_end and talk_end > frame + 10:
                step = 8
                f = frame + step
                flip = 1
                while f < talk_end:
                    key_pose_loc_rot(
                        hp,
                        f,
                        rot=(dh[0] + 0.08 * flip, dh[1], dh[2] + 0.05 * flip),
                        interp="BEZIER",
                    )
                    flip *= -1
                    f += step

    def walk(self, f0, f1, p0, p1, rot_z):
        steps = max(2, (f1 - f0) // 6)
        for i in range(steps + 1):
            t = i / steps
            f = int(round(f0 + t * (f1 - f0)))
            x = p0[0] + (p1[0] - p0[0]) * t
            y = p0[1] + (p1[1] - p0[1]) * t
            bob = abs(math.sin(i * math.pi * 0.5)) * 0.07
            self.place(f, (x, y, bob), rot_z=rot_z, lean_x=0.05, interp="LINEAR")
            sw = 0.50 * (1 if i % 2 == 0 else -1) if i < steps else 0.0
            for k, sign in (("l_leg", 1), ("r_leg", -1), ("l_arm", -0.65), ("r_arm", 0.65)):
                pv = self.pivots.get(k)
                if pv:
                    key_pose_loc_rot(pv, f, rot=(sw * sign, 0.0, 0.0), interp="BEZIER")


def build_kitchen():
    m_orange = make_mat("FloorOrange", (0.90, 0.38, 0.06), rough=0.38)
    m_cream = make_mat("FloorCream", (0.98, 0.96, 0.90), rough=0.35)
    m_wall = make_mat("WallButter", (0.98, 0.93, 0.79), rough=0.65)
    m_ceil = make_mat("CeilingWhite", (0.96, 0.96, 0.98), rough=0.7)
    m_cab = make_mat("CabinetWhite", (0.95, 0.96, 0.98), rough=0.3)
    m_wood = make_mat("CounterWood", (0.68, 0.44, 0.22), rough=0.38)
    m_metal = make_mat("Steel", (0.72, 0.75, 0.80), rough=0.22, metallic=0.65)
    m_dark_metal = make_mat("DarkSteel", (0.14, 0.15, 0.18), rough=0.3, metallic=0.5)
    m_red = make_mat("BrightRed", (0.92, 0.12, 0.10), rough=0.3)
    m_glow_orange = make_mat("GlowHeat", (1.0, 0.35, 0.05), rough=0.2, emit=3.5)
    m_sky = make_mat("WindowSky", (0.35, 0.76, 1.0), rough=1.0, emit=1.1)
    m_grass = make_mat("WindowGrass", (0.24, 0.78, 0.26), rough=1.0, emit=0.6)
    m_door = make_mat("FrontDoor", (0.52, 0.30, 0.14), rough=0.4)
    m_knob = make_mat("KnobGold", (0.95, 0.78, 0.22), rough=0.2, metallic=0.8)
    m_trim = make_mat("TrimWhite", (0.98, 0.98, 1.0), rough=0.4)

    tile = 0.9
    for ix in range(-5, 5):
        for iy in range(-5, 4):
            mat = m_orange if ((ix + iy) % 2 == 0) else m_cream
            add_box(f"Tile_{ix}_{iy}", (ix * tile + 0.45, iy * tile + 0.45, -0.05), (tile, tile, 0.1), mat)

    add_box("BackWall", (0, 3.25, 1.9), (9.2, 0.18, 3.9), m_wall)
    add_box("LeftWall", (-4.4, -0.5, 1.9), (0.18, 8.2, 3.9), m_wall)
    add_box("RightWallFront", (4.4, -2.5, 1.9), (0.18, 4.0, 3.9), m_wall)
    add_box("RightWallBack", (4.4, 2.35, 1.9), (0.18, 2.1, 3.9), m_wall)
    add_box("RightWallTop", (4.4, 0.4, 3.35), (0.18, 1.9, 1.0), m_wall)
    add_box("Ceiling", (0, -0.5, 3.85), (9.2, 8.2, 0.12), m_ceil)

    # Door opens OUTWARD (+1.65 rad) so characters walk cleanly through doorway!
    door_pivot = bpy.data.objects.new("DoorPivot", None)
    bpy.context.scene.collection.objects.link(door_pivot)
    door_pivot.location = (4.3, 1.3, 0.0)
    add_box("FrontDoorMesh", (0, -0.88, 1.42), (0.12, 1.72, 2.82), m_door, parent=door_pivot)
    add_sphere("DoorKnob", (-0.11, -1.52, 1.25), 0.07, m_knob, parent=door_pivot)

    add_box("WinFrame", (-4.28, 0.6, 2.15), (0.10, 2.1, 1.45), m_trim)
    add_box("WinSky", (-4.31, 0.6, 2.30), (0.04, 1.88, 0.95), m_sky)
    add_box("WinGrass", (-4.31, 0.6, 1.66), (0.04, 1.88, 0.34), m_grass)
    add_box("WinMullV", (-4.24, 0.6, 2.15), (0.08, 0.06, 1.35), m_trim)
    add_box("WinMullH", (-4.24, 0.6, 2.15), (0.08, 1.95, 0.06), m_trim)

    add_box("CounterLeft", (-2.1, 2.6, 0.48), (3.1, 1.1, 0.96), m_cab)
    add_box("CounterRight", (2.1, 2.6, 0.48), (3.1, 1.1, 0.96), m_cab)
    add_box("CounterTopLeft", (-2.1, 2.58, 0.99), (3.18, 1.18, 0.08), m_wood)
    add_box("CounterTopRight", (2.1, 2.58, 0.99), (3.18, 1.18, 0.08), m_wood)
    add_box("UpperCabL", (-3.1, 2.88, 2.85), (1.35, 0.55, 0.95), m_cab)
    add_box("UpperCabR", (3.1, 2.88, 2.85), (1.35, 0.55, 0.95), m_cab)

    add_box("SinkBasin", (2.25, 2.55, 1.035), (0.95, 0.65, 0.03), m_metal)
    add_cyl("FaucetStem", (2.25, 2.90, 1.24), 0.035, 0.42, m_metal, smooth=True)
    add_cyl("FaucetSpout", (2.25, 2.75, 1.42), 0.03, 0.30, m_metal, rot=(math.pi / 2, 0, 0), smooth=True)

    add_box("OvenBody", (0.0, 2.60, 0.50), (1.12, 1.08, 1.00), m_metal)
    add_box("OvenTop", (0.0, 2.60, 1.02), (1.14, 1.10, 0.05), m_dark_metal)
    for bx in (-0.30, 0.30):
        for by in (2.35, 2.82):
            add_cyl(f"Burner_{bx}_{by}", (bx, by, 1.055), 0.16, 0.02, m_glow_orange)
    oven_door = bpy.data.objects.new("OvenDoorPivot", None)
    bpy.context.scene.collection.objects.link(oven_door)
    oven_door.location = (0.0, 2.04, 0.14)
    add_box("OvenDoorMesh", (0.0, 0.0, 0.34), (0.98, 0.08, 0.68), m_dark_metal, parent=oven_door)
    add_box("OvenDoorGlass", (0.0, -0.045, 0.34), (0.74, 0.02, 0.42), m_glow_orange, parent=oven_door)
    add_box("OvenHandle", (0.0, -0.09, 0.60), (0.78, 0.05, 0.05), m_metal, parent=oven_door)

    dial_png = render_sign_png(
        "dial_9000.png",
        [("OVEN TEMP", 92), ("9000° F", 175), ("MAX DANGER!", 82)],
        bg=(28, 22, 24),
        border=(235, 45, 35),
        colors=[(255, 220, 80), (255, 65, 40), (255, 255, 255)],
        size=(1024, 560),
    )
    oven_panel = add_sign_panel("OvenTempPanel", (0.0, 3.06, 1.62), 1.32, 0.72, dial_png, backing_mat=m_dark_metal)

    toaster = bpy.data.objects.new("ToasterRoot", None)
    bpy.context.scene.collection.objects.link(toaster)
    toaster.location = (-1.35, 2.42, 1.03)
    add_box("ToasterBody", (0, 0, 0.22), (0.58, 0.36, 0.42), m_metal, parent=toaster)
    add_box("ToasterSlot1", (0, -0.06, 0.435), (0.44, 0.07, 0.02), m_glow_orange, parent=toaster)
    add_box("ToasterSlot2", (0, 0.06, 0.435), (0.44, 0.07, 0.02), m_glow_orange, parent=toaster)
    add_box("ToasterLever", (0.31, 0, 0.26), (0.08, 0.06, 0.06), m_red, parent=toaster)

    rules_png = render_sign_png(
        "rules_sign.png",
        [("KITCHEN RULES", 104), ("1. NO COOKING", 94), ("2. NO TOASTER!", 94)],
        bg=(255, 250, 210),
        border=(215, 32, 32),
        colors=[(215, 28, 28), (22, 22, 28), (22, 22, 28)],
        size=(1024, 640),
    )
    add_sign_panel("RulesSign", (-1.55, 3.12, 2.38), 2.05, 1.28, rules_png, backing_mat=m_wood)

    add_box("FireAlarmBox", (1.85, 3.11, 2.75), (0.38, 0.14, 0.44), m_red)
    alarm_bulb = add_sphere("AlarmBulb", (1.85, 3.00, 2.86), 0.11, m_glow_orange)

    return {
        "door_pivot": door_pivot,
        "oven_door": oven_door,
        "oven_panel": oven_panel,
        "toaster": toaster,
        "alarm_bulb": alarm_bulb,
    }


def build_props(brother, hero, kitchen):
    m_white = make_mat("ChefWhite", (0.98, 0.98, 1.0), rough=0.45)
    m_bread = make_mat("BreadGold", (0.86, 0.62, 0.28), rough=0.6)
    m_burnt = make_mat("BurntBlack", (0.07, 0.06, 0.06), rough=0.85)
    m_crust = make_mat("BurntCrust", (0.16, 0.12, 0.09), rough=0.8)
    m_ember = make_mat("PizzaEmber", (1.0, 0.32, 0.06), rough=0.3, emit=2.8)
    m_cheese = make_mat("RawPizzaCheese", (0.98, 0.84, 0.28), rough=0.45)
    m_pep = make_mat("Pepperoni", (0.82, 0.16, 0.12), rough=0.4)
    m_yellow = make_mat("CartoonSpark", (1.0, 0.88, 0.12), rough=0.2, emit=1.6)
    m_smoke = make_mat("CartoonSmoke", (0.84, 0.86, 0.90), rough=0.8)
    m_plate = make_mat("PlateWhite", (0.96, 0.97, 0.99), rough=0.2)
    m_bubble = make_mat("SoapBubble", (0.62, 0.88, 1.0), rough=0.1, emit=0.5)
    m_wood = make_mat("SignStick", (0.64, 0.42, 0.20), rough=0.5)

    # Smooth Chef Hat parented to Brother's head pivot (so it bobs with his head!)
    chef_hat = bpy.data.objects.new("ChefHat", None)
    bpy.context.scene.collection.objects.link(chef_hat)
    chef_hat.parent = brother.root
    chef_hat.location = (0, 0, brother.height + 0.02)
    add_cyl("ChefBand", (0, 0, 0.16), 0.30, 0.32, m_white, verts=28, parent=chef_hat, smooth=True)
    for ang in range(6):
        a = ang * math.tau / 6.0
        add_sphere(f"ChefPuff_{ang}", (math.cos(a) * 0.18, math.sin(a) * 0.18, 0.42), 0.22, m_white, parent=chef_hat, smooth=True)
    add_sphere("ChefTop", (0, 0, 0.48), 0.24, m_white, parent=chef_hat, smooth=True)

    loaf = bpy.data.objects.new("BreadLoaf", None)
    bpy.context.scene.collection.objects.link(loaf)
    add_box("LoafBase", (0, 0, 0), (0.36, 0.28, 0.62), m_bread, parent=loaf)
    add_sphere("LoafCap", (0, 0, 0.31), 0.21, m_bread, scale=(1.0, 0.8, 0.6), parent=loaf, smooth=True)

    toasts = []
    for i in range(5):
        t = add_box(f"BurntToast_{i}", (-1.35 + (i - 2) * 0.14, 2.42, 1.25), (0.28, 0.06, 0.32), m_burnt, rot=(0.2 * i, 0.3 * (i - 2), 0.4 * i))
        toasts.append(t)
    ceiling_hole = add_cyl("CeilingHole", (-1.35, 2.42, 3.78), 0.68, 0.04, m_burnt, verts=11)

    sparks = []
    for i in range(12):
        sp = add_sphere(f"Spark_{i}", (-1.35, 2.42, 2.1), 0.11, m_yellow, smooth=True)
        sparks.append(sp)

    boom_png = render_sign_png("boom_badge.png", [("BOOM!", 210)], bg=(255, 225, 35), border=(225, 30, 20), colors=[(225, 20, 15)], size=(900, 420))
    boom_badge = add_sign_panel("BoomBadge", (-1.2, 1.8, 2.65), 1.45, 0.68, boom_png)

    beep_png = render_sign_png("beep_badge.png", [("BEEP! BEEP!", 135)], bg=(255, 50, 40), border=(255, 235, 60), colors=[(255, 255, 255)], size=(960, 380))
    beep_badge = add_sign_panel("BeepBadge", (1.65, 2.65, 2.35), 1.45, 0.56, beep_png)

    raw_pizza = bpy.data.objects.new("RawPizza", None)
    bpy.context.scene.collection.objects.link(raw_pizza)
    add_cyl("RawPizzaBase", (0, 0, 0), 0.34, 0.05, m_bread, parent=raw_pizza, smooth=True)
    add_cyl("RawPizzaCheese", (0, 0, 0.03), 0.29, 0.02, m_cheese, parent=raw_pizza, smooth=True)
    for px, py in ((-0.12, 0.08), (0.11, 0.10), (0.0, -0.12), (-0.11, -0.09), (0.13, -0.06)):
        add_cyl(f"Pep_{px}_{py}", (px, py, 0.045), 0.05, 0.015, m_pep, parent=raw_pizza, smooth=True)

    rng = random.Random(42)
    pizzas = []
    pizza_targets = []
    for i in range(50):
        p = bpy.data.objects.new(f"BurntPizza_{i}", None)
        bpy.context.scene.collection.objects.link(p)
        add_cyl(f"BP_Disc_{i}", (0, 0, 0), 0.30, 0.055, m_burnt, verts=18, parent=p, smooth=True)
        add_cyl(f"BP_Rim_{i}", (0, 0, 0.02), 0.26, 0.025, m_crust, verts=16, parent=p, smooth=True)
        if i % 3 == 0:
            add_sphere(f"BP_Emb_{i}", (0.08, -0.05, 0.04), 0.04, m_ember, parent=p, smooth=True)
        if i < 24:
            ang = rng.uniform(0, math.tau)
            rad = rng.uniform(0.05, 0.85)
            tx = math.cos(ang) * rad
            ty = 0.85 + math.sin(ang) * rad * 0.75
            tz = 0.04 + (i % 7) * 0.075
        else:
            tx = rng.uniform(-2.1, 2.1)
            ty = rng.uniform(-0.6, 1.85)
            tz = 0.04 + rng.uniform(0.0, 0.14)
        rot = (rng.uniform(-0.28, 0.28), rng.uniform(-0.28, 0.28), rng.uniform(0, math.tau))
        pizzas.append(p)
        pizza_targets.append(((tx, ty, tz), rot))

    smokes = []
    smoke_locs = [(-1.8, 2.0, 3.2), (-0.4, 2.1, 3.3), (0.9, 2.0, 3.15), (1.9, 1.7, 3.25), (-0.9, 1.1, 3.35), (0.6, 0.9, 3.3)]
    for i, sl in enumerate(smoke_locs):
        s = add_sphere(f"Smoke_{i}", sl, 0.42 + (i % 2) * 0.12, m_smoke, scale=(1.3, 1.0, 0.75), smooth=True)
        smokes.append(s)

    hero_sign_png = render_sign_png(
        "hero_did_it.png",
        [("HERO", 185), ("DID IT!", 170)],
        bg=(255, 255, 255),
        border=(20, 20, 25),
        colors=[(225, 22, 22), (20, 20, 25)],
        size=(1024, 680),
        arrow_left=True,
    )
    hero_sign = bpy.data.objects.new("HeroDidItSign", None)
    bpy.context.scene.collection.objects.link(hero_sign)
    add_cyl("SignStick", (0, 0, -0.65), 0.04, 1.1, m_wood, parent=hero_sign, smooth=True)
    add_sign_panel("HeroDidItBoard", (0, 0, 0.18), 1.05, 0.70, hero_sign_png, parent=hero_sign, backing_mat=m_wood)

    dishes = bpy.data.objects.new("DishTower", None)
    bpy.context.scene.collection.objects.link(dishes)
    dishes.location = (2.25, 2.50, 1.06)
    for stack_x, count in ((-0.32, 14), (0.0, 18), (0.34, 12)):
        for j in range(count):
            add_cyl(f"Plate_{stack_x}_{j}", (stack_x + math.sin(j) * 0.02, 0, j * 0.055), 0.17, 0.035, m_plate, verts=18, parent=dishes, smooth=True)
    for b_idx, (bx, by, bz, br) in enumerate([(-0.4, -0.3, 0.6, 0.08), (0.35, -0.25, 0.9, 0.10), (-0.1, -0.35, 1.15, 0.07), (0.2, -0.4, 0.45, 0.09), (0.0, -0.2, 1.35, 0.11)]):
        add_sphere(f"Bubble_{b_idx}", (bx, by, bz), br, m_bubble, parent=dishes, smooth=True)

    return {
        "chef_hat": chef_hat,
        "loaf": loaf,
        "toasts": toasts,
        "ceiling_hole": ceiling_hole,
        "sparks": sparks,
        "boom_badge": boom_badge,
        "beep_badge": beep_badge,
        "raw_pizza": raw_pizza,
        "pizzas": pizzas,
        "pizza_targets": pizza_targets,
        "smokes": smokes,
        "hero_sign": hero_sign,
        "dishes": dishes,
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
    sc.view_settings.exposure = -0.18

    sc.eevee.taa_render_samples = int(cfg.get("samples", 8))
    if hasattr(sc.eevee, "use_raytracing"):
        sc.eevee.use_raytracing = False
    if hasattr(sc.eevee, "use_volumetric_shadows"):
        sc.eevee.use_volumetric_shadows = False
    if hasattr(sc.eevee, "shadow_resolution_scale"):
        sc.eevee.shadow_resolution_scale = 0.5

    world = bpy.data.worlds.new("BrightKitchenWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.95, 0.96, 1.0, 1.0)
        bg.inputs[1].default_value = 0.42

    for nm, loc, energy, size, col in (
        ("KeyCeiling", (0.0, -0.5, 3.55), 115, 3.2, (1.0, 0.97, 0.92)),
        ("FillFront", (-1.8, -2.6, 2.7), 65, 2.6, (0.94, 0.97, 1.0)),
        ("RimBack", (1.8, 1.5, 3.45), 55, 2.2, (1.0, 0.95, 0.88)),
    ):
        ldata = bpy.data.lights.new(nm, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = col
        lobj = bpy.data.objects.new(nm, ldata)
        sc.collection.objects.link(lobj)
        lobj.location = loc
        lobj.rotation_euler = (0.35 if "Front" in nm else 0.0, 0.0, 0.0)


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


def animate_episode(hero, brother, gf, kitchen, props, cam, cdata, tgt):
    for obj in [props["chef_hat"], props["loaf"], props["ceiling_hole"], props["boom_badge"], props["beep_badge"], props["raw_pizza"], props["hero_sign"], props["dishes"]] + props["toasts"] + props["sparks"] + props["pizzas"] + props["smokes"]:
        key_pose_loc_rot(obj, 1, scale=(0.001, 0.001, 0.001), interp="CONSTANT")

    key_pose_loc_rot(kitchen["door_pivot"], 1, rot=(0, 0, 0), interp="CONSTANT")
    key_pose_loc_rot(kitchen["oven_door"], 1, rot=(0, 0, 0), interp="CONSTANT")

    # ---------- EXACT AUDIO-LOCKED CHOREOGRAPHY ----------
    # S01 (0.0 - 2.65s): "My girlfriend left me and my brother alone for 10 minutes."
    gf.place(sec(0.0), (0.0, 0.95, 0.0), rot_z=0.0)
    hero.place(sec(0.0), (-1.10, 0.25, 0.0), rot_z=0.25)
    brother.place(sec(0.0), (1.10, 0.25, 0.0), rot_z=-0.25)
    gf.pose(sec(0.0), "idle", talk_end=sec(2.5))
    hero.pose(sec(0.0), "idle")
    brother.pose(sec(0.0), "idle")

    # S02 (2.65 - 5.55s): "She hung a giant sign in the kitchen. Rule one: no cooking."
    # Move Hero & Brother cleanly out of camera lane!
    hero.place(sec(2.65), (-2.9, 0.2, 0.0), rot_z=0.5)
    brother.place(sec(2.65), (1.8, 0.3, 0.0), rot_z=-0.5)
    gf.place(sec(2.65), (-0.45, 1.45, 0.0), rot_z=0.35)
    gf.pose(sec(2.7), "point", talk_end=sec(5.4))

    # S03 (5.55 - 7.75s): "Rule two: do not touch the toaster."
    gf.place(sec(5.55), (-0.40, 1.50, 0.0), rot_z=-0.45)
    gf.pose(sec(5.6), "point", talk_end=sec(7.6))

    # S04 (7.75 - 9.65s): "The second she walked out," -> Door swings OUTWARD (+1.65)!
    key_pose_loc_rot(kitchen["door_pivot"], sec(7.75), rot=(0, 0, 0), interp="BEZIER")
    key_pose_loc_rot(kitchen["door_pivot"], sec(8.25), rot=(0, 0, 1.65), interp="BEZIER")
    key_pose_loc_rot(kitchen["door_pivot"], sec(9.55), rot=(0, 0, 0), interp="BEZIER")
    gf.walk(sec(7.75), sec(9.35), (1.6, 0.45, 0.0), (5.0, 0.45, 0.0), rot_z=math.pi / 2)
    gf.place(sec(9.60), (6.5, 0.45, 0.0), rot_z=math.pi / 2)
    hero.place(sec(7.75), (-1.5, 0.4, 0.0), rot_z=0.75)
    brother.place(sec(7.75), (0.1, 0.6, 0.0), rot_z=0.35)
    hero.pose(sec(7.8), "idle")
    brother.pose(sec(7.8), "idle")

    # S05 (9.65 - 11.55s): "my brother put on a chef hat."
    brother.place(sec(9.65), (-0.3, 0.9, 0.0), rot_z=0.0)
    hero.place(sec(9.65), (-2.4, 0.5, 0.0), rot_z=0.55)
    pop_visible(props["chef_hat"], sec(10.0), target_scale=(1, 1, 1))
    brother.pose(sec(10.0), "flex", talk_end=sec(11.4))

    # S06 (11.55 - 14.30s): "He said, Bro, I'm making gourmet toast."
    brother.pose(sec(11.6), "explain", talk_end=sec(14.1))
    hero.pose(sec(11.6), "crossed")

    # S07 (14.30 - 17.60s): "He shoved an entire loaf of bread inside."
    brother.place(sec(14.30), (-1.35, 1.55, 0.0), rot_z=math.pi)
    hero.place(sec(14.30), (0.85, 0.85, 0.0), rot_z=-2.1)
    brother.pose(sec(14.4), "shove")
    hero.pose(sec(14.4), "crossed")
    pop_visible(props["loaf"], sec(14.35), frame_off=sec(17.60), target_scale=(1, 1, 1))
    key_pose_loc_rot(props["loaf"], sec(14.45), loc=(-1.35, 2.42, 2.05), interp="BEZIER")
    key_pose_loc_rot(props["loaf"], sec(16.20), loc=(-1.35, 2.42, 1.58), interp="BEZIER")
    key_pose_loc_rot(props["loaf"], sec(17.30), loc=(-1.35, 2.42, 1.44), interp="BEZIER")

    # S08 (17.60 - 19.95s): "The toaster started shaking like a rocket."
    brother.place(sec(17.60), (0.25, 1.45, 0.0), rot_z=-1.15)
    brother.pose(sec(17.65), "idle")
    t_obj = kitchen["toaster"]
    base_t = Vector((-1.35, 2.42, 1.03))
    for f in range(sec(17.60), sec(19.95), 2):
        amp = 0.05 + 0.07 * ((f - sec(17.60)) / max(1, sec(19.95) - sec(17.60)))
        dx = math.sin(f * 2.3) * amp
        dy = math.cos(f * 3.1) * amp * 0.6
        dz = abs(math.sin(f * 1.9)) * amp * 0.8
        key_pose_loc_rot(t_obj, f, loc=(base_t.x + dx, base_t.y + dy, base_t.z + dz), rot=(dx * 1.5, dy * 1.5, 0), interp="LINEAR")
    key_pose_loc_rot(t_obj, sec(20.05), loc=tuple(base_t), rot=(0, 0, 0), interp="CONSTANT")

    # S09 (19.95 - 23.45s): "BOOM! Five burnt slices blasted straight through the ceiling."
    brother.place(sec(19.95), (0.05, 0.95, 0.0), rot_z=-0.5)
    hero.place(sec(19.95), (1.55, 0.55, 0.0), rot_z=-0.8)
    hero.pose(sec(20.0), "panic")
    brother.pose(sec(20.0), "idle")
    pop_visible(props["ceiling_hole"], sec(20.4), target_scale=(1, 1, 1))
    pop_visible(props["boom_badge"], sec(20.0), frame_off=sec(23.40), target_scale=(1, 1, 1))
    for i, toast in enumerate(props["toasts"]):
        f_go = sec(20.0) + i * 2
        pop_visible(toast, f_go, frame_off=sec(23.40), target_scale=(1, 1, 1))
        key_pose_loc_rot(toast, f_go, loc=(-1.35 + (i - 2) * 0.10, 2.42, 1.45), interp="BEZIER")
        key_pose_loc_rot(toast, f_go + 14, loc=(-1.35 + (i - 2) * 0.22, 2.42, 3.85 + i * 0.15), interp="BEZIER")
    for i, sp in enumerate(props["sparks"]):
        ang = i * math.tau / len(props["sparks"])
        pop_visible(sp, sec(20.05), frame_off=sec(23.35), target_scale=(1, 1, 1))
        key_pose_loc_rot(sp, sec(20.05), loc=(-1.35, 2.35, 1.85), interp="BEZIER")
        key_pose_loc_rot(sp, sec(21.1), loc=(-1.35 + math.cos(ang) * 1.2, 2.25, 2.55 + math.sin(ang) * 1.1), interp="BEZIER")

    # S10 (23.45 - 25.35s): "Then he tried making pizza."
    brother.place(sec(23.45), (0.0, 1.1, 0.0), rot_z=0.0)
    brother.pose(sec(23.5), "hold_sign", talk_end=sec(25.25))
    pop_visible(props["raw_pizza"], sec(23.5), frame_off=sec(25.35), target_scale=(1, 1, 1))
    key_pose_loc_rot(props["raw_pizza"], sec(23.5), loc=(0.0, 0.52, 1.18), rot=(0.25, 0, 0), interp="CONSTANT")

    # S11 (25.35 - 28.05s): "He turned the oven up to 9,000 degrees."
    brother.place(sec(25.35), (0.95, 1.55, 0.0), rot_z=2.35)
    brother.pose(sec(25.4), "shove")
    for f in range(sec(25.7), sec(28.0), 8):
        s_p = 1.08 if ((f // 8) % 2 == 0) else 1.0
        key_pose_loc_rot(kitchen["oven_panel"], f, scale=(s_p, s_p, s_p), interp="BEZIER")
    key_pose_loc_rot(kitchen["oven_panel"], sec(28.05), scale=(1, 1, 1), interp="CONSTANT")

    # S12 (28.05 - 31.15s): "Smoke filled the room, the fire alarm started screaming,"
    brother.place(sec(28.05), (-0.85, 1.45, 0.0), rot_z=0.2)
    hero.place(sec(28.05), (1.35, 0.85, 0.0), rot_z=0.0)
    hero.pose(sec(28.1), "panic")
    pop_visible(props["beep_badge"], sec(28.2), frame_off=sec(31.10), target_scale=(1, 1, 1))
    for i, sm in enumerate(props["smokes"]):
        pop_visible(sm, sec(28.1) + i * 4, frame_off=sec(44.5), target_scale=(1.3, 1.0, 0.75))
    for f in range(sec(28.05), sec(31.15), 5):
        s_a = 1.45 if ((f // 5) % 2 == 0) else 0.9
        key_pose_loc_rot(kitchen["alarm_bulb"], f, scale=(s_a, s_a, s_a), interp="CONSTANT")

    # S13 (31.15 - 34.45s): "and 50 burnt black pizzas exploded out onto the floor."
    key_pose_loc_rot(kitchen["oven_door"], sec(31.15), rot=(0, 0, 0), interp="BEZIER")
    key_pose_loc_rot(kitchen["oven_door"], sec(31.45), rot=(1.35, 0, 0), interp="BEZIER")
    hero.place(sec(31.15), (-2.1, -0.35, 0.0), rot_z=0.55)
    brother.place(sec(31.15), (2.15, -0.15, 0.0), rot_z=-0.55)
    hero.pose(sec(31.2), "panic")
    brother.pose(sec(31.2), "idle")
    for i, (pz, (tloc, trot)) in enumerate(zip(props["pizzas"], props["pizza_targets"])):
        f_out = sec(31.2) + (i % 14) * 2
        pop_visible(pz, f_out, target_scale=(1, 1, 1))
        key_pose_loc_rot(pz, f_out, loc=(0.0, 1.95, 0.55), rot=(0, 0, 0), interp="BEZIER")
        key_pose_loc_rot(pz, f_out + 8, loc=(tloc[0] * 0.6, (1.95 + tloc[1]) * 0.5, 1.35 + (i % 5) * 0.22), rot=trot, interp="BEZIER")
        key_pose_loc_rot(pz, f_out + 18, loc=tloc, rot=trot, interp="BEZIER")

    # S14 (34.45 - 37.25s): "I yelled, Bro, the kitchen looks like a volcano!"
    hero.place(sec(34.45), (-1.95, -0.35, 0.0), rot_z=0.45, lean_x=0.10)
    hero.pose(sec(34.5), "yell", talk_end=sec(37.15))

    # S15 (37.25 - 39.15s): "He didn't even blink."
    brother.place(sec(37.25), (1.95, -0.15, 0.0), rot_z=-0.25)
    brother.pose(sec(37.3), "idle")

    # S16 (39.15 - 44.25s): "Just then, the front door opened. My girlfriend walked in and stared at the mountain of burnt pizzas."
    # Keep Brother cleanly away from GF's walking lane!
    brother.place(sec(39.15), (0.85, 0.75, 0.0), rot_z=-0.25)
    key_pose_loc_rot(kitchen["door_pivot"], sec(39.15), rot=(0, 0, 0), interp="BEZIER")
    key_pose_loc_rot(kitchen["door_pivot"], sec(39.85), rot=(0, 0, 1.65), interp="BEZIER")
    gf.walk(sec(39.3), sec(41.4), (4.8, 0.40, 0.0), (2.65, 0.20, 0.0), rot_z=-math.pi / 2)
    gf.place(sec(41.5), (2.65, 0.20, 0.0), rot_z=-1.15)
    gf.pose(sec(41.6), "crossed")

    # S17 (44.25 - 46.15s): "Before I could say a word,"
    hero.place(sec(44.25), (-1.75, -0.55, 0.0), rot_z=0.2)
    hero.pose(sec(44.3), "explain", talk_end=sec(46.05))

    # S18 (46.15 - 50.80s): "my brother held up a giant sign: HERO DID IT!"
    hero.place(sec(46.15), (-0.95, -0.45, 0.0), rot_z=0.10)
    brother.place(sec(46.15), (0.55, -0.45, 0.0), rot_z=0.0)
    gf.place(sec(46.15), (2.55, -0.15, 0.0), rot_z=-1.35)
    brother.pose(sec(46.2), "hold_sign")
    hero.pose(sec(46.2), "panic")
    pop_visible(props["hero_sign"], sec(46.5), frame_off=sec(50.80), target_scale=(1, 1, 1))
    key_pose_loc_rot(props["hero_sign"], sec(46.5), loc=(0.35, -1.05, 1.02), rot=(0, 0, 0), interp="CONSTANT")

    # S19 (50.80 - 53.60s): "Now I have to wash dishes for a year."
    key_pose_loc_rot(kitchen["oven_door"], sec(50.80), rot=(0, 0, 0), interp="CONSTANT")
    pop_visible(props["dishes"], sec(50.80), target_scale=(1, 1, 1))
    hero.place(sec(50.80), (2.25, 1.48, 0.0), rot_z=math.pi)
    brother.place(sec(50.80), (-0.85, -0.45, 0.0), rot_z=0.35)
    gf.place(sec(50.80), (6.5, 0.4, 0.0), rot_z=0.0)
    hero.pose(sec(50.9), "wash")
    brother.pose(sec(50.9), "flex")

    # S20 (53.60 - 56.85s): "Comment what you'd do if your brother did this."
    hero.place(sec(53.60), (2.25, 1.48, 0.0), rot_z=0.25)
    hero.pose(sec(53.7), "explain", talk_end=sec(56.7))

    # ---------- NON-STOP XENOST FACE SWAPS (AUDIO-SYNCED) ----------
    hero.set_faces([
        (sec(0.0), "smile"),
        (sec(5.55), "nervous"),
        (sec(9.65), "disbelief"),
        (sec(14.30), "disbelief"),
        (sec(17.60), "surprised"),
        (sec(19.95), "shocked"),
        (sec(31.15), "roar"),
        (sec(34.45), "angry"),
        (sec(39.15), "nervous"),
        (sec(44.25), "nervous"),
        (sec(46.50), "shocked"),
        (sec(50.80), "sad"),
        (sec(53.60), "disbelief"),
    ])
    brother.set_faces([
        (sec(0.0), "smirk"),
        (sec(7.75), "evil"),
        (sec(9.65), "cool"),
        (sec(11.55), "laugh"),
        (sec(14.30), "evil"),
        (sec(19.95), "smile"),
        (sec(23.45), "smirk"),
        (sec(25.35), "evil"),
        (sec(31.15), "smirk"),
        (sec(37.25), "stare"),
        (sec(46.15), "smirk"),
        (sec(50.80), "laugh"),
    ])
    gf.set_faces([
        (sec(0.0), "smile"),
        (sec(2.65), "stare"),
        (sec(5.55), "angry"),
        (sec(39.15), "surprised"),
        (sec(41.40), "shocked"),
        (sec(46.15), "angry"),
    ])

    # ---------- 20 AUDIO-LOCKED DYNAMIC XENOST CAMERA SHOTS ----------
    shots = [
        (0.0,   2.65,  (0.0, -4.15, 1.60),  (0.0, -3.65, 1.55),  (0.0, 0.55, 1.15),   (0.0, 0.65, 1.15),   24, 27, 0.0),  # S01
        (2.65,  5.55,  (-1.35, -1.55, 1.75),(-1.40, -1.05, 1.82),(-1.25, 2.75, 1.90), (-1.40, 2.95, 2.05), 24, 27, 0.0),  # S02
        (5.55,  7.75,  (-0.95, -0.85, 1.55),(-1.05, -0.35, 1.48),(-1.05, 2.15, 1.30), (-1.20, 2.35, 1.25), 26, 30, 0.0),  # S03
        (7.75,  9.65,  (0.6, -2.3, 1.55),   (1.2, -1.9, 1.50),   (2.1, 0.45, 1.25),   (3.3, 0.45, 1.25),   32, 35, 0.0),  # S04
        (9.65,  11.55, (-0.3, -1.85, 1.35), (-0.3, -1.45, 1.45), (-0.3, 0.9, 1.50),   (-0.3, 0.9, 1.60),   32, 36, 0.0),  # S05
        (11.55, 14.30, (-0.85, -1.65, 1.58),(-0.65, -1.25, 1.60),(-0.3, 0.9, 1.48),   (-0.3, 0.9, 1.52),   34, 40, 0.0),  # S06
        (14.30, 17.60, (-3.35, 0.95, 1.68), (-2.95, 1.25, 1.62), (-1.35, 2.15, 1.45), (-1.35, 2.30, 1.42), 30, 35, 0.0),  # S07
        (17.60, 19.95, (-1.45, 0.65, 1.48), (-1.40, 1.05, 1.42), (-1.35, 2.42, 1.26), (-1.35, 2.42, 1.26), 34, 44, 0.04), # S08
        (19.95, 23.45, (-0.4, -1.85, 1.45), (-0.5, -2.25, 1.75), (-1.15, 2.2, 2.45),  (-1.25, 2.35, 2.95), 26, 26, 0.14), # S09
        (23.45, 25.35, (0.0, -1.75, 1.50),  (0.0, -1.35, 1.52),  (0.0, 1.0, 1.38),    (0.0, 1.0, 1.42),    32, 38, 0.0),  # S10
        (25.35, 28.05, (-0.15, -0.25, 1.65),(-0.05, 0.35, 1.65), (0.0, 3.05, 1.62),   (0.0, 3.05, 1.62),   28, 34, 0.0),  # S11
        (28.05, 31.15, (1.45, -1.05, 2.15), (1.55, -0.35, 2.30), (1.65, 2.85, 2.52),  (1.70, 2.95, 2.58),  26, 31, 0.05), # S12
        (31.15, 34.45, (0.0, -3.45, 1.85),  (0.0, -3.15, 1.65),  (0.0, 0.95, 0.95),   (0.0, 0.75, 0.85),   28, 30, 0.16), # S13
        (34.45, 37.25, (-1.15, -2.35, 1.55),(-1.40, -1.85, 1.58),(-1.90, -0.35, 1.48),(-1.95, -0.35, 1.52),42, 50, 0.03), # S14
        (37.25, 39.15, (1.45, -1.95, 1.65), (1.62, -1.52, 1.68), (1.95, -0.15, 1.58), (1.95, -0.15, 1.60), 48, 56, 0.0),  # S15
        (39.15, 44.25, (-0.8, -2.95, 1.62), (-0.3, -2.55, 1.52), (1.95, 0.15, 1.15),  (1.45, 0.20, 1.05),  26, 30, 0.0),  # S16
        (44.25, 46.15, (-1.45, -2.55, 1.55),(-1.55, -2.10, 1.58),(-1.75, -0.55, 1.45),(-1.75, -0.55, 1.48),42, 48, 0.0),  # S17
        (46.15, 50.80, (-0.15, -4.15, 1.42),(-0.05, -3.75, 1.40),(-0.05, -0.65, 1.18),(0.05, -0.75, 1.18), 24, 27, 0.0),  # S18
        (50.80, 53.60, (0.15, -1.25, 1.95), (0.55, -0.75, 1.85), (1.85, 1.95, 1.35),  (2.10, 2.25, 1.35),  28, 32, 0.0),  # S19
        (53.60, 56.85, (2.10, -0.65, 1.62), (2.15, -0.15, 1.62), (2.25, 1.48, 1.48),  (2.25, 1.48, 1.52),  40, 48, 0.0),  # S20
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
    kitchen = build_kitchen()

    hero = ActorRig("Hero", build_hero_red(), target_height=1.85)
    brother = ActorRig("Brother", build_hero_brother(location=(0, 0, 0), rot_z=0.0, default_face="smirk", name="HeroBrother"), target_height=1.90)
    gf = ActorRig("GF", build_hero_gf(location=(0, 0, 0), rot_z=0.0, default_face="smile", name="HeroGF"), target_height=1.78)

    props = build_props(brother, hero, kitchen)
    cam, cdata, tgt = build_camera()
    animate_episode(hero, brother, gf, kitchen, props, cam, cdata, tgt)

    sc = bpy.context.scene
    sc.frame_start = 1
    sc.frame_end = int(cfg.get("frames", 1706))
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
