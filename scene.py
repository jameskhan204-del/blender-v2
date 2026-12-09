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


def add_cyl(name, loc, rad, depth, mat, rot=(0, 0, 0), verts=20, parent=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=rad, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj


def add_sphere(name, loc, rad, mat, scale=(1, 1, 1), parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=rad, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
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


class ActorRig:
    def __init__(self, name, builder_dict, target_height=2.0):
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
        meshes = [o for o in walk_descendants(self.raw_root) if o.type == "MESH"]
        min_z, max_z = 1e9, -1e9
        for m in meshes:
            for v in m.bound_box:
                wv = m.matrix_world @ Vector(v)
                min_z = min(min_z, wv.z)
                max_z = max(max_z, wv.z)
        h = max(0.5, max_z - min_z)
        s = target_height / h
        old_s = self.raw_root.scale
        self.raw_root.scale = (old_s.x * s, old_s.y * s, old_s.z * s)
        bpy.context.view_layer.update()
        new_min_z = 1e9
        for m in meshes:
            for v in m.bound_box:
                wv = m.matrix_world @ Vector(v)
                new_min_z = min(new_min_z, wv.z)
        if new_min_z < 1e8:
            self.raw_root.location.z -= new_min_z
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
        self.limbs = {"l_arm": None, "r_arm": None, "l_leg": None, "r_leg": None}
        self._discover_limbs()
        self.rest = {}
        for k, o in self.limbs.items():
            if o:
                self.rest[k] = tuple(o.rotation_euler)
        if self.head_group:
            self.rest["head"] = tuple(self.head_group.rotation_euler)

    def _discover_limbs(self):
        candidates = list(self.raw_root.children)
        for o in candidates:
            nm = o.name.lower()
            if o == self.head_group:
                continue
            if "arm" in nm or "sleeve" in nm:
                if "left" in nm or "_l" in nm or nm.endswith("l"):
                    self.limbs["l_arm"] = o
                elif "right" in nm or "_r" in nm or nm.endswith("r"):
                    self.limbs["r_arm"] = o
            elif "leg" in nm or "pant" in nm:
                if "left" in nm or "_l" in nm or nm.endswith("l"):
                    self.limbs["l_leg"] = o
                elif "right" in nm or "_r" in nm or nm.endswith("r"):
                    self.limbs["r_leg"] = o

        if any(v is None for v in self.limbs.values()):
            for o in candidates:
                if o == self.head_group or o in self.limbs.values() or o.type != "MESH":
                    continue
                bb = [o.matrix_world @ Vector(v) for v in o.bound_box]
                cx = sum(v.x for v in bb) / 8.0
                cz = sum(v.z for v in bb) / 8.0
                if abs(cx) < 0.14:
                    continue
                if cz > self.height * 0.48:
                    key = "r_arm" if cx < 0 else "l_arm"
                else:
                    key = "r_leg" if cx < 0 else "l_leg"
                if self.limbs[key] is None:
                    self.limbs[key] = o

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
        presets = {
            "idle":        {"l_arm": (0.05, 0, 0.06),   "r_arm": (0.05, 0, -0.06),  "l_leg": (0, 0, 0),      "r_leg": (0, 0, 0),      "head": (0, 0, 0)},
            "point":       {"l_arm": (-1.45, 0, 0.12),  "r_arm": (0.12, 0, -0.08),  "l_leg": (0, 0, 0),      "r_leg": (0, 0, 0),      "head": (-0.06, 0, 0.12)},
            "flex":        {"l_arm": (-2.45, 0, 0.35),  "r_arm": (-2.45, 0, -0.35), "l_leg": (0, 0, 0.06),   "r_leg": (0, 0, -0.06),  "head": (-0.12, 0, 0)},
            "shove":       {"l_arm": (-1.35, 0, -0.20), "r_arm": (-1.35, 0, 0.20),  "l_leg": (0.12, 0, 0),   "r_leg": (-0.12, 0, 0),  "head": (0.22, 0, 0)},
            "panic":       {"l_arm": (-2.75, 0, 0.28),  "r_arm": (-2.75, 0, -0.28), "l_leg": (0.15, 0, 0),   "r_leg": (-0.15, 0, 0),  "head": (-0.15, 0, 0)},
            "yell":        {"l_arm": (-1.75, 0, 0.35),  "r_arm": (-1.65, 0, -0.35), "l_leg": (0.10, 0, 0),   "r_leg": (-0.10, 0, 0),  "head": (-0.10, 0, 0)},
            "hold_sign":   {"l_arm": (-1.65, 0, -0.10), "r_arm": (-1.65, 0, 0.10),  "l_leg": (0, 0, 0),      "r_leg": (0, 0, 0),      "head": (0, 0, -0.10)},
            "explain":     {"l_arm": (-1.10, 0, 0.45),  "r_arm": (-1.10, 0, -0.45), "l_leg": (0, 0, 0),      "r_leg": (0, 0, 0),      "head": (0.06, 0, 0.15)},
            "wash":        {"l_arm": (-1.05, 0, -0.18), "r_arm": (-0.85, 0, 0.18),  "l_leg": (0, 0, 0),      "r_leg": (0, 0, 0),      "head": (0.25, 0, 0)},
            "crossed":     {"l_arm": (-0.95, 0, -0.55), "r_arm": (-0.95, 0, 0.55),  "l_leg": (0, 0, 0),      "r_leg": (0, 0, 0),      "head": (0.05, 0, 0)},
        }
        p = presets.get(style, presets["idle"])
        for k in ("l_arm", "r_arm", "l_leg", "r_leg"):
            o = self.limbs.get(k)
            if o:
                r0 = self.rest[k]
                d = p[k]
                key_pose_loc_rot(o, frame, rot=(r0[0] + d[0], r0[1] + d[1], r0[2] + d[2]), interp="BEZIER")
        if self.head_group:
            h0 = self.rest["head"]
            dh = p["head"]
            key_pose_loc_rot(self.head_group, frame, rot=(h0[0] + dh[0], h0[1] + dh[1], h0[2] + dh[2]), interp="BEZIER")
            if talk_end and talk_end > frame + 10:
                step = 8
                f = frame + step
                flip = 1
                while f < talk_end:
                    key_pose_loc_rot(
                        self.head_group,
                        f,
                        rot=(h0[0] + dh[0] + 0.09 * flip, h0[1] + dh[1], h0[2] + dh[2] + 0.05 * flip),
                        interp="BEZIER",
                    )
                    flip *= -1
                    f += step

    def walk(self, f0, f1, p0, p1, rot_z):
        steps = max(2, (f1 - f0) // 7)
        for i in range(steps + 1):
            t = i / steps
            f = int(round(f0 + t * (f1 - f0)))
            x = p0[0] + (p1[0] - p0[0]) * t
            y = p0[1] + (p1[1] - p0[1]) * t
            bob = abs(math.sin(i * math.pi * 0.5)) * 0.08
            self.place(f, (x, y, bob), rot_z=rot_z, lean_x=0.06, interp="LINEAR")
            sw = 0.55 * (1 if i % 2 == 0 else -1) if i < steps else 0.0
            for k, sign in (("l_leg", 1), ("r_leg", -1), ("l_arm", -0.7), ("r_arm", 0.7)):
                o = self.limbs.get(k)
                if o:
                    r0 = self.rest[k]
                    key_pose_loc_rot(o, f, rot=(r0[0] + sw * sign, r0[1], r0[2]), interp="BEZIER")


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
    add_cyl("FaucetStem", (2.25, 2.90, 1.24), 0.035, 0.42, m_metal)
    add_cyl("FaucetSpout", (2.25, 2.75, 1.42), 0.03, 0.30, m_metal, rot=(math.pi / 2, 0, 0))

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
    m_white = make_mat("ChefWhite", (0.98, 0.98, 1.0), rough=0.5)
    m_bread = make_mat("BreadGold", (0.86, 0.62, 0.28), rough=0.6)
    m_burnt = make_mat("BurntBlack", (0.07, 0.06, 0.06), rough=0.85)
    m_crust = make_mat("BurntCrust", (0.16, 0.12, 0.09), rough=0.8)
    m_ember = make_mat("PizzaEmber", (1.0, 0.32, 0.06), rough=0.3, emit=2.8)
    m_cheese = make_mat("RawPizzaCheese", (0.98, 0.84, 0.28), rough=0.45)
    m_pep = make_mat("Pepperoni", (0.82, 0.16, 0.12), rough=0.4)
    m_yellow = make_mat("CartoonSpark", (1.0, 0.88, 0.12), rough=0.2, emit=1.6)
    m_smoke = make_mat("CartoonSmoke", (0.82, 0.84, 0.88), rough=0.85)
    m_plate = make_mat("PlateWhite", (0.96, 0.97, 0.99), rough=0.2)
    m_bubble = make_mat("SoapBubble", (0.62, 0.88, 1.0), rough=0.1, emit=0.5)
    m_wood = make_mat("SignStick", (0.64, 0.42, 0.20), rough=0.5)

    chef_hat = bpy.data.objects.new("ChefHat", None)
    bpy.context.scene.collection.objects.link(chef_hat)
    chef_hat.parent = brother.root
    chef_hat.location = (0, 0, brother.height + 0.02)
    add_cyl("ChefBand", (0, 0, 0.16), 0.30, 0.32, m_white, parent=chef_hat)
    for ang in range(6):
        a = ang * math.tau / 6.0
        add_sphere(f"ChefPuff_{ang}", (math.cos(a) * 0.18, math.sin(a) * 0.18, 0.42), 0.22, m_white, parent=chef_hat)
    add_sphere("ChefTop", (0, 0, 0.48), 0.24, m_white, parent=chef_hat)

    loaf = bpy.data.objects.new("BreadLoaf", None)
    bpy.context.scene.collection.objects.link(loaf)
    add_box("LoafBase", (0, 0, 0), (0.36, 0.28, 0.62), m_bread, parent=loaf)
    add_sphere("LoafCap", (0, 0, 0.31), 0.21, m_bread, scale=(1.0, 0.8, 0.6), parent=loaf)

    toasts = []
    for i in range(5):
        t = add_box(f"BurntToast_{i}", (-1.35 + (i - 2) * 0.14, 2.42, 1.25), (0.28, 0.06, 0.32), m_burnt, rot=(0.2 * i, 0.3 * (i - 2), 0.4 * i))
        toasts.append(t)
    ceiling_hole = add_cyl("CeilingHole", (-1.35, 2.42, 3.78), 0.68, 0.04, m_burnt, verts=11)

    sparks = []
    for i in range(12):
        sp = add_sphere(f"Spark_{i}", (-1.35, 2.42, 2.1), 0.11, m_yellow)
        sparks.append(sp)

    boom_png = render_sign_png("boom_badge.png", [("BOOM!", 210)], bg=(255, 225, 35), border=(225, 30, 20), colors=[(225, 20, 15)], size=(900, 420))
    boom_badge = add_sign_panel("BoomBadge", (-1.2, 1.8, 2.65), 1.45, 0.68, boom_png)

    beep_png = render_sign_png("beep_badge.png", [("BEEP! BEEP!", 135)], bg=(255, 50, 40), border=(255, 235, 60), colors=[(255, 255, 255)], size=(960, 380))
    beep_badge = add_sign_panel("BeepBadge", (1.65, 2.65, 2.35), 1.45, 0.56, beep_png)

    raw_pizza = bpy.data.objects.new("RawPizza", None)
    bpy.context.scene.collection.objects.link(raw_pizza)
    add_cyl("RawPizzaBase", (0, 0, 0), 0.34, 0.05, m_bread, parent=raw_pizza)
    add_cyl("RawPizzaCheese", (0, 0, 0.03), 0.29, 0.02, m_cheese, parent=raw_pizza)
    for px, py in ((-0.12, 0.08), (0.11, 0.10), (0.0, -0.12), (-0.11, -0.09), (0.13, -0.06)):
        add_cyl(f"Pep_{px}_{py}", (px, py, 0.045), 0.05, 0.015, m_pep, parent=raw_pizza)

    rng = random.Random(42)
    pizzas = []
    pizza_targets = []
    for i in range(50):
        p = bpy.data.objects.new(f"BurntPizza_{i}", None)
        bpy.context.scene.collection.objects.link(p)
        add_cyl(f"BP_Disc_{i}", (0, 0, 0), 0.30, 0.055, m_burnt, verts=14, parent=p)
        add_cyl(f"BP_Rim_{i}", (0, 0, 0.02), 0.26, 0.025, m_crust, verts=12, parent=p)
        if i % 3 == 0:
            add_sphere(f"BP_Emb_{i}", (0.08, -0.05, 0.04), 0.04, m_ember, parent=p)
        if i < 24:
            ang = rng.uniform(0, math.tau)
            rad = rng.uniform(0.05, 0.85)
            tx = math.cos(ang) * rad
            ty = 0.85 + math.sin(ang) * rad * 0.75
            tz = 0.04 + (i % 7) * 0.075
        else:
            tx = rng.uniform(-2.2, 2.2)
            ty = rng.uniform(-0.8, 1.85)
            tz = 0.04 + rng.uniform(0.0, 0.14)
        rot = (rng.uniform(-0.28, 0.28), rng.uniform(-0.28, 0.28), rng.uniform(0, math.tau))
        pizzas.append(p)
        pizza_targets.append(((tx, ty, tz), rot))

    smokes = []
    smoke_locs = [(-1.8, 2.0, 3.2), (-0.4, 2.1, 3.3), (0.9, 2.0, 3.15), (1.9, 1.7, 3.25), (-0.9, 1.1, 3.35), (0.6, 0.9, 3.3)]
    for i, sl in enumerate(smoke_locs):
        s = add_sphere(f"Smoke_{i}", sl, 0.42 + (i % 2) * 0.12, m_smoke, scale=(1.3, 1.0, 0.75))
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
    add_cyl("SignStick", (0, 0, -0.65), 0.04, 1.1, m_wood, parent=hero_sign)
    add_sign_panel("HeroDidItBoard", (0, 0, 0.18), 1.05, 0.70, hero_sign_png, parent=hero_sign, backing_mat=m_wood)

    dishes = bpy.data.objects.new("DishTower", None)
    bpy.context.scene.collection.objects.link(dishes)
    dishes.location = (2.25, 2.50, 1.06)
    for stack_x, count in ((-0.32, 14), (0.0, 18), (0.34, 12)):
        for j in range(count):
            add_cyl(f"Plate_{stack_x}_{j}", (stack_x + math.sin(j) * 0.02, 0, j * 0.055), 0.17, 0.035, m_plate, verts=14, parent=dishes)
    for b_idx, (bx, by, bz, br) in enumerate([(-0.4, -0.3, 0.6, 0.08), (0.35, -0.25, 0.9, 0.10), (-0.1, -0.35, 1.15, 0.07), (0.2, -0.4, 0.45, 0.09), (0.0, -0.2, 1.35, 0.11)]):
        add_sphere(f"Bubble_{b_idx}", (bx, by, bz), br, m_bubble, parent=dishes)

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

    gf.place(sec(0.0), (0.0, 0.95, 0.0), rot_z=0.0)
    hero.place(sec(0.0), (-1.05, 0.25, 0.0), rot_z=0.25)
    brother.place(sec(0.0), (1.05, 0.25, 0.0), rot_z=-0.25)
    gf.pose(sec(0.0), "idle", talk_end=sec(3.4))
    hero.pose(sec(0.0), "idle")
    brother.pose(sec(0.0), "idle")

    gf.place(sec(3.5), (-0.75, 1.35, 0.0), rot_z=0.35)
    gf.pose(sec(3.6), "point", talk_end=sec(6.4))

    gf.place(sec(6.5), (-0.55, 1.45, 0.0), rot_z=-0.55)
    gf.pose(sec(6.6), "point", talk_end=sec(9.4))

    key_pose_loc_rot(kitchen["door_pivot"], sec(9.6), rot=(0, 0, 0), interp="BEZIER")
    key_pose_loc_rot(kitchen["door_pivot"], sec(10.3), rot=(0, 0, -1.65), interp="BEZIER")
    key_pose_loc_rot(kitchen["door_pivot"], sec(12.2), rot=(0, 0, 0), interp="BEZIER")
    gf.walk(sec(9.5), sec(12.0), (1.4, 0.5, 0.0), (4.8, 0.4, 0.0), rot_z=math.pi / 2)
    gf.place(sec(12.4), (6.5, 0.4, 0.0), rot_z=math.pi / 2)
    hero.place(sec(9.5), (-1.5, 0.4, 0.0), rot_z=0.75)
    brother.place(sec(9.5), (0.1, 0.6, 0.0), rot_z=0.35)
    hero.pose(sec(9.6), "point")
    brother.pose(sec(9.6), "idle")

    brother.place(sec(12.5), (-0.3, 0.9, 0.0), rot_z=0.0)
    hero.place(sec(12.5), (-2.1, 0.5, 0.0), rot_z=0.55)
    pop_visible(props["chef_hat"], sec(13.1), target_scale=(1, 1, 1))
    brother.pose(sec(13.1), "flex", talk_end=sec(15.4))
    brother.pose(sec(15.6), "explain", talk_end=sec(18.4))
    hero.pose(sec(15.6), "idle")

    brother.place(sec(18.5), (-1.35, 1.55, 0.0), rot_z=math.pi)
    hero.place(sec(18.5), (0.45, 0.85, 0.0), rot_z=-2.1)
    brother.pose(sec(18.6), "shove")
    hero.pose(sec(18.6), "crossed")
    pop_visible(props["loaf"], sec(18.6), frame_off=sec(22.0), target_scale=(1, 1, 1))
    key_pose_loc_rot(props["loaf"], sec(18.7), loc=(-1.35, 2.42, 2.05), interp="BEZIER")
    key_pose_loc_rot(props["loaf"], sec(20.6), loc=(-1.35, 2.42, 1.58), interp="BEZIER")
    key_pose_loc_rot(props["loaf"], sec(21.6), loc=(-1.35, 2.42, 1.44), interp="BEZIER")

    brother.place(sec(22.0), (-0.15, 1.50, 0.0), rot_z=-1.15)
    brother.pose(sec(22.1), "idle")
    t_obj = kitchen["toaster"]
    base_t = Vector((-1.35, 2.42, 1.03))
    for f in range(sec(22.0), sec(25.0), 2):
        amp = 0.05 + 0.07 * ((f - sec(22.0)) / max(1, sec(25.0) - sec(22.0)))
        dx = math.sin(f * 2.3) * amp
        dy = math.cos(f * 3.1) * amp * 0.6
        dz = abs(math.sin(f * 1.9)) * amp * 0.8
        key_pose_loc_rot(t_obj, f, loc=(base_t.x + dx, base_t.y + dy, base_t.z + dz), rot=(dx * 1.5, dy * 1.5, 0), interp="LINEAR")
    key_pose_loc_rot(t_obj, sec(25.2), loc=tuple(base_t), rot=(0, 0, 0), interp="CONSTANT")

    brother.place(sec(25.0), (-0.1, 0.9, 0.0), rot_z=-0.5)
    hero.place(sec(25.0), (1.45, 0.5, 0.0), rot_z=-0.8)
    hero.pose(sec(25.1), "panic")
    brother.pose(sec(25.1), "idle")
    pop_visible(props["ceiling_hole"], sec(25.6), target_scale=(1, 1, 1))
    pop_visible(props["boom_badge"], sec(25.1), frame_off=sec(28.4), target_scale=(1, 1, 1))
    for i, toast in enumerate(props["toasts"]):
        f_go = sec(25.1) + i * 2
        pop_visible(toast, f_go, frame_off=sec(28.4), target_scale=(1, 1, 1))
        key_pose_loc_rot(toast, f_go, loc=(-1.35 + (i - 2) * 0.10, 2.42, 1.45), interp="BEZIER")
        key_pose_loc_rot(toast, f_go + 16, loc=(-1.35 + (i - 2) * 0.22, 2.42, 3.85 + i * 0.15), interp="BEZIER")
    for i, sp in enumerate(props["sparks"]):
        ang = i * math.tau / len(props["sparks"])
        pop_visible(sp, sec(25.2), frame_off=sec(28.3), target_scale=(1, 1, 1))
        key_pose_loc_rot(sp, sec(25.2), loc=(-1.35, 2.35, 1.85), interp="BEZIER")
        key_pose_loc_rot(sp, sec(26.3), loc=(-1.35 + math.cos(ang) * 1.2, 2.25, 2.55 + math.sin(ang) * 1.1), interp="BEZIER")

    brother.place(sec(28.5), (0.0, 1.1, 0.0), rot_z=0.0)
    brother.pose(sec(28.6), "hold_sign", talk_end=sec(30.9))
    pop_visible(props["raw_pizza"], sec(28.6), frame_off=sec(31.0), target_scale=(1, 1, 1))
    key_pose_loc_rot(props["raw_pizza"], sec(28.6), loc=(0.0, 0.55, 1.25), rot=(0.25, 0, 0), interp="CONSTANT")

    brother.place(sec(31.0), (0.65, 1.55, 0.0), rot_z=2.55)
    brother.pose(sec(31.1), "shove")
    for f in range(sec(31.5), sec(34.0), 8):
        s_p = 1.08 if ((f // 8) % 2 == 0) else 1.0
        key_pose_loc_rot(kitchen["oven_panel"], f, scale=(s_p, s_p, s_p), interp="BEZIER")
    key_pose_loc_rot(kitchen["oven_panel"], sec(34.1), scale=(1, 1, 1), interp="CONSTANT")

    brother.place(sec(34.0), (-0.45, 1.45, 0.0), rot_z=0.2)
    pop_visible(props["beep_badge"], sec(34.2), frame_off=sec(37.0), target_scale=(1, 1, 1))
    for i, sm in enumerate(props["smokes"]):
        pop_visible(sm, sec(34.1) + i * 4, frame_off=sec(46.0), target_scale=(1.3, 1.0, 0.75))
    for f in range(sec(34.0), sec(37.0), 5):
        s_a = 1.45 if ((f // 5) % 2 == 0) else 0.9
        key_pose_loc_rot(kitchen["alarm_bulb"], f, scale=(s_a, s_a, s_a), interp="CONSTANT")

    key_pose_loc_rot(kitchen["oven_door"], sec(37.0), rot=(0, 0, 0), interp="BEZIER")
    key_pose_loc_rot(kitchen["oven_door"], sec(37.3), rot=(1.35, 0, 0), interp="BEZIER")
    hero.place(sec(37.0), (-2.1, -0.35, 0.0), rot_z=0.55)
    brother.place(sec(37.0), (2.15, -0.15, 0.0), rot_z=-0.55)
    hero.pose(sec(37.1), "panic")
    brother.pose(sec(37.1), "idle")
    for i, (pz, (tloc, trot)) in enumerate(zip(props["pizzas"], props["pizza_targets"])):
        f_out = sec(37.1) + (i % 14) * 2
        pop_visible(pz, f_out, target_scale=(1, 1, 1))
        key_pose_loc_rot(pz, f_out, loc=(0.0, 1.95, 0.55), rot=(0, 0, 0), interp="BEZIER")
        key_pose_loc_rot(pz, f_out + 8, loc=(tloc[0] * 0.6, (1.95 + tloc[1]) * 0.5, 1.35 + (i % 5) * 0.22), rot=trot, interp="BEZIER")
        key_pose_loc_rot(pz, f_out + 18, loc=tloc, rot=trot, interp="BEZIER")

    hero.place(sec(40.5), (-1.95, -0.35, 0.0), rot_z=0.45, lean_x=0.14)
    hero.pose(sec(40.6), "yell", talk_end=sec(43.4))

    brother.place(sec(43.5), (1.95, -0.15, 0.0), rot_z=-0.25)
    brother.pose(sec(43.6), "idle")

    key_pose_loc_rot(kitchen["door_pivot"], sec(45.5), rot=(0, 0, 0), interp="BEZIER")
    key_pose_loc_rot(kitchen["door_pivot"], sec(46.2), rot=(0, 0, -1.35), interp="BEZIER")
    gf.walk(sec(45.6), sec(47.3), (4.5, 0.35, 0.0), (2.25, -0.25, 0.0), rot_z=-math.pi / 2)
    gf.place(sec(47.4), (2.25, -0.25, 0.0), rot_z=-1.10)
    gf.pose(sec(47.5), "crossed")

    hero.place(sec(48.5), (-1.75, -0.55, 0.0), rot_z=0.2)
    hero.pose(sec(48.6), "explain", talk_end=sec(50.4))

    hero.place(sec(50.5), (-0.85, -0.45, 0.0), rot_z=0.10)
    brother.place(sec(50.5), (0.55, -0.45, 0.0), rot_z=0.0)
    gf.place(sec(50.5), (2.35, -0.25, 0.0), rot_z=-1.35)
    brother.pose(sec(50.6), "hold_sign")
    hero.pose(sec(50.6), "panic")
    pop_visible(props["hero_sign"], sec(50.6), frame_off=sec(53.0), target_scale=(1, 1, 1))
    key_pose_loc_rot(props["hero_sign"], sec(50.6), loc=(0.35, -1.05, 1.02), rot=(0, 0, 0), interp="CONSTANT")

    key_pose_loc_rot(kitchen["oven_door"], sec(53.0), rot=(0, 0, 0), interp="CONSTANT")
    pop_visible(props["dishes"], sec(53.0), target_scale=(1, 1, 1))
    hero.place(sec(53.0), (2.25, 1.48, 0.0), rot_z=math.pi)
    brother.place(sec(53.0), (-0.85, -0.45, 0.0), rot_z=0.35)
    gf.place(sec(53.0), (6.5, 0.4, 0.0), rot_z=0.0)
    hero.pose(sec(53.1), "wash")
    brother.pose(sec(53.1), "flex")
    hero.place(sec(55.0), (2.25, 1.48, 0.0), rot_z=0.25)
    hero.pose(sec(55.1), "explain", talk_end=sec(56.7))

    hero.set_faces([
        (sec(0.0), "smile"),
        (sec(6.5), "nervous"),
        (sec(12.5), "disbelief"),
        (sec(18.5), "disbelief"),
        (sec(22.0), "surprised"),
        (sec(25.0), "shocked"),
        (sec(37.0), "roar"),
        (sec(40.5), "angry"),
        (sec(45.5), "nervous"),
        (sec(48.5), "nervous"),
        (sec(50.5), "shocked"),
        (sec(53.0), "sad"),
        (sec(55.0), "disbelief"),
    ])
    brother.set_faces([
        (sec(0.0), "smirk"),
        (sec(9.5), "evil"),
        (sec(12.5), "cool"),
        (sec(15.5), "laugh"),
        (sec(18.5), "evil"),
        (sec(25.0), "smile"),
        (sec(28.5), "smirk"),
        (sec(31.0), "evil"),
        (sec(37.0), "smirk"),
        (sec(43.5), "stare"),
        (sec(50.5), "smirk"),
        (sec(53.0), "laugh"),
    ])
    gf.set_faces([
        (sec(0.0), "smile"),
        (sec(3.5), "stare"),
        (sec(6.5), "angry"),
        (sec(45.5), "surprised"),
        (sec(47.0), "shocked"),
        (sec(50.5), "angry"),
    ])

    shots = [
        (0.0,  3.5,  (0.0, -4.15, 1.60),  (0.0, -3.65, 1.55),  (0.0, 0.55, 1.15),   (0.0, 0.65, 1.15),   24, 27, 0.0),
        (3.5,  6.5,  (-1.35, -1.55, 1.75),(-1.40, -1.05, 1.82),(-1.35, 2.75, 1.95), (-1.45, 2.95, 2.10), 24, 27, 0.0),
        (6.5,  9.5,  (-0.95, -0.85, 1.55),(-1.05, -0.35, 1.48),(-1.05, 2.15, 1.30), (-1.20, 2.35, 1.25), 26, 30, 0.0),
        (9.5,  12.5, (0.6, -2.3, 1.55),   (1.2, -1.9, 1.50),   (2.1, 0.45, 1.25),   (3.3, 0.45, 1.25),   32, 35, 0.0),
        (12.5, 15.5, (-0.3, -1.85, 1.35), (-0.3, -1.45, 1.45), (-0.3, 0.9, 1.50),   (-0.3, 0.9, 1.60),   32, 36, 0.0),
        (15.5, 18.5, (-0.85, -1.65, 1.58),(-0.65, -1.25, 1.60),(-0.3, 0.9, 1.48),   (-0.3, 0.9, 1.52),   34, 40, 0.0),
        (18.5, 22.0, (-3.35, 0.95, 1.68), (-2.95, 1.25, 1.62), (-1.35, 2.15, 1.45), (-1.35, 2.30, 1.42), 30, 35, 0.0),
        (22.0, 25.0, (-1.45, 0.65, 1.48), (-1.40, 1.05, 1.42), (-1.35, 2.42, 1.26), (-1.35, 2.42, 1.26), 34, 44, 0.04),
        (25.0, 28.5, (-0.4, -1.85, 1.45), (-0.5, -2.25, 1.75), (-1.15, 2.2, 2.45),  (-1.25, 2.35, 2.95), 26, 26, 0.14),
        (28.5, 31.0, (0.0, -1.75, 1.50),  (0.0, -1.35, 1.52),  (0.0, 1.0, 1.38),    (0.0, 1.0, 1.42),    32, 38, 0.0),
        (31.0, 34.0, (-0.15, -0.25, 1.65),(-0.05, 0.35, 1.65), (0.0, 3.05, 1.62),   (0.0, 3.05, 1.62),   28, 34, 0.0),
        (34.0, 37.0, (1.45, -1.05, 2.15), (1.55, -0.35, 2.30), (1.65, 2.85, 2.52),  (1.70, 2.95, 2.58),  26, 31, 0.05),
        (37.0, 40.5, (0.0, -3.45, 1.85),  (0.0, -3.15, 1.65),  (0.0, 0.95, 0.95),   (0.0, 0.75, 0.85),   28, 30, 0.16),
        (40.5, 43.5, (-1.15, -2.35, 1.55),(-1.40, -1.85, 1.58),(-1.90, -0.35, 1.48),(-1.95, -0.35, 1.52),42, 50, 0.03),
        (43.5, 45.5, (1.45, -1.95, 1.65), (1.62, -1.52, 1.68), (1.95, -0.15, 1.58), (1.95, -0.15, 1.60), 48, 56, 0.0),
        (45.5, 48.5, (-0.9, -2.85, 1.60), (-0.4, -2.45, 1.50), (1.85, 0.0, 1.15),   (1.45, 0.10, 1.05),  26, 30, 0.0),
        (48.5, 50.5, (-1.45, -2.55, 1.55),(-1.55, -2.10, 1.58),(-1.75, -0.55, 1.45),(-1.75, -0.55, 1.48),42, 48, 0.0),
        (50.5, 53.0, (-0.15, -4.15, 1.42),(-0.05, -3.75, 1.40),(-0.05, -0.65, 1.18),(0.05, -0.75, 1.18), 24, 27, 0.0),
        (53.0, 55.0, (0.15, -1.25, 1.95), (0.55, -0.75, 1.85), (1.85, 1.95, 1.35),  (2.10, 2.25, 1.35),  28, 32, 0.0),
        (55.0, 56.85,(2.10, -0.65, 1.62), (2.15, -0.15, 1.62), (2.25, 1.48, 1.48),  (2.25, 1.48, 1.52),  40, 48, 0.0),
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
