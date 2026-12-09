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
TEX_DIR = "/tmp/ep5_tex"
os.makedirs(TEX_DIR, exist_ok=True)

# Location 2 offset (School Hallway completely isolated from Rooftop Terrace)
SCHOOL_X = 30.0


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
        mix.inputs["Factor"].default_value = 0.50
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


def make_tile_mat(name, col1, col2, mortar, scale=4.0, rough=0.32):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.5
    brick.inputs["Color1"].default_value = (*col1, 1.0)
    brick.inputs["Color2"].default_value = (*col2, 1.0)
    brick.inputs["Mortar"].default_value = (*mortar, 1.0)
    brick.inputs["Scale"].default_value = scale
    brick.inputs["Mortar Size"].default_value = 0.018
    brick.inputs["Mortar Smooth"].default_value = 0.12
    brick.inputs["Brick Width"].default_value = 0.85
    brick.inputs["Row Height"].default_value = 0.85

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.85
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.55

    bsdf.inputs["Roughness"].default_value = rough
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], mix.inputs["A"])
    nt.links.new(ao.outputs["AO"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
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
    bsdf.inputs["Roughness"].default_value = 0.40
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


def render_rug_png(filename, size=(1024, 1024)):
    path = os.path.join(TEX_DIR, filename)
    img = Image.new("RGB", size, (158, 22, 34))
    d = ImageDraw.Draw(img)
    W, H = size
    d.rectangle([0, 0, W - 1, H - 1], outline=(228, 178, 42), width=46)
    d.rectangle([62, 62, W - 62, H - 62], outline=(252, 232, 168), width=10)
    for k in range(88, W - 88, 36):
        d.line([(k, 96), (k + 18, 96)], fill=(245, 210, 110), width=6)
        d.line([(k, H - 96), (k + 18, H - 96)], fill=(245, 210, 110), width=6)
        d.line([(96, k), (96, k + 18)], fill=(245, 210, 110), width=6)
        d.line([(W - 96, k), (W - 96, k + 18)], fill=(245, 210, 110), width=6)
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


def add_torus(name, loc, major_r, minor_r, mat, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=major_r, minor_radius=minor_r, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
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
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, -0.022, 0), rotation=(math.pi / 2, 0, 0))
    pl = bpy.context.active_object
    pl.name = name + "_Face"
    pl.scale = (width, height, 1.0)
    pl.data.materials.append(make_image_mat(name + "_Mat", img_path))
    pl.parent = root
    if backing_mat:
        add_box(name + "_Back", (0, 0.022, 0), (width + 0.05, 0.04, height + 0.05), backing_mat, parent=root)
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
    key_pose_loc_rot(obj, frame_on, scale=(target_scale[0] * 1.16, target_scale[1] * 1.16, target_scale[2] * 1.16), interp="BEZIER")
    key_pose_loc_rot(obj, frame_on + 4, scale=target_scale, interp="BEZIER")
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
        aliases = {
            "smug":      ["smug", "cool", "smirk", "wink", "smile"],
            "romantic":  ["cool", "smirk", "smile"],
            "disgust":   ["disgust", "cringe", "disbelief", "angry", "mad", "annoyed", "shocked", "sad"],
            "shocked":   ["shocked", "shock", "surprised", "panic", "scared", "roar", "angry", "sad"],
            "panic":     ["panic", "shocked", "scared", "roar", "nervous", "angry", "sad"],
            "horror":    ["shocked", "roar", "panic", "scared", "sad", "nervous"],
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

    def pose(self, frame, style="idle", head_yaw=0.0, snap=True):
        if snap and frame > 1:
            for k in ("l_arm", "r_arm", "l_leg", "r_leg", "head"):
                pv = self.pivots.get(k)
                if pv:
                    set_key(pv, "rotation_euler", frame - 1, interp="CONSTANT")

        presets = {
            "idle":         {"l_arm": (0.0, -0.05, 0.0),    "r_arm": (0.0, 0.05, 0.0),     "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "adjust_tie":   {"l_arm": (-1.15, 0.25, 0.0),   "r_arm": (-1.15, -0.25, 0.0),  "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "gesture_one":  {"l_arm": (-1.28, -0.24, 0.0),  "r_arm": (-0.18, 0.08, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "explain":      {"l_arm": (-1.05, -0.30, 0.0),  "r_arm": (-1.05, 0.30, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "thumbs_up":    {"l_arm": (0.05, -0.05, 0.0),   "r_arm": (-1.45, 0.14, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "crank_dial":   {"l_arm": (-0.25, -0.10, 0.0),  "r_arm": (-1.35, 0.12, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "point_l":      {"l_arm": (-1.42, -0.58, 0.0),  "r_arm": (-0.12, 0.08, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "point_r":      {"l_arm": (-0.12, -0.08, 0.0),  "r_arm": (-1.42, 0.58, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "hold_r":       {"l_arm": (0.04, -0.04, 0.0),   "r_arm": (-1.28, 0.06, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "hold_both":    {"l_arm": (-0.95, 0.14, 0.0),   "r_arm": (-0.95, -0.14, 0.0),  "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "hold_bear":    {"l_arm": (-1.08, 0.24, 0.0),   "r_arm": (-0.76, -0.22, 0.0),  "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "shrug_bear":   {"l_arm": (-0.75, -0.22, 0.0),  "r_arm": (-0.58, 0.18, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "panic":        {"l_arm": (-1.68, -0.68, 0.0),  "r_arm": (-1.68, 0.68, 0.0),   "l_leg": (0.06, 0, 0),    "r_leg": (-0.06, 0, 0)},
            "crossed":      {"l_arm": (-0.85, 0.38, 0.0),   "r_arm": (-0.85, -0.38, 0.0),  "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
            "laugh_hold":   {"l_arm": (-1.22, -0.06, 0.0),  "r_arm": (-0.65, 0.32, 0.0),   "l_leg": (0, 0, 0),       "r_leg": (0, 0, 0)},
        }
        p = presets.get(style, presets["idle"])
        for k in ("l_arm", "r_arm", "l_leg", "r_leg"):
            pv = self.pivots.get(k)
            if pv:
                key_pose_loc_rot(pv, frame, rot=p[k], interp="BEZIER")

        hp = self.pivots.get("head")
        if hp:
            key_pose_loc_rot(hp, frame, rot=(0.0, 0.0, head_yaw), interp="BEZIER")

    def add_idle_life(self, f0, f1, base_loc, rot_z, base_lean=0.0, period=12):
        f = f0
        step = 0
        while f <= f1:
            dz = 0.012 if (step % 2 == 1) else 0.0
            sway_y = 0.024 * (1 if (step % 2 == 1) else -1) if (f < f1) else 0.0
            lean = base_lean + (0.018 if (step % 2 == 1) else 0.0)
            key_pose_loc_rot(
                self.root, f,
                loc=(base_loc[0], base_loc[1], base_loc[2] + dz),
                rot=(lean, sway_y, rot_z),
                interp="BEZIER"
            )
            f += period
            step += 1

    def gesture_cycle(self, f0, f1, style_a, style_b, head_yaw=0.0, period=12):
        f = f0
        idx = 0
        while f < f1:
            self.pose(f, style_a if (idx % 2 == 0) else style_b, head_yaw=head_yaw, snap=(idx == 0))
            f += period
            idx += 1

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


def attach_tuxedo_to_hero(hero):
    """Tailored black tuxedo jacket + white dress shirt + red bow tie covering Hero's street shirt (z=0.68..1.11, strictly below chin!)."""
    m_tux = make_mat("TuxedoBlack", (0.03, 0.03, 0.04), rough=0.32)
    m_lapel = make_mat("TuxedoSatinLapel", (0.08, 0.08, 0.10), rough=0.18)
    m_shirt = make_mat("DressShirtWhite", (0.98, 0.98, 0.99), rough=0.28)
    m_bowtie = make_mat("BowTieRed", (0.88, 0.05, 0.10), rough=0.22)
    m_gold = make_mat("TuxButtonGold", (0.98, 0.80, 0.16), rough=0.16, metallic=0.90)

    # Visually verified from ep5_v3/v4 renders: Hero's waist is z=0.68, chin/neck is z=1.12, torso depth ~0.30
    tw, td, th = 0.58, 0.36, 0.43
    tux = bpy.data.objects.new("HeroTuxedoRoot", None)
    bpy.context.scene.collection.objects.link(tux)
    tux.parent = hero.root
    tux.location = (0.0, 0.0, 0.895)

    # Outer tailored black tuxedo shell (cleanly covers "DONT MESS WITH ME" tee front & back)
    add_box("TuxJacket", (0, 0, 0), (tw, td, th), m_tux, parent=tux)
    front_y = -td * 0.5 - 0.006
    # Crisp white dress shirt V-bib
    add_box("TuxShirtBib", (0, front_y, th * 0.06), (tw * 0.30, 0.014, th * 0.82), m_shirt, parent=tux)
    # Glossy satin lapels framing the white shirt
    add_box("TuxLapelL", (-tw * 0.17, front_y - 0.005, th * 0.10), (tw * 0.11, 0.015, th * 0.62), m_lapel, rot=(0, -0.22, 0), parent=tux)
    add_box("TuxLapelR", (tw * 0.17, front_y - 0.005, th * 0.10), (tw * 0.11, 0.015, th * 0.62), m_lapel, rot=(0, 0.22, 0), parent=tux)
    # Red bow tie right at the top collar + gold buttons
    bow_z = th * 0.38
    add_box("BowTieKnot", (0, front_y - 0.014, bow_z), (0.042, 0.022, 0.036), m_bowtie, parent=tux)
    add_box("BowTieWingL", (-0.056, front_y - 0.012, bow_z), (0.076, 0.020, 0.056), m_bowtie, rot=(0, 0.16, 0), parent=tux)
    add_box("BowTieWingR", (0.056, front_y - 0.012, bow_z), (0.076, 0.020, 0.056), m_bowtie, rot=(0, -0.16, 0), parent=tux)
    for bz in (th * 0.02, -th * 0.16):
        add_sphere(f"TuxBtn_{bz:.2f}", (0, front_y - 0.012, bz), 0.016, m_gold, parent=tux)
    return tux


def build_city_rooftop_terrace():
    """LOCATION 1 (S01-S12): Open-air Sunset City Rooftop Terrace with skyline, glowing string lights, glass railing & stairwell door!"""
    m_slate = make_tile_mat("RooftopSlate", (0.26, 0.28, 0.32), (0.20, 0.22, 0.26), (0.10, 0.11, 0.13), scale=3.8, rough=0.30)
    m_concrete = make_mat("ParapetConcrete", (0.72, 0.70, 0.68), rough=0.65, use_ao=True)
    m_steel = make_mat("RailingSteel", (0.14, 0.15, 0.18), rough=0.25, metallic=0.85)
    m_glass_rail = make_mat("RailingGlassTint", (0.45, 0.68, 0.85), rough=0.08, metallic=0.15, emit=0.06)
    m_brick = make_mat("StairwellBrick", (0.56, 0.24, 0.18), rough=0.65, use_ao=True)
    m_trim = make_mat("RoofTrimWhite", (0.95, 0.95, 0.96), rough=0.38)
    m_door = make_mat("RooftopDoorSteel", (0.24, 0.32, 0.42), rough=0.32, metallic=0.35)
    m_gold = make_mat("BrightGold", (0.96, 0.76, 0.16), rough=0.16, metallic=0.88)
    m_cloth = make_mat("WhiteTablecloth", (0.98, 0.98, 0.99), rough=0.45, use_ao=True)
    m_bulb = make_mat("StringLightBulb", (1.0, 0.84, 0.35), rough=0.10, emit=5.5)
    m_flame = make_mat("CandleFlame", (1.0, 0.78, 0.16), rough=0.10, emit=3.8)
    m_rose = make_mat("RoseRed", (0.90, 0.06, 0.14), rough=0.30)
    m_stem = make_mat("RoseGreen", (0.12, 0.56, 0.16), rough=0.50)
    m_planter = make_mat("PlanterWood", (0.38, 0.20, 0.10), rough=0.55)
    m_bush = make_mat("RooftopBush", (0.12, 0.48, 0.16), rough=0.65)

    # 1. Rooftop Slate Tile Terrace Floor (11m x 9m)
    add_box("RooftopFloor", (-0.5, 0.2, -0.15), (12.0, 10.0, 0.30), m_slate)

    # 2. Low Perimeter Parapet Curb + Sleek Black Steel Railing Posts & Top Rail (open view to city skyline!)
    add_box("ParapetBack", (-0.5, 3.65, 0.22), (11.6, 0.28, 0.44), m_concrete)
    add_box("ParapetLeft", (-6.15, 0.2, 0.22), (0.28, 9.6, 0.44), m_concrete)
    add_cyl("TopRailBack", (-0.5, 3.65, 1.18), 0.035, 11.4, m_steel, rot=(0, math.pi / 2, 0))
    add_cyl("MidRailBack", (-0.5, 3.65, 0.78), 0.022, 11.4, m_steel, rot=(0, math.pi / 2, 0))
    for rx in (-5.5, -3.5, -1.5, 0.5, 2.5):
        add_box(f"RailPost_{rx}", (rx, 3.65, 0.80), (0.07, 0.07, 0.80), m_steel)

    # 3. Rooftop Planter Boxes with Greenery along the back railing
    for pi, px in enumerate((-3.2, 1.5)):
        add_box(f"PlanterBox_{pi}", (px, 3.15, 0.30), (1.35, 0.52, 0.60), m_planter)
        for bi, bx in enumerate((-0.42, 0.0, 0.42)):
            add_sphere(f"PlanterBush_{pi}_{bi}", (px + bx, 3.15, 0.74), 0.34, m_bush, scale=(1.0, 0.85, 0.80))

    # 4. Overhead Warm Cafe String Lights strung between 4 tall corner poles!
    pole_coords = [(-4.2, 3.45), (2.7, 3.45), (-4.2, -2.8), (2.7, -2.8)]
    for pi, (px, py) in enumerate(pole_coords):
        add_cyl(f"LightPole_{pi}", (px, py, 1.85), 0.045, 3.70, m_steel)
    # Two horizontal strands of glowing warm festoon bulbs across the sky!
    for si, sy in enumerate((3.40, 0.85)):
        add_cyl(f"LightWire_{si}", (-0.75, sy, 3.55), 0.012, 6.95, m_steel, rot=(0, math.pi / 2, 0))
        for bi in range(11):
            t = bi / 10.0
            bx = -3.9 + t * 6.3
            sag = -0.32 * math.sin(t * math.pi)
            add_sphere(f"CafeBulb_{si}_{bi}", (bx, sy, 3.50 + sag), 0.065, m_bulb)

    # 5. Rooftop Stairwell Access Housing on the Right (x = 3.35) with opening doorway!
    add_box("StairwellMain", (4.75, 0.25, 1.65), (2.85, 4.2, 3.30), m_brick)
    add_box("StairwellRoof", (4.75, 0.25, 3.38), (3.10, 4.5, 0.20), m_concrete)
    add_box("EntryJambL", (3.30, -0.82, 1.35), (0.16, 0.12, 2.70), m_trim)
    add_box("EntryJambR", (3.30, 0.32, 1.35), (0.16, 0.12, 2.70), m_trim)
    add_box("EntryHeader", (3.30, -0.25, 2.66), (0.16, 1.26, 0.14), m_trim)
    m_stair_dark = make_mat("StairInterior", (0.10, 0.11, 0.14), rough=0.9)
    add_box("StairRecess", (3.38, -0.25, 1.32), (0.04, 1.00, 2.58), m_stair_dark)
    door_pivot = bpy.data.objects.new("RooftopDoorPivot", None)
    bpy.context.scene.collection.objects.link(door_pivot)
    door_pivot.location = (3.28, 0.26, 0.0)
    add_box("RooftopDoorMesh", (0.0, -0.50, 1.30), (0.08, 0.98, 2.58), m_door, parent=door_pivot)
    add_sphere("RooftopDoorKnob", (-0.07, -0.86, 1.15), 0.055, m_gold, parent=door_pivot)

    # 6. Full 3D City Skyline Skyscrapers around the Rooftop (y = 14..30) with glowing sunset windows!
    bldg_mats = [
        make_mat("SkyscraperNavy", (0.18, 0.22, 0.32), rough=0.55),
        make_mat("SkyscraperSlate", (0.26, 0.28, 0.36), rough=0.50),
        make_mat("SkyscraperWarm", (0.34, 0.26, 0.30), rough=0.55),
    ]
    m_win_warm = make_mat("CityWindowWarm", (1.0, 0.82, 0.36), rough=0.15, emit=2.6)
    m_win_cyan = make_mat("CityWindowCyan", (0.45, 0.85, 1.0), rough=0.15, emit=1.8)
    rng_c = random.Random(101)
    skyline_specs = [
        (-15.5, 18.0, 3.6, 14.0), (-11.0, 16.5, 3.4, 18.5), (-6.8, 19.5, 4.0, 22.0),
        (-2.5, 17.0, 3.4, 16.5), (1.8, 20.5, 4.2, 24.0),   (6.4, 17.5, 3.8, 17.0),
        (11.2, 19.0, 3.8, 20.0), (15.5, 18.0, 3.6, 15.0),
        (-13.0, 25.0, 4.5, 25.0), (-4.8, 26.5, 4.6, 28.0), (4.2, 26.0, 4.5, 27.0), (12.8, 25.0, 4.4, 23.0),
    ]
    for bi, (bx, by, bw, bh) in enumerate(skyline_specs):
        bmat = bldg_mats[bi % len(bldg_mats)]
        base_z = -6.0
        add_box(f"Skyscraper_{bi}", (bx, by, base_z + bh * 0.5), (bw, bw * 0.85, bh), bmat)
        # Add glowing window bands on front face facing camera (-Y)
        wmat = m_win_warm if (bi % 3 != 0) else m_win_cyan
        wy = by - bw * 0.43 - 0.04
        for wz in range(2, int(bh) - 1, 2):
            if rng_c.random() > 0.25:
                add_box(f"CityWin_{bi}_{wz}", (bx, wy, base_z + wz), (bw * 0.72, 0.06, 0.55), wmat)

    # 7. Red Carpet Runner + Fancy Candlelit Dinner Table (x = -1.35, y = 0.25)
    rug_png = render_rug_png("stitched_red_rug.png")
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.05, 0.05, 0.012))
    rug_pl = bpy.context.active_object
    rug_pl.name = "RooftopRedCarpet"
    rug_pl.scale = (2.45, 2.25, 1.0)
    rug_pl.data.materials.append(make_image_mat("StitchedRugMat", rug_png, emit=0.05))

    table = bpy.data.objects.new("CandleTableRoot", None)
    bpy.context.scene.collection.objects.link(table)
    table.location = (-1.35, 0.25, 0.0)
    add_cyl("TablePedestal", (0, 0, 0.42), 0.09, 0.84, m_gold, parent=table)
    add_cyl("TableBase", (0, 0, 0.03), 0.40, 0.06, m_gold, parent=table)
    add_cyl("TableTop", (0, 0, 0.86), 0.62, 0.08, m_cloth, verts=36, parent=table)
    add_cyl("TableClothSkirt", (0, 0, 0.64), 0.61, 0.42, m_cloth, verts=36, parent=table)
    add_cyl("TableGoldTrim", (0, 0, 0.83), 0.63, 0.03, m_gold, verts=36, parent=table)
    add_cyl("PlateL", (-0.30, 0.0, 0.91), 0.16, 0.02, m_trim, parent=table)
    add_cyl("PlateR", (0.30, 0.0, 0.91), 0.16, 0.02, m_trim, parent=table)
    add_cyl("RoseVase", (0.0, 0.14, 0.98), 0.055, 0.18, m_gold, parent=table)
    add_cyl("RoseStem", (0.0, 0.14, 1.12), 0.012, 0.18, m_stem, parent=table)
    add_sphere("RoseBud", (0.0, 0.14, 1.22), 0.055, m_rose, parent=table)
    for ci, (cx, cy, ch) in enumerate([(-0.20, -0.14, 0.18), (0.0, -0.19, 0.24), (0.20, -0.14, 0.18)]):
        add_cyl(f"CandleStick_{ci}", (cx, cy, 0.90 + ch * 0.5), 0.025, ch, m_trim, parent=table)
        add_sphere(f"CandleFlame_{ci}", (cx, cy, 0.90 + ch + 0.035), 0.034, m_flame, scale=(0.8, 0.8, 1.45), parent=table)

    return {"door_pivot": door_pivot, "table": table}


def build_school_hallway():
    """LOCATION 2 (S13-S14): High School Hallway at X = 30.0 with blue lockers, tiled floor, classroom door & bulletin board!"""
    ox = SCHOOL_X
    m_floor = make_tile_mat("SchoolTileFloor", (0.86, 0.85, 0.82), (0.76, 0.78, 0.82), (0.45, 0.46, 0.48), scale=5.5, rough=0.22)
    m_wall = make_mat("SchoolWallCream", (0.94, 0.91, 0.84), rough=0.60, use_ao=True)
    m_stripe = make_mat("SchoolStripeBlue", (0.14, 0.36, 0.68), rough=0.50)
    m_locker = make_mat("LockerBlue", (0.18, 0.46, 0.78), rough=0.32, metallic=0.45, use_ao=True)
    m_locker_gap = make_mat("LockerSeam", (0.06, 0.12, 0.20), rough=0.70)
    m_silver = make_mat("LockerHandle", (0.86, 0.88, 0.92), rough=0.20, metallic=0.88)
    m_ceiling = make_mat("SchoolCeiling", (0.96, 0.96, 0.97), rough=0.55)
    m_fluoro = make_mat("FluoroLight", (1.0, 0.99, 0.96), rough=0.10, emit=3.5)
    m_cork = make_mat("BulletinCork", (0.64, 0.42, 0.22), rough=0.75)

    # Hallway floor, back wall, ceiling, and overhead fluorescent lights
    add_box("SchoolFloor", (ox, 0.0, -0.05), (12.0, 8.0, 0.10), m_floor)
    add_box("SchoolBackWall", (ox, 2.35, 1.90), (12.0, 0.22, 3.80), m_wall)
    add_box("SchoolStripe", (ox, 2.22, 2.45), (11.8, 0.04, 0.22), m_stripe)
    add_box("SchoolCeiling", (ox, 0.0, 3.75), (12.0, 8.0, 0.16), m_ceiling)
    for lx in (-2.5, 0.0, 2.5):
        add_box(f"SchoolLight_{lx}", (ox + lx, 0.4, 3.65), (1.4, 0.42, 0.04), m_fluoro)

    # Row of 10 metallic blue school lockers along the back wall!
    for li in range(10):
        lx = ox - 3.6 + li * 0.76
        add_box(f"LockerBody_{li}", (lx, 1.98, 1.05), (0.70, 0.52, 2.10), m_locker)
        add_box(f"LockerVentTop_{li}", (lx, 1.71, 1.82), (0.42, 0.02, 0.04), m_locker_gap)
        add_box(f"LockerVentMid_{li}", (lx, 1.71, 1.72), (0.42, 0.02, 0.04), m_locker_gap)
        add_box(f"LockerHandle_{li}", (lx + 0.24, 1.70, 1.12), (0.04, 0.04, 0.16), m_silver)

    # School Hallway Overhead Light (illuminates S13-S14 cleanly!)
    sc = bpy.context.scene
    sch_data = bpy.data.lights.new("SchoolHallKey", type="AREA")
    sch_data.energy = 210
    sch_data.size = 3.2
    sch_data.color = (1.0, 0.98, 0.94)
    sch_obj = bpy.data.objects.new("SchoolHallKey", sch_data)
    sc.collection.objects.link(sch_obj)
    sch_obj.location = (ox, -0.2, 3.55)

    sch_fill = bpy.data.lights.new("SchoolHallFill", type="AREA")
    sch_fill.energy = 85
    sch_fill.size = 4.0
    sch_fill.color = (1.0, 0.99, 0.98)
    sch_fobj = bpy.data.objects.new("SchoolHallFill", sch_fill)
    sc.collection.objects.link(sch_fobj)
    sch_fobj.location = (ox, -3.2, 2.1)
    sch_fobj.rotation_euler = (1.05, 0.0, 0.0)

    # Giant Bold "TEDDY BEAR BOY" School Hallway Banner right above lockers (clearly readable in S13 & S14!)
    board_png = render_sign_png(
        "school_teddy_banner.png",
        [("TEDDY BEAR BOY", 108)],
        bg=(255, 232, 42),
        border=(215, 22, 22),
        colors=[(205, 16, 16)],
        size=(1200, 360),
    )
    add_sign_panel("SchoolTeddyBanner", (ox - 0.10, 2.18, 2.68), 2.55, 0.76, board_png, backing_mat=m_stripe)


def build_props_and_fx(hero, brother):
    m_spk_body = make_mat("SpeakerBlack", (0.07, 0.07, 0.09), rough=0.30)
    m_spk_trim = make_mat("SpeakerNeonRed", (0.98, 0.12, 0.22), rough=0.20, emit=1.4)
    m_woofer = make_mat("WooferCone", (0.18, 0.20, 0.24), rough=0.35, metallic=0.5)
    m_gold = make_mat("DialGold", (0.98, 0.78, 0.14), rough=0.16, metallic=0.88)
    m_bear_pink = make_mat("TeddyPink", (1.0, 0.36, 0.68), rough=0.72)
    m_bear_snout = make_mat("TeddySnout", (1.0, 0.82, 0.88), rough=0.60)
    m_bear_eye = make_mat("TeddyEye", (0.04, 0.04, 0.05), rough=0.2)
    m_bow_blue = make_mat("TeddyBowBlue", (0.18, 0.68, 1.0), rough=0.35)
    m_bottle_milk = make_mat("BabyBottleMilk", (0.96, 0.97, 1.0), rough=0.22)
    m_bottle_ring = make_mat("BabyBottleRing", (0.20, 0.72, 1.0), rough=0.30)
    m_nipple = make_mat("BabyBottleNipple", (0.98, 0.76, 0.32), rough=0.35)
    m_heart = make_mat("RomanticHeart", (1.0, 0.16, 0.44), rough=0.25, emit=1.6)
    m_fart = make_mat("CartoonFartGreen", (0.42, 0.78, 0.14), rough=0.75, emit=0.45)
    m_wave_pink = make_mat("SoundWavePink", (1.0, 0.22, 0.65), rough=0.20, emit=2.2)
    m_sweat = make_mat("SweatDropBlue", (0.18, 0.72, 1.0), rough=0.08, emit=0.55)

    # 1. Giant Bluetooth Party Speaker Stand on Rooftop (x = -0.15, y = 1.45)
    speaker = bpy.data.objects.new("GiantSpeakerRoot", None)
    bpy.context.scene.collection.objects.link(speaker)
    speaker.location = (-0.15, 1.45, 0.0)
    speaker.rotation_euler = (0.0, 0.0, -0.22)
    add_box("SpeakerBox", (0, 0, 0.68), (0.64, 0.52, 1.36), m_spk_body, parent=speaker)
    add_box("SpeakerRim", (0, -0.265, 0.68), (0.68, 0.03, 1.40), m_spk_trim, parent=speaker)
    add_cyl("WooferBot", (0, -0.27, 0.42), 0.21, 0.05, m_woofer, rot=(math.pi / 2, 0, 0), parent=speaker)
    add_torus("WooferGlowBot", (0, -0.28, 0.42), 0.21, 0.022, m_spk_trim, rot=(math.pi / 2, 0, 0), parent=speaker)
    add_cyl("WooferTop", (0, -0.27, 0.94), 0.16, 0.05, m_woofer, rot=(math.pi / 2, 0, 0), parent=speaker)
    add_torus("WooferGlowTop", (0, -0.28, 0.94), 0.16, 0.020, m_spk_trim, rot=(math.pi / 2, 0, 0), parent=speaker)
    vol_knob = add_cyl("VolumeKnob", (0.16, -0.05, 1.42), 0.085, 0.12, m_gold, parent=speaker)
    add_box("KnobPointer", (0.16, -0.11, 1.48), (0.025, 0.08, 0.025), m_spk_trim, parent=speaker)

    # 2. Floating 3D Pink Hearts above Candlelit Dinner Table (S01-S03)
    hearts = []
    for hi in range(6):
        h = bpy.data.objects.new(f"HeartFX_{hi}", None)
        bpy.context.scene.collection.objects.link(h)
        add_sphere(f"HeartL_{hi}", (-0.045, 0, 0.02), 0.055, m_heart, parent=h)
        add_sphere(f"HeartR_{hi}", (0.045, 0, 0.02), 0.055, m_heart, parent=h)
        add_box(f"HeartTip_{hi}", (0, 0, -0.02), (0.08, 0.06, 0.08), m_heart, rot=(0, math.pi / 4, 0), parent=h)
        hearts.append(h)

    # 3. Cartoon Green Fart Clouds + Speaker Shockwave Rings (S06-S07)
    fart_clouds = [add_sphere(f"FartCloud_{i}", (0.0, 1.1, 0.8), 0.12 + (i % 3) * 0.035, m_fart) for i in range(10)]
    shock_rings = [add_torus(f"ShockRing_{i}", (-0.15, 1.15, 0.68), 0.28, 0.03, m_wave_pink, rot=(math.pi / 2, 0, 0)) for i in range(4)]

    # 4. Pink Secret Sign held by BROTHER's hand in S08 (NO floating board!)
    voice_png = render_sign_png(
        "speaker_voice_bubble.png",
        [('"I STILL SLEEP WITH', 68), ('A PINK TEDDY BEAR!"', 70)],
        bg=(255, 240, 246),
        border=(235, 32, 118),
        colors=[(24, 22, 28), (215, 20, 102)],
        size=(1024, 560),
    )
    voice_sign = bpy.data.objects.new("SpeakerVoiceSign", None)
    bpy.context.scene.collection.objects.link(voice_sign)
    voice_sign.parent = brother.hand_sockets["l_arm"]
    voice_sign.location = (-0.06, -0.06, 0.08)
    add_sign_panel("SpeakerVoiceFace", (0, 0, 0), 0.88, 0.48, voice_png, parent=voice_sign, backing_mat=m_wave_pink)

    # 5. Giant Plush PINK TEDDY BEAR hugged snugly under Hero's RIGHT arm (r_arm pivot, touching arm & chest!)
    teddy = bpy.data.objects.new("GiantPinkTeddyRoot", None)
    bpy.context.scene.collection.objects.link(teddy)
    teddy.parent = hero.pivots["r_arm"]
    teddy.location = (0.04, -0.02, -0.32)
    teddy.rotation_euler = (0.18, 0.0, 0.15)
    add_sphere("BearBelly", (0, 0, 0.0), 0.22, m_bear_pink, scale=(1.0, 0.88, 1.15), parent=teddy)
    add_sphere("BearTummyPatch", (0, -0.16, -0.01), 0.13, m_bear_snout, scale=(0.95, 0.45, 1.05), parent=teddy)
    add_sphere("BearHead", (0, -0.02, 0.30), 0.18, m_bear_pink, parent=teddy)
    add_sphere("BearEarL", (-0.14, -0.02, 0.44), 0.065, m_bear_pink, parent=teddy)
    add_sphere("BearEarR", (0.14, -0.02, 0.44), 0.065, m_bear_pink, parent=teddy)
    add_sphere("BearSnout", (0, -0.17, 0.27), 0.075, m_bear_snout, scale=(1.1, 0.75, 0.85), parent=teddy)
    add_sphere("BearNose", (0, -0.22, 0.29), 0.024, m_bear_eye, parent=teddy)
    add_sphere("BearEyeL", (-0.065, -0.16, 0.34), 0.022, m_bear_eye, parent=teddy)
    add_sphere("BearEyeR", (0.065, -0.16, 0.34), 0.022, m_bear_eye, parent=teddy)
    add_box("BearBow", (0, -0.17, 0.15), (0.14, 0.04, 0.055), m_bow_blue, parent=teddy)
    add_sphere("BearArmL", (-0.23, -0.04, 0.06), 0.075, m_bear_pink, scale=(0.85, 0.85, 1.35), parent=teddy)
    add_sphere("BearArmR", (0.23, -0.04, 0.06), 0.075, m_bear_pink, scale=(0.85, 0.85, 1.35), parent=teddy)
    add_sphere("BearLegL", (-0.12, -0.06, -0.22), 0.085, m_bear_pink, scale=(0.9, 1.25, 0.85), parent=teddy)
    add_sphere("BearLegR", (0.12, -0.06, -0.22), 0.085, m_bear_pink, scale=(0.9, 1.25, 0.85), parent=teddy)

    # 6. Giant BABY BOTTLE gripped directly inside Hero's LEFT hand (l_arm socket, hand touching bottle!)
    bottle = bpy.data.objects.new("GiantBabyBottleRoot", None)
    bpy.context.scene.collection.objects.link(bottle)
    bottle.parent = hero.hand_sockets["l_arm"]
    bottle.location = (0.0, 0.01, 0.04)
    bottle.rotation_euler = (0.15, 0.14, 0.0)
    add_cyl("BottleBody", (0, 0, 0.0), 0.075, 0.28, m_bottle_milk, parent=bottle)
    add_cyl("BottleCollar", (0, 0, 0.16), 0.082, 0.05, m_bottle_ring, parent=bottle)
    add_sphere("BottleNipple", (0, 0, 0.22), 0.038, m_nipple, scale=(0.9, 0.9, 1.45), parent=bottle)

    # 7. School Group Chat Poster held by laughing Brother in School Hallway (S13)
    school_png = render_sign_png(
        "school_chat_sign.png",
        [("TEDDY BEAR", 104), ("BOY!", 132)],
        bg=(255, 234, 48),
        border=(215, 20, 20),
        colors=[(20, 20, 26), (215, 18, 18)],
        size=(1024, 620),
    )
    school_sign = bpy.data.objects.new("SchoolChatSign", None)
    bpy.context.scene.collection.objects.link(school_sign)
    school_sign.parent = brother.hand_sockets["l_arm"]
    school_sign.location = (-0.22, -0.06, 0.08)
    add_sign_panel("SchoolSignFace", (0, 0, 0), 0.78, 0.46, school_png, parent=school_sign, backing_mat=m_gold)

    # 8. Cartoon Blue Sweat Drop anchored cleanly beside Hero's temple on hero.root (z = 1.58)!
    sweat_drop = bpy.data.objects.new("HeroSweatDrop", None)
    bpy.context.scene.collection.objects.link(sweat_drop)
    sweat_drop.parent = hero.root
    sweat_drop.location = (0.24, -0.22, 1.58)
    add_sphere("SweatDropMesh", (0, 0, 0), 0.042, m_sweat, scale=(0.75, 0.75, 1.45), parent=sweat_drop)

    return {
        "speaker": speaker,
        "vol_knob": vol_knob,
        "hearts": hearts,
        "fart_clouds": fart_clouds,
        "shock_rings": shock_rings,
        "voice_sign": voice_sign,
        "teddy": teddy,
        "bottle": bottle,
        "school_sign": school_sign,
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
    sc.view_settings.exposure = 0.05

    sc.eevee.taa_render_samples = int(cfg.get("samples", 16))
    if hasattr(sc.eevee, "use_gtao"):
        sc.eevee.use_gtao = True
        sc.eevee.gtao_distance = 0.8
        sc.eevee.gtao_factor = 1.2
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

    # Split World Shader via Light Path:
    # Cool blue/grey night rooftop sky + cool night ambient so warm orange candlelight pops!
    world = bpy.data.worlds.new("NightRooftopWorld")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    mix = nt.nodes.new("ShaderNodeMixShader")
    lp = nt.nodes.new("ShaderNodeLightPath")

    bg_lit = nt.nodes.new("ShaderNodeBackground")
    bg_lit.inputs[0].default_value = (0.48, 0.62, 0.88, 1.0)
    bg_lit.inputs[1].default_value = 0.34

    # Cool blue/grey night sky gradient for camera rays
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.02
    ramp.color_ramp.elements[0].color = (0.14, 0.22, 0.38, 1.0)  # Cool slate-blue city horizon
    e_mid = ramp.color_ramp.elements.new(0.22)
    e_mid.color = (0.07, 0.13, 0.28, 1.0)                        # Deep midnight blue
    ramp.color_ramp.elements[1].position = 0.55
    ramp.color_ramp.elements[1].color = (0.03, 0.05, 0.14, 1.0)  # Dark night zenith

    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs[1].default_value = 0.95

    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg_cam.inputs[0])
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg_lit.outputs["Background"], mix.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    # Cool blue/grey night moonlight key sun
    sun_data = bpy.data.lights.new("NightMoonKey", type="SUN")
    sun_data.energy = 1.15
    sun_data.color = (0.68, 0.80, 1.0)
    sun_obj = bpy.data.objects.new("NightMoonKey", sun_data)
    sc.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (0.85, 0.22, -0.58)

    # Cool blue-grey night rooftop front fill (subtle so warm candlelight dominates S01-S03)
    fill_data = bpy.data.lights.new("RooftopNightFill", type="AREA")
    fill_data.energy = 42
    fill_data.size = 4.5
    fill_data.color = (0.66, 0.80, 1.0)
    fill_obj = bpy.data.objects.new("RooftopNightFill", fill_data)
    sc.collection.objects.link(fill_obj)
    fill_obj.location = (-0.2, -3.0, 2.8)
    fill_obj.rotation_euler = (0.85, 0.0, 0.0)

    # STRONG WARM ORANGE CANDLELIGHT POINT LIGHTS near the dinner table (warm romantic glow in S01-S03!)
    candle_data = bpy.data.lights.new("CandlePointLight", type="POINT")
    candle_data.energy = 480
    candle_data.color = (1.0, 0.44, 0.07)
    candle_data.shadow_soft_size = 0.22
    candle_obj = bpy.data.objects.new("CandlePointLight", candle_data)
    sc.collection.objects.link(candle_obj)
    candle_obj.location = (-1.22, 0.12, 1.34)

    # Warm candlelight bounce onto Hero in S01-S03 (fades slightly once chaos starts so night sky stays cool blue)
    hero_glow_data = bpy.data.lights.new("CandleHeroBounce", type="POINT")
    hero_glow_data.energy = 260
    hero_glow_data.color = (1.0, 0.50, 0.12)
    hero_glow_data.shadow_soft_size = 0.25
    hero_glow_obj = bpy.data.objects.new("CandleHeroBounce", hero_glow_data)
    sc.collection.objects.link(hero_glow_obj)
    hero_glow_obj.location = (-0.58, -0.55, 1.36)
    hero_glow_data.keyframe_insert(data_path="energy", frame=1)
    hero_glow_data.keyframe_insert(data_path="energy", frame=sec(5.90))
    hero_glow_data.energy = 85
    hero_glow_data.keyframe_insert(data_path="energy", frame=sec(6.20))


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


def animate_episode(hero, brother, gf, world_objs, props, cam_rig, cam, cdata, tgt, tux=None):
    # Hide all transient props at frame 1
    for obj in [props["voice_sign"], props["teddy"], props["bottle"], props["school_sign"], props["sweat_drop"]] + props["hearts"] + props["fart_clouds"] + props["shock_rings"]:
        set_hierarchy_hidden(obj, 1, True)
        key_pose_loc_rot(obj, 1, scale=(0.001, 0.001, 0.001), interp="CONSTANT")
    key_pose_loc_rot(world_objs["door_pivot"], 1, rot=(0, 0, 0), interp="CONSTANT")
    key_pose_loc_rot(props["vol_knob"], 1, rot=(0, 0, 0), interp="CONSTANT")

    # ---------- LOCATION 1: SUNSET CITY ROOFTOP TERRACE (S01-S12) ----------

    # S01 (0.00 - 1.55s): "I wore a tuxedo," — Hero proudly adjusting his red bow tie on sunset city rooftop!
    hero.place(sec(0.0), (-0.45, -0.15, 0.0), rot_z=-0.22)
    hero.gesture_cycle(sec(0.0), sec(1.50), "adjust_tie", "gesture_one", head_yaw=0.0, period=12)
    hero.add_idle_life(sec(0.0), sec(1.50), (-0.45, -0.15, 0.0), -0.22)
    brother.place(sec(0.0), (0.65, 1.15, 0.0), rot_z=-0.35)
    brother.pose(sec(0.0), "idle", head_yaw=-0.12, snap=False)
    gf.place(sec(0.0), (6.5, -0.25, 0.0), rot_z=-math.pi / 2)
    gf.pose(sec(0.0), "idle", snap=False)

    # Floating 3D pink hearts over the candlelit dinner table (S01-S03)
    for hi, h in enumerate(props["hearts"]):
        f_on = sec(0.20) + hi * 14
        f_off = sec(5.90)
        pop_visible(h, f_on, frame_off=f_off, target_scale=(1, 1, 1))
        hx = -1.35 + ((hi % 3) - 1) * 0.28
        hy = 0.25 + ((hi % 2) - 0.5) * 0.25
        key_pose_loc_rot(h, f_on, loc=(hx, hy, 1.25), rot=(0, 0, 0.2 * hi), interp="BEZIER")
        key_pose_loc_rot(h, min(f_off - 2, f_on + 42), loc=(hx + 0.08, hy - 0.08, 2.05), rot=(0, 0, -0.3 * hi), interp="BEZIER")

    # S02 (1.55 - 3.45s): "...set up a fancy candlelit dinner for my girlfriend,"
    hero.place(sec(1.55), (-0.42, -0.15, 0.0), rot_z=-0.55)
    hero.gesture_cycle(sec(1.55), sec(3.40), "gesture_one", "explain", head_yaw=-0.10, period=12)
    hero.add_idle_life(sec(1.55), sec(3.40), (-0.42, -0.15, 0.0), -0.55)

    # S03 (3.45 - 5.95s): "...and told my brother, 'Bro, when she walks in, play my romantic love song on the speaker!'"
    hero.place(sec(3.45), (-0.25, 0.15, 0.0), rot_z=0.58)
    brother.place(sec(3.45), (0.68, 0.95, 0.0), rot_z=-0.55)
    hero.gesture_cycle(sec(3.45), sec(5.90), "explain", "point_l", head_yaw=0.0, period=12)
    hero.add_idle_life(sec(3.45), sec(5.90), (-0.25, 0.15, 0.0), 0.58)
    brother.gesture_cycle(sec(3.45), sec(5.90), "thumbs_up", "idle", head_yaw=0.0, period=14)
    brother.add_idle_life(sec(3.45), sec(5.90), (0.68, 0.95, 0.0), -0.55)

    # S04 (5.95 - 7.45s): "The second she arrived..." — Rooftop stairwell door swings open 90 deg, GF walks out smiling!
    key_pose_loc_rot(world_objs["door_pivot"], sec(5.95), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(7.35), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    gf.walk(sec(5.95), sec(7.35), (3.15, -0.25, 0.0), (1.75, -0.25, 0.0), rot_z=-0.75)
    hero.place(sec(5.95), (-0.35, -0.10, 0.0), rot_z=0.55)
    hero.pose(sec(5.98), "gesture_one", head_yaw=0.0)

    # S05 (7.45 - 9.10s): "...he cranked the volume to max and blasted..."
    brother.place(sec(7.45), (0.48, 1.25, 0.0), rot_z=-0.42)
    brother.gesture_cycle(sec(7.45), sec(9.05), "crank_dial", "gesture_one", head_yaw=0.0, period=8)
    brother.add_idle_life(sec(7.45), sec(9.05), (0.48, 1.25, 0.0), -0.42, period=10)
    key_pose_loc_rot(props["vol_knob"], sec(7.45), rot=(0, 0, 0), interp="BEZIER")
    key_pose_loc_rot(props["vol_knob"], sec(8.85), rot=(0, 0, 2.65), interp="BEZIER")

    # S06 (9.10 - 10.75s): "...loud fart noises!" — Brother pressing speaker button, Hero SHOCK, stink balls fade out in 8 frames!
    hero.place(sec(9.10), (-0.38, -0.15, 0.0), rot_z=0.10)
    hero.gesture_cycle(sec(9.10), sec(10.70), "panic", "explain", head_yaw=0.0, period=8)
    hero.add_idle_life(sec(9.10), sec(10.70), (-0.38, -0.15, 0.0), 0.10, period=8)
    # Brother clearly visible pressing the glowing button on top of the speaker!
    brother.place(sec(9.10), (0.42, 1.28, 0.0), rot_z=-0.52)
    brother.pose(sec(9.10), "crank_dial", head_yaw=0.0)
    brother.add_idle_life(sec(9.10), sec(10.70), (0.42, 1.28, 0.0), -0.52, period=10)
    gf.place(sec(9.10), (1.65, -0.25, 0.0), rot_z=-0.65)
    gf.pose(sec(9.12), "panic", head_yaw=0.0)

    # Green stink balls: drift slightly UP and fade/shrink out cleanly within 8 frames (NEVER linger on screen!)
    for i, fc in enumerate(props["fart_clouds"]):
        f_on = sec(9.10) + (i % 2)
        f_mid = f_on + 4
        f_off = f_on + 8
        set_hierarchy_hidden(fc, 1, True)
        set_hierarchy_hidden(fc, f_on - 1, True)
        set_hierarchy_hidden(fc, f_on, False)
        set_hierarchy_hidden(fc, f_off, True)
        ang = ((i / len(props["fart_clouds"])) - 0.30) * 0.85
        dist = 0.65 + (i % 3) * 0.22
        x0, y0, z0 = 0.05 + math.sin(ang) * 0.25, 0.95, 0.56 + (i % 2) * 0.22
        x1, y1, z1 = 0.18 + math.sin(ang) * dist, 0.95 - math.cos(ang) * dist * 0.55, z0 + 0.36 + (i % 3) * 0.08
        key_pose_loc_rot(fc, max(1, f_on - 1), loc=(x0, y0, z0), scale=(0.001, 0.001, 0.001), interp="CONSTANT")
        key_pose_loc_rot(fc, f_on, loc=(x0, y0, z0), scale=(0.95, 0.95, 0.95), interp="BEZIER")
        key_pose_loc_rot(fc, f_mid, loc=((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5), scale=(1.05, 1.05, 1.05), interp="BEZIER")
        key_pose_loc_rot(fc, f_off - 1, loc=(x1, y1, z1), scale=(0.08, 0.08, 0.08), interp="BEZIER")
        key_pose_loc_rot(fc, f_off, loc=(x1, y1, z1), scale=(0.001, 0.001, 0.001), interp="CONSTANT")

    for ri, sr in enumerate(props["shock_rings"]):
        f_on = sec(9.10) + ri * 6
        f_off = sec(15.10)
        pop_visible(sr, f_on, frame_off=f_off, target_scale=(1, 1, 1))
        key_pose_loc_rot(sr, f_on, loc=(-0.15, 1.10, 0.68), scale=(0.6, 0.6, 0.6), interp="BEZIER")
        key_pose_loc_rot(sr, f_on + 16, loc=(-0.15, 0.55, 0.68), scale=(3.2, 3.2, 3.2), interp="BEZIER")

    # S07 (10.75 - 12.45s): "Then a recording yelled," — Tight reaction close-up on GF with city skyline behind!
    gf.place(sec(10.75), (1.65, -0.25, 0.0), rot_z=-0.42)
    gf.gesture_cycle(sec(10.75), sec(12.40), "panic", "crossed", head_yaw=0.0, period=10)
    gf.add_idle_life(sec(10.75), sec(12.40), (1.65, -0.25, 0.0), -0.42, period=10)

    # S08 (12.45 - 15.15s): "'I still sleep with a pink teddy bear!'" — Brother holds up the pink secret sign beside panicking Hero!
    pop_visible(props["voice_sign"], sec(12.45), frame_off=sec(15.15), target_scale=(1, 1, 1))
    brother.place(sec(12.45), (0.48, 0.18, 0.0), rot_z=-0.22)
    brother.pose(sec(12.45), "laugh_hold", head_yaw=0.0)
    brother.add_idle_life(sec(12.45), sec(15.10), (0.48, 0.18, 0.0), -0.22, period=10)
    hero.place(sec(12.45), (-0.52, -0.15, 0.0), rot_z=0.18)
    hero.gesture_cycle(sec(12.45), sec(15.10), "panic", "explain", head_yaw=0.0, period=8)
    hero.add_idle_life(sec(12.45), sec(15.10), (-0.52, -0.15, 0.0), 0.18, period=8)

    # S09 (15.15 - 17.25s): "...and he shoved a giant teddy bear and a baby bottle into my hands!"
    brother.walk(sec(15.15), sec(15.95), (0.55, 0.95, 0.0), (0.28, -0.05, 0.0), rot_z=-1.05)
    brother.pose(sec(15.98), "point_r", head_yaw=0.0)
    hero.place(sec(15.15), (-0.55, -0.15, 0.0), rot_z=0.22)
    hero.pose(sec(15.45), "hold_bear", head_yaw=0.0)
    hero.add_idle_life(sec(15.45), sec(17.20), (-0.55, -0.15, 0.0), 0.22, period=10)
    pop_visible(props["teddy"], sec(15.45), target_scale=(1, 1, 1))
    pop_visible(props["bottle"], sec(15.45), target_scale=(1, 1, 1))

    # S10 (17.25 - 20.35s): "My girlfriend just stared in pure cringe..." — Stronger disgust + recoil from low angle!
    gf.place(sec(17.25), (1.55, -0.25, 0.0), rot_z=-0.28)
    gf.gesture_cycle(sec(17.25), sec(20.30), "crossed", "panic", head_yaw=0.10, period=14)
    gf.add_idle_life(sec(17.25), sec(20.30), (1.55, -0.25, 0.0), -0.28, base_lean=-0.10, period=12)

    # S11 (20.35 - 22.35s): "...and slowly backed out the door." — GF walks away out open rooftop door (BACK to camera!)
    key_pose_loc_rot(world_objs["door_pivot"], sec(20.35), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(22.25), rot=(0, 0, -math.pi / 2), interp="BEZIER")
    key_pose_loc_rot(world_objs["door_pivot"], sec(22.55), rot=(0, 0, 0), interp="BEZIER")
    gf.walk(sec(20.35), sec(22.20), (1.75, -0.25, 0.0), (3.45, -0.25, 0.0), rot_z=2.15, keep_arms=False)
    gf.place(sec(22.30), (6.5, -0.25, 0.0), rot_z=2.15)

    # S12 (22.35 - 24.10s): Mortified Hero left alone on sunset rooftop holding pink teddy bear & baby bottle + sweat drop!
    hero.place(sec(22.35), (-0.35, -0.15, 0.0), rot_z=0.10, lean_x=0.06)
    hero.pose(sec(22.38), "hold_bear", head_yaw=0.0)
    hero.add_idle_life(sec(22.35), sec(24.05), (-0.35, -0.15, 0.0), 0.10, base_lean=0.06, period=12)
    pop_visible(props["sweat_drop"], sec(22.38), target_scale=(1, 1, 1))

    # ---------- LOCATION 2: CUT TO SCHOOL HALLWAY (S13-S14 at X = 30.0) ----------

    # Hide dinner tuxedo when cutting to School Hallway (S13-S14 -> back in street clothes!)
    if tux is not None:
        set_hierarchy_hidden(tux, 1, False)
        set_hierarchy_hidden(tux, sec(24.10) - 1, False)
        set_hierarchy_hidden(tux, sec(24.10), True)

    # S13 (24.10 - 27.15s): "Now the whole school calls me Teddy bear boy." — Cut straight to blue school lockers!
    brother.place(sec(24.10), (SCHOOL_X + 0.65, -0.15, 0.0), rot_z=-0.22, interp="CONSTANT")
    brother.gesture_cycle(sec(24.10), sec(27.10), "laugh_hold", "point_r", head_yaw=0.0, period=10)
    brother.add_idle_life(sec(24.10), sec(27.10), (SCHOOL_X + 0.65, -0.15, 0.0), -0.22, period=10)
    pop_visible(props["school_sign"], sec(24.15), frame_off=sec(27.15), target_scale=(1, 1, 1))

    hero.place(sec(24.10), (SCHOOL_X - 0.45, -0.15, 0.0), rot_z=0.05, interp="CONSTANT")
    hero.pose(sec(24.15), "hold_bear", head_yaw=0.0)
    hero.add_idle_life(sec(24.10), sec(27.10), (SCHOOL_X - 0.45, -0.15, 0.0), 0.05, period=12)

    # S14 (27.15 - 28.84s): "Comment what you'd do." — Chest-up CTA close-up in front of school lockers!
    hero.place(sec(27.15), (SCHOOL_X - 0.35, -0.15, 0.0), rot_z=0.0, interp="CONSTANT")
    hero.gesture_cycle(sec(27.15), sec(28.80), "shrug_bear", "hold_bear", head_yaw=0.0, period=12)
    hero.add_idle_life(sec(27.15), sec(28.80), (SCHOOL_X - 0.35, -0.15, 0.0), 0.0, period=12)

    # ---------- NON-STOP XENOST FACE SWAPS ----------
    hero.set_faces([
        (sec(0.0), "smug"),
        (sec(1.55), "smug"),
        (sec(3.45), "romantic"),
        (sec(5.95), "smile"),
        (sec(9.10), "shocked"),
        (sec(10.75), "horror"),
        (sec(12.45), "roar"),
        (sec(15.15), "panic"),
        (sec(17.25), "horror"),
        (sec(22.35), "panic"),
        (sec(24.10), "horror"),
        (sec(27.15), "panic"),
    ])
    brother.set_faces([
        (sec(0.0), "smirk"),
        (sec(3.45), "smile"),
        (sec(7.45), "evil"),
        (sec(9.10), "laugh"),
        (sec(15.15), "evil"),
        (sec(24.10), "laugh"),
    ])
    gf.set_faces([
        (sec(0.0), "smile"),
        (sec(5.95), "smile"),
        (sec(9.10), "shocked"),
        (sec(10.75), "shocked"),
        (sec(17.25), "angry"),
        (sec(20.35), "angry"),
    ])

    # ---------- 14 DYNAMIC XENOST CAMERA SHOTS (ROOFTOP SKYLINE + SCHOOL HALLWAY CUT) ----------
    shots = [
        # S01: Sunset City Rooftop — Hero in tuxedo adjusting bow tie with skyline & string lights behind!
        (0.00,  1.55,  (-0.45, -2.95, 1.38), (-0.45, -2.65, 1.38), (-0.45, -0.15, 1.18), (-0.45, -0.15, 1.20), 36, 39,  0.0, None, 0.0),
        # S02: Medium-wide showing candlelit table + floating hearts + Hero + sunset skyscrapers!
        (1.55,  3.45,  (-0.85, -3.95, 1.44), (-0.85, -3.60, 1.42), (-0.85, 0.15, 1.08),  (-0.85, 0.15, 1.08),  34, 37,  0.0, None, 0.0),
        # S03: Medium 2-shot of Hero & Brother beside giant speaker with city skyline behind!
        (3.45,  5.95,  (0.20, -3.65, 1.42),  (0.20, -3.30, 1.42),  (0.20, 0.45, 1.14),   (0.20, 0.45, 1.14),   35, 38,  0.0, None, 0.0),
        # S04: Rooftop stairwell door opens 90 deg, GF steps out smiling!
        (5.95,  7.45,  (2.15, -3.75, 1.44),  (1.95, -3.40, 1.44),  (2.35, -0.25, 1.10),  (1.95, -0.25, 1.10),  37, 40,  0.0, None, 0.0),
        # S05: Brother's evil grin cranking speaker dial to MAX!
        (7.45,  9.10,  (0.22, -2.85, 1.44),  (0.22, -2.55, 1.44),  (0.22, 1.25, 1.20),   (0.22, 1.25, 1.22),   36, 39,  0.0, None, 0.0),
        # S06: FART BLAST! Dutch tilt + 4-frame shake as green fart clouds & shockwaves erupt!
        (9.10,  10.75, (-0.32, -4.75, 1.48), (-0.32, -4.40, 1.46), (-0.30, 0.40, 1.08),  (-0.30, 0.40, 1.08),  27, 29, -7.5, 9.15, 0.12),
        # S07: Tight reaction close-up on GF's shocked/disgusted face (Dutch tilt 7.5 deg)
        (10.75, 12.45, (1.65, -2.45, 1.42),  (1.65, -2.15, 1.42),  (1.65, -0.25, 1.24),  (1.65, -0.25, 1.26),  39, 43,  7.5, None, 0.0),
        # S08: Speaker speech bubble '"I STILL SLEEP WITH A PINK TEDDY BEAR!"' + panicking Hero (+ 4-frame shake)
        (12.45, 15.15, (-0.02, -3.95, 1.42), (-0.02, -3.65, 1.42), (-0.02, 0.05, 1.12),  (-0.02, 0.05, 1.12),  33, 36,  0.0, 12.55, 0.10),
        # S09: Snappy punch-in — Brother shoves giant pink teddy bear & baby bottle into Hero's hands!
        (15.15, 17.25, (-0.52, -2.55, 1.24), (-0.52, -2.25, 1.24), (-0.52, -0.15, 1.04), (-0.52, -0.15, 1.04), 42, 46, -5.0, None, 0.0),
        # S10: Tight reaction close-up on GF staring in pure cringe (Dutch tilt 8.0 deg)
        (17.25, 20.35, (1.35, -2.10, 0.84),  (1.35, -1.85, 0.84),  (1.55, -0.25, 1.36),  (1.55, -0.25, 1.38),  43, 47, -6.5, None, 0.0),
        # S11: Medium-wide tracking GF slowly backing out the rooftop door!
        (20.35, 22.35, (1.45, -3.35, 1.46),  (1.75, -3.15, 1.46),  (2.45, -0.25, 1.10),  (2.85, -0.25, 1.10),  35, 38,  0.0, None, 0.0),
        # S12: Mortified Hero alone on sunset rooftop holding teddy bear & baby bottle + temple sweat drop
        (22.35, 24.10, (-0.35, -2.20, 1.22), (-0.35, -1.92, 1.22), (-0.35, -0.15, 1.04), (-0.35, -0.15, 1.06), 44, 48,  0.0, None, 0.0),
        # S13: CUT TO SCHOOL HALLWAY (X = 30.0)! Blue lockers + laughing Brother with SCHOOL CHAT sign + Hero!
        (24.10, 27.15, (SCHOOL_X + 0.18, -4.45, 1.45), (SCHOOL_X + 0.18, -4.15, 1.45), (SCHOOL_X + 0.12, 0.25, 1.36),  (SCHOOL_X + 0.12, 0.25, 1.36),  29, 32, -5.0, None, 0.0),
        # S14: SCHOOL HALLWAY CTA close-up — Hero shrugging in front of blue lockers with pink teddy bear & baby bottle!
        (27.15, 28.84, (SCHOOL_X - 0.35, -2.85, 1.32), (SCHOOL_X - 0.35, -2.55, 1.32), (SCHOOL_X - 0.25, 0.15, 1.42),  (SCHOOL_X - 0.25, 0.15, 1.44),  35, 38,  0.0, None, 0.0),
    ]

    for s0, s1, c0, c1, t0, t1, l0, l1, roll_deg, shake_s, shake_amp in shots:
        f0 = sec(s0)
        f1 = max(f0 + 1, sec(s1) - 1)
        f_punch = min(f1 - 1, f0 + 6)
        c_mid = tuple(c0[i] + (c1[i] - c0[i]) * 0.75 for i in range(3))
        t_mid = tuple(t0[i] + (t1[i] - t0[i]) * 0.75 for i in range(3))
        l_mid = l0 + (l1 - l0) * 0.75

        key_pose_loc_rot(cam_rig, f0, loc=c0, interp="BEZIER")
        key_pose_loc_rot(cam_rig, f_punch, loc=c_mid, interp="LINEAR")
        key_pose_loc_rot(cam_rig, f1, loc=c1, interp="CONSTANT")

        key_pose_loc_rot(tgt, f0, loc=t0, interp="BEZIER")
        key_pose_loc_rot(tgt, f_punch, loc=t_mid, interp="LINEAR")
        key_pose_loc_rot(tgt, f1, loc=t1, interp="CONSTANT")

        key_pose_loc_rot(cam, f0, rot=(0.0, 0.0, math.radians(roll_deg)), interp="CONSTANT")
        key_pose_loc_rot(cam, f1, rot=(0.0, 0.0, math.radians(roll_deg)), interp="CONSTANT")

        cdata.lens = l0
        cdata.keyframe_insert(data_path="lens", frame=f0)
        cdata.lens = l_mid
        cdata.keyframe_insert(data_path="lens", frame=f_punch)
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
    world_objs = build_city_rooftop_terrace()
    build_school_hallway()

    hero = ActorRig("Hero", build_hero_red(), target_height=1.85)
    tux = attach_tuxedo_to_hero(hero)
    brother = ActorRig("Brother", build_hero_brother(location=(0, 0, 0), rot_z=0.0, default_face="smirk", name="HeroBrother"), target_height=1.90)
    gf = ActorRig("GF", build_hero_gf(location=(0, 0, 0), rot_z=0.0, default_face="smile", name="HeroGF"), target_height=1.78)

    props = build_props_and_fx(hero, brother)
    cam_rig, cam, cdata, tgt = build_camera()
    animate_episode(hero, brother, gf, world_objs, props, cam_rig, cam, cdata, tgt, tux=tux)

    sc = bpy.context.scene
    sc.frame_start = 1
    sc.frame_end = int(cfg.get("frames", 866))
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
