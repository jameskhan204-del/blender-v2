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
    chk.inputs["Color1"].default_value = (0.94, 0.91, 0.85, 1.0)
    chk.inputs["Color2"].default_value = (0.82, 0.77, 0.70, 1.0)
    chk.inputs["Scale"].default_value = 18.0

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.8
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.50

    bsdf.inputs["Roughness"].default_value = 0.18
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.60

    nt.links.new(tc.outputs["Object"], chk.inputs["Vector"])
    nt.links.new(chk.outputs["Color"], mix.inputs["A"])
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
    bsdf.inputs["Roughness"].default_value = 0.38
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


def render_sign_png(filename, lines, bg=(255, 252, 235), border=(30, 30, 35), colors=None, size=(1024, 512)):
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
        d.text((x + 4, y + 4), txt, font=font, fill=(180, 180, 185))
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
        add_box(name + "_Back", (0, 0.022, 0), (width + 0.06, 0.04, height + 0.06), backing_mat, parent=root)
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

        # Seal any open hand/wrist tubes (Rule 10)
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

    def pose(self, frame, style="idle", head_yaw=0.0, snap=True):
        """Rule 1 & 2: ONE locked pose until audio demands a change. Idle = arms straight down at 0 degrees."""
        if snap and frame > 1:
            for k in ("l_arm", "r_arm", "l_leg", "r_leg", "head"):
                pv = self.pivots.get(k)
                if pv:
                    set_key(pv, "rotation_euler", frame - 1, interp="CONSTANT")

        presets = {
            # Rule 1: Idle pose = arms straight down at the sides (0 degrees)!
            "idle":         {"l_arm": (0.0, 0.0, 0.0),      "r_arm": (0.0, 0.0, 0.0),      "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            # GF holding milkshake steadily in right hand (left arm straight down at 0 deg)
            "hold_shake":   {"l_arm": (0.0, 0.0, 0.0),      "r_arm": (-1.18, 0.0, 0.0),    "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            # GF dropping milkshake (right arm opens slightly outward in shock/disgust)
            "drop_shake":   {"l_arm": (-0.65, -0.25, 0.0),  "r_arm": (-0.95, 0.32, 0.0),   "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            # Brother begging/pleading hands held together in front of chest (ONE pose, zero wobble)
            "beg":          {"l_arm": (-1.15, 0.28, 0.0),   "r_arm": (-1.15, -0.28, 0.0),  "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            # Brother holding giant megaphone ready at chest height (right hand)
            "hold_mega":    {"l_arm": (0.0, 0.0, 0.0),      "r_arm": (-1.22, 0.04, 0.0),   "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            # Brother raising giant megaphone to mouth to scream!
            "yell_mega":    {"l_arm": (-0.45, -0.28, 0.0),  "r_arm": (-1.62, -0.14, 0.0),  "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            # Brother holding BOTH giant diaper (left hand) & sparkly pink pacifier (right hand) up clearly!
            "show_baby":    {"l_arm": (-1.28, -0.22, 0.0),  "r_arm": (-1.28, 0.22, 0.0),   "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            # Hero wide-eyed horror/shock recoil (arms spread cleanly outward, never touching head/face!)
            "shock":        {"l_arm": (-1.10, -0.45, 0.0),  "r_arm": (-1.10, 0.45, 0.0),   "l_leg": (0, 0, 0),    "r_leg": (0, 0, 0)},
            # Hero CTA shrug (25-degree wide outward shrug at waist/chest level, zero sleeve clipping!)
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

    def sprint(self, f0, f1, p0, p1, rot_z):
        """Fast sprint cycle for GF sprinting out the mall EXIT doors in S10."""
        steps = max(4, (f1 - f0) // 4)
        for i in range(steps + 1):
            t = i / steps
            f = int(round(f0 + t * (f1 - f0)))
            x = p0[0] + (p1[0] - p0[0]) * t
            y = p0[1] + (p1[1] - p0[1]) * t
            bob = (abs(math.sin(i * math.pi * 0.5)) * 0.045) if (0 < i < steps) else 0.0
            self.place(f, (x, y, bob), rot_z=rot_z, lean_x=0.14, interp="LINEAR")
            sw = 0.78 * (1 if i % 2 == 0 else -1) if i < steps else 0.0
            for k, sign in (("l_leg", 1), ("r_leg", -1), ("l_arm", -0.85), ("r_arm", 0.85)):
                pv = self.pivots.get(k)
                if pv:
                    key_pose_loc_rot(pv, f, rot=(sw * sign, 0.0, 0.0), interp="BEZIER")


def build_mall_shopper(name, loc, rot_z, shirt_rgb, pants_rgb, hair_rgb, skin_rgb=(0.95, 0.76, 0.58)):
    """Stylized blocky Roblox mall shopper holding a glowing smartphone steady (Rule 3 & Rule 10 closed meshes!)."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    root.location = loc
    root.rotation_euler = (0.0, 0.0, rot_z)

    m_skin = make_mat(f"{name}_Skin", skin_rgb, rough=0.42)
    m_shirt = make_mat(f"{name}_Shirt", shirt_rgb, rough=0.45)
    m_pants = make_mat(f"{name}_Pants", pants_rgb, rough=0.55)
    m_hair = make_mat(f"{name}_Hair", hair_rgb, rough=0.50)
    m_black = make_mat(f"{name}_Black", (0.04, 0.04, 0.05), rough=0.25)
    m_phone = make_mat(f"{name}_Phone", (0.10, 0.12, 0.16), rough=0.25)
    m_screen = make_mat(f"{name}_Screen", (0.35, 0.85, 1.0), rough=0.10, emit=2.2)
    m_mouth = make_mat(f"{name}_Laugh", (0.98, 0.98, 0.99), rough=0.30)

    # Legs, torso, head, hair (grounded at z=0.0, height ~1.78)
    add_box(f"{name}_LegL", (-0.13, 0, 0.35), (0.22, 0.24, 0.70), m_pants, parent=root)
    add_box(f"{name}_LegR", (0.13, 0, 0.35), (0.22, 0.24, 0.70), m_pants, parent=root)
    add_box(f"{name}_Torso", (0, 0, 0.98), (0.50, 0.28, 0.56), m_shirt, parent=root)
    add_box(f"{name}_Head", (0, 0, 1.46), (0.38, 0.36, 0.38), m_skin, parent=root)
    add_box(f"{name}_HairTop", (0, 0.02, 1.67), (0.42, 0.40, 0.12), m_hair, parent=root)
    # Laughing eyes & wide grinning mouth facing -Y
    add_box(f"{name}_EyeL", (-0.08, -0.185, 1.50), (0.055, 0.02, 0.045), m_black, parent=root)
    add_box(f"{name}_EyeR", (0.08, -0.185, 1.50), (0.055, 0.02, 0.045), m_black, parent=root)
    add_box(f"{name}_MouthBg", (0, -0.185, 1.38), (0.17, 0.02, 0.08), m_black, parent=root)
    add_box(f"{name}_Teeth", (0, -0.192, 1.40), (0.14, 0.01, 0.03), m_mouth, parent=root)
    # Left arm resting straight down (Rule 1), Right arm raised holding glowing smartphone steady (Rule 3)
    add_box(f"{name}_ArmL", (-0.36, 0, 0.98), (0.19, 0.22, 0.54), m_skin, parent=root)
    arm_r = add_box(f"{name}_ArmR", (0.36, -0.24, 1.16), (0.19, 0.52, 0.20), m_skin, rot=(0.25, 0, 0), parent=root)
    add_box(f"{name}_PhoneBody", (0.36, -0.52, 1.24), (0.11, 0.03, 0.20), m_phone, parent=root)
    add_box(f"{name}_PhoneGlow", (0.36, -0.50, 1.24), (0.09, 0.015, 0.16), m_screen, parent=root)
    return root


def build_fancy_shopping_mall():
    """Brand-new Open-World Shopping Mall Food Court & 2-Story Atrium (zero recycled living room/rooftop!)."""
    m_floor = make_marble_floor_mat("MallMarbleFloor")
    m_wall = make_mat("MallCreamWall", (0.94, 0.92, 0.88), rough=0.45, use_ao=True)
    m_column = make_mat("MallPillar", (0.97, 0.96, 0.94), rough=0.35, use_ao=True)
    m_gold = make_mat("MallGoldTrim", (0.94, 0.74, 0.18), rough=0.18, metallic=0.88)
    m_balcony = make_mat("BalconyFascia", (0.20, 0.24, 0.32), rough=0.40)
    m_glass = make_mat("MallGlassRail", (0.55, 0.82, 0.98), rough=0.06, metallic=0.12, emit=0.12)
    m_skylight = make_mat("MallSkylight", (0.86, 0.94, 1.0), rough=0.10, emit=2.6)
    m_steel = make_mat("MallSteel", (0.76, 0.78, 0.82), rough=0.22, metallic=0.85)
    m_table_top = make_mat("FoodCourtTop", (0.96, 0.95, 0.93), rough=0.28, use_ao=True)
    m_table_rim = make_mat("FoodCourtRim", (0.86, 0.14, 0.22), rough=0.32)
    m_chair_red = make_mat("FoodChairRed", (0.84, 0.12, 0.20), rough=0.35)
    m_chair_teal = make_mat("FoodChairTeal", (0.10, 0.62, 0.68), rough=0.35)
    m_planter = make_mat("MallPlanter", (0.88, 0.86, 0.82), rough=0.40)
    m_trunk = make_mat("PalmTrunk", (0.44, 0.28, 0.14), rough=0.70)
    m_leaf = make_mat("PalmLeaf", (0.14, 0.58, 0.20), rough=0.55)
    m_shop_blue = make_mat("ShopFrontBlue", (0.14, 0.36, 0.72), rough=0.35)
    m_shop_pink = make_mat("ShopFrontPink", (0.88, 0.22, 0.52), rough=0.35)
    m_shop_win = make_mat("ShopWindowGlow", (0.98, 0.95, 0.88), rough=0.12, emit=0.55)
    m_exterior_day = make_mat("MallOutsideDay", (0.68, 0.88, 1.0), rough=0.2, emit=1.2)

    # 1. Polished Marble Checkerboard Mall Floor (22m x 16m)
    add_box("MallFloor", (1.5, 0.5, -0.05), (24.0, 16.0, 0.10), m_floor)

    # 2. Enclosed 2-Story Mall Back Wall (y = 5.4), Left Wall (x = -6.5), Right Exit Wall (x = 9.2), & Skylight Atrium Ceiling (z = 6.2)
    add_box("MallBackWall", (1.5, 5.55, 3.10), (22.0, 0.28, 6.20), m_wall)
    add_box("MallLeftWall", (-6.65, 0.5, 3.10), (0.28, 16.0, 6.20), m_wall)
    add_box("MallRightWall", (9.35, 0.5, 3.10), (0.28, 16.0, 6.20), m_wall)
    add_box("MallCeiling", (1.5, 0.5, 6.25), (22.0, 16.0, 0.20), m_wall)
    # Glowing Atrium Skylight Bays along the high ceiling
    for sx in (-3.2, 1.2, 5.6):
        add_box(f"SkylightFrame_{sx}", (sx, 1.2, 6.12), (3.4, 3.6, 0.08), m_steel)
        add_box(f"SkylightPanel_{sx}", (sx, 1.2, 6.10), (3.1, 3.3, 0.04), m_skylight)

    # 3. 2nd-Floor Balcony Deck + Glass Railing + Gold Handrail across the back atrium (z = 3.10)!
    add_box("BalconySlab", (1.5, 4.45, 3.05), (16.5, 2.1, 0.26), m_balcony)
    add_box("BalconyGoldStrip", (1.5, 3.38, 3.05), (16.5, 0.08, 0.16), m_gold)
    add_box("BalconyGlass", (1.5, 3.45, 3.65), (16.2, 0.05, 0.95), m_glass)
    add_cyl("BalconyTopRail", (1.5, 3.45, 4.14), 0.04, 16.4, m_gold, rot=(0, math.pi / 2, 0))
    for px in (-4.8, -1.6, 1.6, 4.8, 8.0):
        add_cyl(f"AtriumPillar_{px}", (px, 3.55, 3.05), 0.24, 6.10, m_column)
        add_cyl(f"PillarBase_{px}", (px, 3.55, 0.12), 0.30, 0.24, m_gold)

    # 4. Ground-Floor Mall Storefronts & Bright Neon Shop Signs along the back wall!
    # Left shop: SWEET SHAKES
    add_box("ShopLeftWall", (-3.2, 5.25, 1.50), (3.1, 0.35, 3.00), m_shop_pink)
    add_box("ShopLeftWin", (-3.2, 5.05, 1.25), (2.4, 0.06, 1.80), m_shop_win)
    shake_png = render_sign_png("mall_sweet_shakes.png", [("SWEET SHAKES", 104)], bg=(235, 36, 122), border=(255, 232, 85), colors=[(255, 255, 255)])
    add_sign_panel("SweetShakesSign", (-3.2, 4.98, 2.52), 2.55, 0.68, shake_png, backing_mat=m_gold)

    # Center atrium banner: LUXE GRAND MALL
    mall_png = render_sign_png("mall_grand_banner.png", [("GRAND MALL", 122), ("FOOD COURT", 96)], bg=(22, 34, 68), border=(245, 195, 42), colors=[(255, 224, 92), (255, 255, 255)])
    add_sign_panel("GrandMallBanner", (0.0, 3.35, 4.85), 2.85, 1.15, mall_png, backing_mat=m_gold)

    # Center-Right shop: BURGER PLAZA
    add_box("ShopMidWall", (0.0, 5.25, 1.50), (3.0, 0.35, 3.00), m_shop_blue)
    add_box("ShopMidWin", (0.0, 5.05, 1.25), (2.3, 0.06, 1.80), m_shop_win)
    burger_png = render_sign_png("mall_burger_plaza.png", [("BURGER PLAZA", 102)], bg=(24, 68, 152), border=(255, 212, 48), colors=[(255, 240, 120)])
    add_sign_panel("BurgerPlazaSign", (0.0, 4.98, 2.52), 2.55, 0.68, burger_png, backing_mat=m_gold)

    # Right shop: TOY WORLD
    add_box("ShopRightWall", (3.2, 5.25, 1.50), (3.0, 0.35, 3.00), m_shop_pink)
    add_box("ShopRightWin", (3.2, 5.05, 1.25), (2.3, 0.06, 1.80), m_shop_win)
    toy_png = render_sign_png("mall_toy_world.png", [("TOY WORLD", 118)], bg=(245, 152, 22), border=(255, 255, 255), colors=[(255, 255, 255)])
    add_sign_panel("ToyWorldSign", (3.2, 4.98, 2.52), 2.45, 0.68, toy_png, backing_mat=m_gold)

    # 5. Potted Mall Palm Trees framing the food court!
    for pi, (px, py) in enumerate([(-2.85, 2.45), (3.05, 2.45)]):
        add_box(f"PalmPot_{pi}", (px, py, 0.35), (0.72, 0.72, 0.70), m_planter)
        add_cyl(f"PalmTrunk_{pi}", (px, py, 1.45), 0.09, 1.65, m_trunk)
        for li in range(5):
            ang = li * (2 * math.pi / 5)
            add_sphere(f"PalmFrond_{pi}_{li}", (px + math.cos(ang) * 0.38, py + math.sin(ang) * 0.38, 2.28), 0.34, m_leaf, scale=(1.35, 0.75, 0.45))

    # 6. Center Food Court Table (x = 0.0, y = 0.25, tabletop surface z = 0.88) — Brother jumps right onto this!
    def build_food_court_table(tname, tx, ty, chair_mat):
        troot = bpy.data.objects.new(tname, None)
        bpy.context.scene.collection.objects.link(troot)
        troot.location = (tx, ty, 0.0)
        add_cyl(f"{tname}_Base", (0, 0, 0.03), 0.38, 0.06, m_steel, parent=troot)
        add_cyl(f"{tname}_Post", (0, 0, 0.43), 0.075, 0.80, m_steel, parent=troot)
        add_cyl(f"{tname}_Top", (0, 0, 0.84), 0.68, 0.08, m_table_top, verts=32, parent=troot)
        add_cyl(f"{tname}_Rim", (0, 0, 0.84), 0.70, 0.05, m_table_rim, verts=32, parent=troot)
        # Two clean food-court chairs positioned clear of character walk paths
        for ci, (cx, cy, crot) in enumerate([(-0.98, 0.45, 0.55), (0.98, 0.45, -0.55)]):
            add_box(f"{tname}_ChSeat_{ci}", (cx, cy, 0.44), (0.44, 0.44, 0.06), chair_mat, rot=(0, 0, crot), parent=troot)
            add_cyl(f"{tname}_ChLeg_{ci}", (cx, cy, 0.22), 0.035, 0.44, m_steel, parent=troot)
        return troot

    center_table = build_food_court_table("CenterFoodTable", 0.0, 0.25, m_chair_red)
    build_food_court_table("SideFoodTableL", -3.45, -0.25, m_chair_teal)
    build_food_court_table("SideFoodTableR", 3.65, 1.35, m_chair_teal)

    # 7. Real Framed Mall Double Glass EXIT Doors on Right Wall (x = 9.15, y = -0.25) for S10!
    add_box("ExitFrameL", (9.15, -1.25, 1.45), (0.20, 0.16, 2.90), m_steel)
    add_box("ExitFrameR", (9.15, 0.75, 1.45), (0.20, 0.16, 2.90), m_steel)
    add_box("ExitHeader", (9.15, -0.25, 2.90), (0.20, 2.18, 0.18), m_steel)
    add_box("ExitOutsideGlow", (9.24, -0.25, 1.42), (0.04, 1.86, 2.78), m_exterior_day)
    # Open glass exit door panels swung cleanly open 90 degrees outward!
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

    exit_png = render_sign_png("mall_exit_sign.png", [("EXIT", 195)], bg=(16, 138, 46), border=(245, 250, 245), colors=[(255, 255, 255)], size=(512, 256))
    add_sign_panel("MallExitSign", (9.02, -0.25, 3.22), 0.96, 0.44, exit_png, rot=(0, 0, -math.pi / 2), backing_mat=m_steel)

    # 8. Mall Crowd Shoppers (S08: laughing & recording on phones in the mall food court!)
    crowd = [
        build_mall_shopper("Shopper1", (2.65, -0.35, 0.0), -0.35, (0.18, 0.56, 0.92), (0.14, 0.18, 0.28), (0.16, 0.10, 0.06)),
        build_mall_shopper("Shopper2", (3.65, -0.15, 0.0), -0.12, (0.94, 0.28, 0.48), (0.20, 0.24, 0.34), (0.92, 0.76, 0.28)),
        build_mall_shopper("Shopper3", (4.55, -0.38, 0.0),  0.22, (0.16, 0.72, 0.42), (0.16, 0.16, 0.20), (0.06, 0.06, 0.08)),
    ]

    return {"center_table": center_table, "door_l": door_l, "door_r": door_r, "crowd": crowd}


def build_props_and_fx(hero, brother, gf):
    m_mega_red = make_mat("MegaRed", (0.90, 0.08, 0.14), rough=0.25)
    m_mega_white = make_mat("MegaWhite", (0.97, 0.97, 0.98), rough=0.28)
    m_mega_dark = make_mat("MegaHandle", (0.12, 0.13, 0.16), rough=0.35)
    m_ring_gold = make_mat("SoundRingGold", (1.0, 0.80, 0.12), rough=0.15, emit=2.6)
    m_ring_red = make_mat("SoundRingRed", (1.0, 0.16, 0.24), rough=0.15, emit=2.6)
    m_diaper_white = make_mat("DiaperWhite", (0.98, 0.98, 1.0), rough=0.55)
    m_diaper_band = make_mat("DiaperBlueBand", (0.24, 0.68, 1.0), rough=0.45)
    m_pin_gold = make_mat("SafetyPinGold", (0.98, 0.80, 0.14), rough=0.16, metallic=0.90)
    m_paci_pink = make_mat("PacifierPink", (1.0, 0.24, 0.64), rough=0.22, emit=0.35)
    m_paci_spark = make_mat("PacifierSparkle", (1.0, 0.92, 0.32), rough=0.10, emit=3.2)
    m_paci_nip = make_mat("PacifierNipple", (0.98, 0.78, 0.34), rough=0.30)
    m_shake_pink = make_mat("MilkshakePink", (1.0, 0.48, 0.68), rough=0.22)
    m_shake_whip = make_mat("MilkshakeWhip", (0.99, 0.98, 0.96), rough=0.45)
    m_straw_red = make_mat("StrawRed", (0.92, 0.10, 0.16), rough=0.25)
    m_sweat = make_mat("SweatDropBlue", (0.16, 0.72, 1.0), rough=0.08, emit=0.60)

    # 1. GIANT MEGAPHONE — ONE instance only! Parented to Brother's RIGHT hand socket (Rule 6 & 7)
    megaphone = bpy.data.objects.new("GiantMegaphoneRoot", None)
    bpy.context.scene.collection.objects.link(megaphone)
    megaphone.parent = brother.hand_sockets["r_arm"]
    megaphone.location = (0.0, -0.06, 0.04)
    megaphone.rotation_euler = (0.0, 0.0, 0.0)
    # Handle gripped inside hand, red/white horn pointing forward along -Y!
    add_box("MegaGrip", (0, 0, -0.02), (0.06, 0.07, 0.18), m_mega_dark, parent=megaphone)
    add_cyl("MegaBack", (0, 0.05, 0.10), 0.09, 0.18, m_mega_red, rot=(math.pi / 2, 0, 0), parent=megaphone)
    add_cone("MegaHorn", (0, -0.18, 0.10), 0.22, 0.09, 0.38, m_mega_white, rot=(-math.pi / 2, 0, 0), parent=megaphone)
    add_torus("MegaRim", (0, -0.37, 0.10), 0.22, 0.024, m_mega_red, rot=(math.pi / 2, 0, 0), parent=megaphone)

    # 2. MAX 3 SOUND RINGS centered directly on the Megaphone horn tip (Rule 9: fade within 8 frames!)
    sound_rings = []
    for ri in range(3):
        rmat = m_ring_gold if (ri % 2 == 0) else m_ring_red
        sr = add_torus(f"MegaSoundRing_{ri}", (0, -0.45, 0.10), 0.22, 0.028, rmat, rot=(math.pi / 2, 0, 0), parent=megaphone)
        sound_rings.append(sr)

    # 3. GIANT WHITE BABY DIAPER — ONE instance only! Parented to Brother's LEFT hand socket (Rule 6)
    diaper = bpy.data.objects.new("GiantDiaperRoot", None)
    bpy.context.scene.collection.objects.link(diaper)
    diaper.parent = brother.hand_sockets["l_arm"]
    diaper.location = (-0.02, -0.06, 0.04)
    add_box("DiaperWaist", (0, 0, 0.12), (0.46, 0.16, 0.12), m_diaper_band, parent=diaper)
    add_box("DiaperMain", (0, 0, -0.02), (0.42, 0.15, 0.20), m_diaper_white, parent=diaper)
    add_box("DiaperCrotch", (0, 0, -0.15), (0.20, 0.14, 0.12), m_diaper_white, parent=diaper)
    add_cyl("DiaperPinL", (-0.15, -0.085, 0.08), 0.018, 0.12, m_pin_gold, rot=(0, math.pi / 2, 0.15), parent=diaper)
    add_cyl("DiaperPinR", (0.15, -0.085, 0.08), 0.018, 0.12, m_pin_gold, rot=(0, math.pi / 2, -0.15), parent=diaper)

    # 4. SPARKLY PINK PACIFIER — ONE instance only! Parented to Brother's RIGHT hand socket (appears in S06 after megaphone!)
    pacifier = bpy.data.objects.new("SparklyPacifierRoot", None)
    bpy.context.scene.collection.objects.link(pacifier)
    pacifier.parent = brother.hand_sockets["r_arm"]
    pacifier.location = (0.02, -0.08, 0.06)
    add_cyl("PaciShield", (0, 0, 0), 0.16, 0.04, m_paci_pink, rot=(math.pi / 2, 0, 0), parent=pacifier)
    add_sphere("PaciButton", (0, -0.03, 0), 0.065, m_paci_pink, parent=pacifier)
    add_torus("PaciRing", (0, -0.07, -0.06), 0.095, 0.022, m_paci_pink, rot=(0.4, 0, 0), parent=pacifier)
    add_sphere("PaciNipple", (0, 0.08, 0), 0.055, m_paci_nip, scale=(0.9, 1.5, 0.9), parent=pacifier)
    # Tiny sparkle gems mounted directly on the pink pacifier shield (zero floating in sky!)
    for si, (sx, sz) in enumerate([(-0.10, 0.08), (0.10, 0.08), (0.0, 0.12), (-0.09, -0.07), (0.09, -0.07)]):
        add_sphere(f"PaciGem_{si}", (sx, -0.035, sz), 0.022, m_paci_spark, parent=pacifier)

    # 5. GF's PINK STRAWBERRY MILKSHAKE — ONE instance in GF's right hand (S01-S08), drops in S09 with 8-frame splash!
    milkshake_hand = bpy.data.objects.new("MilkshakeHandRoot", None)
    bpy.context.scene.collection.objects.link(milkshake_hand)
    milkshake_hand.parent = gf.hand_sockets["r_arm"]
    milkshake_hand.location = (0.0, -0.04, 0.04)

    def build_milkshake_meshes(prefix, parent):
        add_cone(f"{prefix}_Cup", (0, 0, 0.06), 0.055, 0.085, 0.26, m_shake_pink, parent=parent)
        add_sphere(f"{prefix}_Whip", (0, 0, 0.21), 0.082, m_shake_whip, scale=(1.0, 1.0, 0.72), parent=parent)
        add_cyl(f"{prefix}_Straw", (0.02, 0, 0.29), 0.012, 0.18, m_straw_red, rot=(0.15, 0.18, 0), parent=parent)

    build_milkshake_meshes("ShakeHand", milkshake_hand)

    # Dropped milkshake on floor + pink puddle + 8-frame splash droplets (Rule 9: r = 0.08-0.14, fade in 8 frames!)
    milkshake_drop = bpy.data.objects.new("MilkshakeDropRoot", None)
    bpy.context.scene.collection.objects.link(milkshake_drop)
    build_milkshake_meshes("ShakeDrop", milkshake_drop)
    puddle = add_cyl("MilkshakePuddle", (-1.15, -0.25, 0.012), 0.42, 0.02, m_shake_pink, verts=32)
    splash_drops = [add_sphere(f"ShakeSplash_{i}", (-1.15, -0.25, 0.12), 0.085 + (i % 2) * 0.025, m_shake_pink) for i in range(6)]

    # 6. Rule 8: Blue Sweat Drop parented directly to HERO's HEAD PIVOT at temple level (+0.02 forward of skin!)
    #    Visually verified Hero head bounds: chin=1.12, eyes=1.34, temple=1.39, front=-0.17, right side=+0.17
    bpy.context.view_layer.update()
    hp = hero.pivots.get("head") or hero.root
    target_temple_world = Vector((0.185, -0.19, 1.39))
    sweat_drop = bpy.data.objects.new("HeroSweatDrop", None)
    bpy.context.scene.collection.objects.link(sweat_drop)
    sweat_drop.parent = hp
    sweat_drop.location = hp.matrix_world.inverted() @ target_temple_world
    add_sphere("SweatDropMesh", (0, 0, 0), 0.040, m_sweat, scale=(0.75, 0.75, 1.45), parent=sweat_drop)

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
    sc.view_settings.exposure = 0.02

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

    # Clean neutral daylight mall ambient (zero blue tint, zero washed-out blobs!)
    world = bpy.data.worlds.new("BrightMallWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (1.0, 0.99, 0.97, 1.0)
        bg.inputs[1].default_value = 0.42

    # Crisp overhead mall skylight Area Lights (grounded soft shadows across food court + crowd + exit!)
    for li, lx in enumerate((-0.8, 3.6, 8.2)):
        ldata = bpy.data.lights.new(f"MallSkylightArea_{li}", type="AREA")
        ldata.energy = 240
        ldata.size = 3.4
        ldata.color = (1.0, 0.98, 0.95)
        lobj = bpy.data.objects.new(f"MallSkylightArea_{li}", ldata)
        sc.collection.objects.link(lobj)
        lobj.location = (lx, 0.2, 5.85)

    # Gentle neutral front fill so faces and colors pop cleanly in every shot (no harsh glow spots!)
    fill_data = bpy.data.lights.new("MallFrontFill", type="AREA")
    fill_data.energy = 62
    fill_data.size = 5.0
    fill_data.color = (1.0, 0.99, 0.98)
    fill_obj = bpy.data.objects.new("MallFrontFill", fill_data)
    sc.collection.objects.link(fill_obj)
    fill_obj.location = (1.5, -4.5, 2.5)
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
    # Hide all transient props at frame 1
    for obj in [props["megaphone"], props["diaper"], props["pacifier"], props["milkshake_drop"], props["puddle"], props["sweat_drop"]] + props["sound_rings"] + props["splash_drops"]:
        set_hierarchy_hidden(obj, 1, True)
        key_pose_loc_rot(obj, 1, scale=(0.001, 0.001, 0.001), interp="CONSTANT")

    # Milkshake starts visibly in GF's right hand (S01-S08)
    set_hierarchy_hidden(props["milkshake_hand"], 1, False)
    key_pose_loc_rot(props["milkshake_hand"], 1, scale=(1, 1, 1), interp="CONSTANT")

    # Exit doors swing cleanly open 90 degrees for GF's sprint in S10
    key_pose_loc_rot(world_objs["door_l"], 1, rot=(0, 0, -1.35), interp="CONSTANT")
    key_pose_loc_rot(world_objs["door_r"], 1, rot=(0, 0,  1.35), interp="CONSTANT")

    # =========================================================================
    # 11 MASTER-RULES SHOTS (ONE LOCKED POSE PER BEAT, ZERO IDLE ARM PUMPING!)
    # =========================================================================

    # S01 (0.00 - 3.05s): "I took my girlfriend to the fancy shopping mall for our anniversary,"
    # Hero & GF happily standing by food court table; Hero arms straight down (idle 0 deg), GF holds milkshake steadily
    hero.place(sec(0.0), (-0.85, -0.35, 0.0), rot_z=0.22)
    hero.pose(sec(0.0), "idle", head_yaw=0.0, snap=False)
    gf.place(sec(0.0), (-1.68, -0.30, 0.0), rot_z=0.38)
    gf.pose(sec(0.0), "hold_shake", head_yaw=0.0, snap=False)
    brother.place(sec(0.0), (1.10, -0.20, 0.0), rot_z=-0.45)
    brother.pose(sec(0.0), "idle", head_yaw=0.0, snap=False)

    # S02 (3.05 - 6.03s): "and my brother begged to plan a romantic surprise."
    # Brother begs with clasped hands (ONE pose, zero wobble!), Hero watches with arms straight down
    brother.place(sec(3.05), (0.85, -0.30, 0.0), rot_z=-0.45)
    brother.pose(sec(3.05), "beg", head_yaw=0.0)
    hero.place(sec(3.05), (-0.45, -0.35, 0.0), rot_z=0.35)
    hero.pose(sec(3.05), "idle", head_yaw=0.0)

    # S03 (6.03 - 8.20s): "Suddenly, he jumped on the food court table with a giant megaphone..."
    # Rule 7: Giant megaphone ALREADY visible in Brother's right hand BEFORE the sound beat!
    pop_visible(props["megaphone"], sec(6.03), frame_off=sec(13.30), target_scale=(1, 1, 1))
    # Clean jump arc onto center food court table (x=0.0, y=0.25, tabletop z=0.88) over 10 frames!
    brother.place(sec(6.03), (0.85, -0.30, 0.0), rot_z=-0.25, interp="BEZIER")
    brother.place(sec(6.22), (0.42, 0.02, 1.38), rot_z=-0.12, interp="BEZIER")
    brother.place(sec(6.42), (0.0, 0.25, 0.88), rot_z=0.0, interp="CONSTANT")
    brother.pose(sec(6.03), "hold_mega", head_yaw=0.0)
    # Hero standing right beside table watching in disbelief
    hero.place(sec(6.03), (-1.10, -0.35, 0.0), rot_z=0.35)
    hero.pose(sec(6.03), "idle", head_yaw=0.0)

    # S04 (8.20 - 10.23s): "...and screamed,"
    # Brother raises megaphone to his mouth (ONE crisp pose transition!)
    brother.place(sec(8.20), (0.0, 0.25, 0.88), rot_z=0.0)
    brother.pose(sec(8.20), "yell_mega", head_yaw=0.0)

    # S05 (10.23 - 13.31s): "Everyone, my bro still needs a nightlight!"
    # Rule 9: Max 3 sound rings centered on megaphone horn tip, expanding & fading out completely within 8 frames!
    hero.place(sec(10.23), (-1.08, -0.30, 0.0), rot_z=0.18)
    hero.pose(sec(10.23), "shock", head_yaw=0.0)
    for ri, sr in enumerate(props["sound_rings"]):
        f_on = sec(10.23) + ri * 2
        f_mid = f_on + 4
        f_off = f_on + 8
        set_hierarchy_hidden(sr, 1, True)
        set_hierarchy_hidden(sr, f_on - 1, True)
        set_hierarchy_hidden(sr, f_on, False)
        set_hierarchy_hidden(sr, f_off, True)
        key_pose_loc_rot(sr, max(1, f_on - 1), loc=(0, -0.40, 0.10), scale=(0.001, 0.001, 0.001), interp="CONSTANT")
        key_pose_loc_rot(sr, f_on, loc=(0, -0.44, 0.10), scale=(0.85, 0.85, 0.85), interp="BEZIER")
        key_pose_loc_rot(sr, f_mid, loc=(0, -0.82, 0.10), scale=(2.10, 2.10, 2.10), interp="BEZIER")
        key_pose_loc_rot(sr, f_off - 1, loc=(0, -1.18, 0.10), scale=(0.15, 0.15, 0.15), interp="BEZIER")
        key_pose_loc_rot(sr, f_off, loc=(0, -1.20, 0.10), scale=(0.001, 0.001, 0.001), interp="CONSTANT")

    # S06 (13.31 - 16.81s): "Then he pulled out a giant diaper and a sparkly pink pacifier,"
    # Brother holds up ONE giant diaper (left hand) & ONE sparkly pink pacifier (right hand) locked cleanly!
    brother.place(sec(13.31), (0.0, 0.25, 0.88), rot_z=0.0)
    brother.pose(sec(13.31), "show_baby", head_yaw=0.0)
    pop_visible(props["diaper"], sec(13.31), target_scale=(1, 1, 1))
    pop_visible(props["pacifier"], sec(13.31), target_scale=(1, 1, 1))

    # S07 (16.81 - 18.86s): "yelling, 'Who's a big baby?!'"
    # Tight horror/panic reaction on Hero with temple sweat drop (Rule 8)!
    hero.place(sec(16.81), (-1.08, -0.30, 0.0), rot_z=0.0)
    hero.pose(sec(16.81), "shock", head_yaw=0.0)
    pop_visible(props["sweat_drop"], sec(16.81), target_scale=(1, 1, 1))

    # S08 (18.86 - 21.11s): "The whole mall started laughing and recording!"
    # Cut to the 3 mall shoppers laughing & recording on glowing smartphones in the mall food court (Rule 15!)

    # S09 (21.11 - 22.35s): "My girlfriend dropped her milkshake..."
    # GF opens hand in pure disgust -> milkshake drops to mall floor + pink puddle + 8-frame splash drops!
    gf.place(sec(21.11), (-1.55, -0.25, 0.0), rot_z=0.20)
    gf.pose(sec(21.11), "drop_shake", head_yaw=0.0)
    # Hide hand milkshake right as it drops at 21.15s and animate falling cup -> floor impact at 21.45s!
    set_hierarchy_hidden(props["milkshake_hand"], sec(21.15) - 1, False)
    set_hierarchy_hidden(props["milkshake_hand"], sec(21.15), True)
    pop_visible(props["milkshake_drop"], sec(21.15), target_scale=(1, 1, 1))
    key_pose_loc_rot(props["milkshake_drop"], sec(21.15), loc=(-1.22, -0.45, 0.92), rot=(0.2, 0.1, 0), interp="BEZIER")
    key_pose_loc_rot(props["milkshake_drop"], sec(21.45), loc=(-1.15, -0.35, 0.08), rot=(1.55, 0.35, 0.4), interp="CONSTANT")
    pop_visible(props["puddle"], sec(21.45), target_scale=(1, 1, 1))

    # Rule 9: Milkshake splash droplets (radius 0.08-0.11, fade completely within 8 frames!)
    for i, sd in enumerate(props["splash_drops"]):
        f_on = sec(21.45)
        f_mid = f_on + 4
        f_off = f_on + 8
        set_hierarchy_hidden(sd, 1, True)
        set_hierarchy_hidden(sd, f_on - 1, True)
        set_hierarchy_hidden(sd, f_on, False)
        set_hierarchy_hidden(sd, f_off, True)
        ang = i * (2 * math.pi / len(props["splash_drops"]))
        x0, y0, z0 = -1.15, -0.35, 0.08
        x1, y1, z1 = -1.15 + math.cos(ang) * 0.42, -0.35 + math.sin(ang) * 0.42, 0.34
        key_pose_loc_rot(sd, max(1, f_on - 1), loc=(x0, y0, z0), scale=(0.001, 0.001, 0.001), interp="CONSTANT")
        key_pose_loc_rot(sd, f_on, loc=(x0, y0, z0), scale=(1.0, 1.0, 1.0), interp="BEZIER")
        key_pose_loc_rot(sd, f_mid, loc=((x0 + x1) * 0.5, (y0 + y1) * 0.5, z1), scale=(1.0, 1.0, 1.0), interp="BEZIER")
        key_pose_loc_rot(sd, f_off - 1, loc=(x1, y1, 0.10), scale=(0.1, 0.1, 0.1), interp="BEZIER")
        key_pose_loc_rot(sd, f_off, loc=(x1, y1, 0.08), scale=(0.001, 0.001, 0.001), interp="CONSTANT")

    # S10 (22.35 - 24.10s): "...and sprinted out the exit."
    # GF sprints cleanly out through the framed glass Mall EXIT doors (back to camera!)
    gf.sprint(sec(22.35), sec(24.05), (6.45, -0.25, 0.0), (9.35, -0.25, 0.0), rot_z=1.57)

    # S11 (24.10 - 25.31s): "Comment what you'd do!"
    # Mortified Hero facing camera in the mall food court shrugging (ONE clean 25-deg wide shrug pose, temple sweat drop!)
    hero.place(sec(24.10), (-1.08, -0.30, 0.0), rot_z=0.0)
    hero.pose(sec(24.10), "shrug", head_yaw=0.0)

    # =========================================================================
    # RULE 16: FACE CHANGES STRICTLY ON AUDIO BEATS (KEEP SAME FACE BETWEEN!)
    # =========================================================================
    hero.set_faces([
        (sec(0.0),   "smile"),
        (sec(3.05),  "smug"),
        (sec(6.03),  "shocked"),
        (sec(10.23), "shocked"),
        (sec(16.81), "horror"),
        (sec(24.10), "sad"),
    ])
    brother.set_faces([
        (sec(0.0),   "smirk"),
        (sec(3.05),  "smile"),
        (sec(6.03),  "evil"),
        (sec(8.20),  "roar"),
        (sec(13.31), "laugh"),
    ])
    gf.set_faces([
        (sec(0.0),   "smile"),
        (sec(10.23), "shocked"),
        (sec(21.11), "disgust"),
    ])

    # =========================================================================
    # 11 MASTER-RULES CAMERA SHOTS (65-75% HEIGHT, CHEST TARGET, 5-8% PUSH-IN)
    # (s0, s1, cam0, cam1, tgt0, tgt1, lens0, lens1, roll_deg, shake_start_s, shake_amp)
    # =========================================================================
    shots = [
        # S01: Fancy Shopping Mall Atrium & Food Court — Hero & GF with pink milkshake (level 0 deg)
        (0.00,  3.05,  (-1.25, -4.45, 1.32), (-1.25, -4.15, 1.32), (-1.25, -0.30, 1.08), (-1.25, -0.30, 1.08), 32, 34,  0.0, None, 0.0),
        # S02: Brother begging to plan romantic surprise beside Hero (+6 deg Dutch tilt on dialogue!)
        (3.05,  6.03,  (0.20, -3.95, 1.28),  (0.20, -3.68, 1.28),  (0.20, -0.32, 1.06),  (0.20, -0.32, 1.06),  34, 36,  6.0, None, 0.0),
        # S03: Brother jumps onto center food court table holding giant megaphone (level 0 deg, shows mall + table!)
        (6.03,  8.20,  (-0.35, -4.85, 1.65), (-0.35, -4.55, 1.65), (-0.35, 0.10, 1.48),  (-0.35, 0.10, 1.48),  29, 31,  0.0, None, 0.0),
        # S04: Tight reaction shot of Brother on table raising giant megaphone to mouth (-7 deg Dutch tilt!)
        (8.20,  10.23, (0.0, -3.15, 2.02),   (0.0, -2.90, 2.02),   (0.0, 0.25, 1.96),    (0.0, 0.25, 1.98),    36, 39, -7.0, None, 0.0),
        # S05: Megaphone blast + 3 expanding sound rings + shocked Hero right beside table (+6.5 deg Dutch tilt + 4-frame shake!)
        (10.23, 13.31, (-0.48, -4.85, 1.62), (-0.48, -4.52, 1.62), (-0.48, 0.05, 1.44),  (-0.48, 0.05, 1.44),  28, 30,  6.5, 10.25, 0.12),
        # S06: Brother on table holding giant white diaper & sparkly pink pacifier (fills 70% frame height, -6 deg tilt!)
        (13.31, 16.81, (0.0, -3.45, 2.02),   (0.0, -3.18, 2.02),   (0.0, 0.25, 1.94),    (0.0, 0.25, 1.96),    34, 37, -6.0, None, 0.0),
        # S07: Tight horror reaction on Hero with temple sweat drop (+8 deg Dutch tilt, 7% push-in!)
        (16.81, 18.86, (-1.08, -2.45, 1.24), (-1.08, -2.22, 1.24), (-1.08, -0.30, 1.16), (-1.08, -0.30, 1.18), 40, 43,  8.0, None, 0.0),
        # S08: Cut to the whole mall crowd laughing & recording on glowing phones (-5.5 deg tilt, full mall atrium!)
        (18.86, 21.11, (3.60, -4.35, 1.34),  (3.60, -4.05, 1.34),  (3.60, -0.25, 1.08),  (3.60, -0.25, 1.08),  31, 33, -5.5, None, 0.0),
        # S09: GF drops her pink milkshake onto polished mall floor + 8-frame splash (+7 deg tilt!)
        (21.11, 22.35, (-1.38, -3.75, 1.18), (-1.38, -3.48, 1.18), (-1.38, -0.28, 0.88), (-1.38, -0.28, 0.88), 34, 37,  7.0, None, 0.0),
        # S10: GF sprinting out the framed glass Mall EXIT doors (back to camera, glowing green EXIT sign overhead!)
        (22.35, 24.10, (6.35, -3.75, 1.44),  (6.65, -3.45, 1.44),  (8.15, -0.25, 1.28),  (8.45, -0.25, 1.28),  32, 34,  0.0, None, 0.0),
        # S11: Chest-up CTA close-up of Hero shrugging in mall food court with temple sweat drop (level 0 deg, 6% push-in!)
        (24.10, 25.31, (-1.08, -2.65, 1.22), (-1.08, -2.45, 1.22), (-1.08, -0.30, 1.12), (-1.08, -0.30, 1.14), 38, 41,  0.0, None, 0.0),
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

    hero = ActorRig("Hero", build_hero_red(), target_height=1.85)
    brother = ActorRig("Brother", build_hero_brother(location=(0, 0, 0), rot_z=0.0, default_face="smirk", name="HeroBrother"), target_height=1.90)
    gf = ActorRig("GF", build_hero_gf(location=(0, 0, 0), rot_z=0.0, default_face="smile", name="HeroGF"), target_height=1.78)

    props = build_props_and_fx(hero, brother, gf)
    cam_rig, cam, cdata, tgt = build_camera()
    animate_episode(hero, brother, gf, world_objs, props, cam_rig, cam, cdata, tgt)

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
