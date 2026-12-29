"""Build 3 distinct, high-craft AI agent workstations matching docs/art_bible.md
and assets/concepts/*_station.png, save blender/blend/workstations.blend, and
export modular glTF/GLB files (+Y Up) into assets/models/:

  - workstation_antigravity.glb  (Screen_Antigravity_Main, Screen_Antigravity_Side)
  - workstation_codex.glb        (Screen_Codex_Main, Screen_Codex_Side [portrait 9:16])
  - workstation_claude.glb       (Screen_Claude_Main, Screen_Claude_Side)

Authoring coordinates (Blender +Z Up, +X Right, +Y Into Scene, -Y Front/Viewer):
  - Floor top at Z = 0.0
  - Desk center at (0, 0), tabletop top at Z = 0.74
  - Monitors sit near Y = +0.21 with active display planes facing -Y (exports to +Z)
  - Ergonomic chair sits near Y = -0.66 facing +Y (exports to -Z)

Run headless:
  blender --background --factory-startup --python blender/scripts/build_workstations.py
"""

import math
import os
import random
import bpy
import bmesh
from mathutils import Matrix, Vector, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
BLEND_OUT = os.path.join(REPO_ROOT, "blender", "blend", "workstations.blend")
MODELS_OUT = os.path.join(REPO_ROOT, "assets", "models")


# ---------------------------------------------------------------------------
# Color & Material Helpers (Blender 4.0 Principled BSDF safe)
# ---------------------------------------------------------------------------

def srgb_to_linear(c):
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_rgba(h, alpha=1.0):
    h = h.lstrip("#")
    r = srgb_to_linear(int(h[0:2], 16) / 255.0)
    g = srgb_to_linear(int(h[2:4], 16) / 255.0)
    b = srgb_to_linear(int(h[4:6], 16) / 255.0)
    return (r, g, b, alpha)


def make_mat(name, base_hex="#FFFFFF", metallic=0.0, roughness=0.5,
             emission_hex=None, emission_strength=0.0, alpha=1.0,
             coat=0.0, coat_roughness=0.15, ior=1.45, transmission=0.0,
             image=None, emit_image=None):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")

    bsdf.inputs["Base Color"].default_value = hex_rgba(base_hex, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = ior
    if "Coat Weight" in bsdf.inputs and coat > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if "Transmission Weight" in bsdf.inputs and transmission > 0.0:
        bsdf.inputs["Transmission Weight"].default_value = transmission

    if image is not None:
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.location = (-360, 260)
        links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if emit_image is not None:
        etex = nodes.new("ShaderNodeTexImage")
        etex.image = emit_image
        etex.location = (-360, -40)
        links.new(etex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    elif emission_hex is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = hex_rgba(emission_hex, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.blend_method = "BLEND"
        if hasattr(mat, "shadow_method"):
            mat.shadow_method = "HASHED"

    return mat


def _pack_image(name, w, h, pixels_rgba):
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True)
    img.colorspace_settings.name = "sRGB"
    img.pixels.foreach_set(pixels_rgba)
    img.pack()
    return img


def make_gradient_image(name, stops, w=128, h=4):
    """Create horizontal linear sRGB gradient image from [(t, '#RRGGBB'), ...]."""
    def parse_rgb(hx):
        hx = hx.lstrip("#")
        return (int(hx[0:2], 16) / 255.0, int(hx[2:4], 16) / 255.0, int(hx[4:6], 16) / 255.0)

    parsed = [(t, parse_rgb(hx)) for t, hx in stops]
    row = []
    for x in range(w):
        t = x / max(1, w - 1)
        c = parsed[-1][1]
        for i in range(len(parsed) - 1):
            t0, c0 = parsed[i]
            t1, c1 = parsed[i + 1]
            if t0 <= t <= t1:
                u = (t - t0) / max(1e-6, t1 - t0)
                c = tuple(c0[k] * (1.0 - u) + c1[k] * u for k in range(3))
                break
        row.extend([c[0], c[1], c[2], 1.0])
    return _pack_image(name, w, h, row * h)


def make_walnut_image(name="Tex_Walnut", w=256, h=256):
    """Procedural warm oiled walnut wood grain texture (pure Python)."""
    pixels = [0.0] * (w * h * 4)
    rng = random.Random(42)
    phase = [rng.uniform(0, 6.283) for _ in range(8)]
    base = (0.435, 0.294, 0.196)
    dark = (0.290, 0.184, 0.114)
    light = (0.525, 0.365, 0.245)
    for y in range(h):
        ny = y / h
        for x in range(w):
            nx = x / w
            warp = (
                0.045 * math.sin(nx * 2 * math.pi * 2 + phase[0])
                + 0.022 * math.sin(nx * 2 * math.pi * 5 + ny * 2 * math.pi + phase[1])
                + 0.012 * math.cos(nx * 2 * math.pi * 9 - ny * 2 * math.pi * 2 + phase[2])
            )
            ring = math.sin((ny * 14.0 + warp * 18.0) * math.pi) * 0.5 + 0.5
            fine = math.sin((ny * 64.0 + warp * 40.0) * math.pi) * 0.5 + 0.5
            tone = 0.72 * ring + 0.28 * fine
            if tone < 0.5:
                u = tone * 2.0
                r = dark[0] * (1 - u) + base[0] * u
                g = dark[1] * (1 - u) + base[1] * u
                b = dark[2] * (1 - u) + base[2] * u
            else:
                u = (tone - 0.5) * 2.0
                r = base[0] * (1 - u) + light[0] * u
                g = base[1] * (1 - u) + light[1] * u
                b = base[2] * (1 - u) + light[2] * u
            idx = (y * w + x) * 4
            pixels[idx] = r
            pixels[idx + 1] = g
            pixels[idx + 2] = b
            pixels[idx + 3] = 1.0
    return _pack_image(name, w, h, pixels)


def make_woven_rug_image(name="Tex_Terracotta_Rug", w=128, h=128):
    """Flat-woven terracotta textile texture."""
    pixels = [0.0] * (w * h * 4)
    rng = random.Random(101)
    for y in range(h):
        for x in range(w):
            warp = math.sin(x * 1.57) * 0.035
            weft = math.sin(y * 1.57 + (x % 2) * 3.14) * 0.035
            n = rng.uniform(-0.02, 0.02)
            v = warp + weft + n
            idx = (y * w + x) * 4
            pixels[idx] = max(0.0, min(1.0, 0.788 + v))
            pixels[idx + 1] = max(0.0, min(1.0, 0.478 + v * 0.85))
            pixels[idx + 2] = max(0.0, min(1.0, 0.341 + v * 0.75))
            pixels[idx + 3] = 1.0
    return _pack_image(name, w, h, pixels)


def make_speckle_ceramic_image(name="Tex_Cream_Speckle", w=128, h=128):
    """Warm cream ceramic with subtle dark mineral speckles."""
    pixels = [0.0] * (w * h * 4)
    rng = random.Random(77)
    for y in range(h):
        for x in range(w):
            if rng.random() < 0.018:
                c = (0.48, 0.40, 0.33)
            else:
                j = rng.uniform(-0.012, 0.012)
                c = (0.937 + j, 0.906 + j, 0.855 + j)
            idx = (y * w + x) * 4
            pixels[idx] = max(0.0, min(1.0, c[0]))
            pixels[idx + 1] = max(0.0, min(1.0, c[1]))
            pixels[idx + 2] = max(0.0, min(1.0, c[2]))
            pixels[idx + 3] = 1.0
    return _pack_image(name, w, h, pixels)


def make_screen_fallback_image(name, bg_hex, accent_hex, w=256, h=144):
    """Subtle clean placeholder gradient UI pattern when rendered without external PNG."""
    def rgb(hx):
        hx = hx.lstrip("#")
        return (int(hx[0:2], 16) / 255.0, int(hx[2:4], 16) / 255.0, int(hx[4:6], 16) / 255.0)
    bg = rgb(bg_hex)
    ac = rgb(accent_hex)
    pixels = [0.0] * (w * h * 4)
    for y in range(h):
        ny = y / h
        for x in range(w):
            nx = x / w
            # Top title bar strip
            t = 0.0
            if ny > 0.91:
                t = 0.22
            elif (x % 32 == 0 or y % 24 == 0):
                t = 0.03
            # Fake card rectangles
            if 0.06 < nx < 0.46 and 0.14 < ny < 0.84:
                t = 0.09
                if 0.72 < ny < 0.75 and 0.10 < nx < 0.36:
                    t = 0.55
            elif 0.50 < nx < 0.94 and 0.14 < ny < 0.84:
                t = 0.09
                if 0.58 < ny < 0.61 and 0.54 < nx < 0.86:
                    t = 0.45
                elif 0.46 < ny < 0.49 and 0.54 < nx < 0.78:
                    t = 0.30
                elif 0.34 < ny < 0.37 and 0.54 < nx < 0.82:
                    t = 0.24
            idx = (y * w + x) * 4
            pixels[idx] = bg[0] * (1 - t) + ac[0] * t
            pixels[idx + 1] = bg[1] * (1 - t) + ac[1] * t
            pixels[idx + 2] = bg[2] * (1 - t) + ac[2] * t
            pixels[idx + 3] = 1.0
    return _pack_image(name, w, h, pixels)


# ---------------------------------------------------------------------------
# Geometry / BMesh Primitives
# ---------------------------------------------------------------------------

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_collection(name, parent=None):
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def finish_mesh(name, bm, mat, col, smooth=True, parent=None, location=(0, 0, 0),
                rotation=(0, 0, 0), auto_box_uv=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True

    if auto_box_uv and len(mesh.uv_layers) == 0:
        uv_layer = mesh.uv_layers.new(name="UVMap")
        for poly in mesh.polygons:
            n = poly.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for li in poly.loop_indices:
                v = mesh.vertices[mesh.loops[li].vertex_index].co
                if az >= ax and az >= ay:
                    uv_layer.data[li].uv = (v.x + 0.5, v.y + 0.5)
                elif ax >= ay:
                    uv_layer.data[li].uv = (v.y + 0.5, v.z)
                else:
                    uv_layer.data[li].uv = (v.x + 0.5, v.z)

    if mat is not None:
        mesh.materials.append(mat)

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    col.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def make_empty(name, col, parent=None, location=(0, 0, 0), rotation=(0, 0, 0)):
    emp = bpy.data.objects.new(name, None)
    emp.location = location
    emp.rotation_euler = rotation
    col.objects.link(emp)
    if parent is not None:
        emp.parent = parent
    return emp


def rounded_rect_points(w, d, r, segs=8):
    """2D counter-clockwise rounded rectangle perimeter points in XY."""
    hw, hd = w * 0.5, d * 0.5
    r = min(r, hw * 0.99, hd * 0.99)
    corners = [
        (hw - r, hd - r, 0.0, math.pi * 0.5),
        (-hw + r, hd - r, math.pi * 0.5, math.pi),
        (-hw + r, -hd + r, math.pi, math.pi * 1.5),
        (hw - r, -hd + r, math.pi * 1.5, math.pi * 2.0),
    ]
    pts = []
    for cx, cy, a0, a1 in corners:
        for i in range(segs + 1):
            a = a0 + (a1 - a0) * (i / segs)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def oval_points(rx, ry, segs=48):
    """Smooth superellipse/stadium oval perimeter for mid-century rug."""
    pts = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        pts.append((math.copysign(abs(ca) ** 0.85, ca) * rx,
                    math.copysign(abs(sa) ** 0.85, sa) * ry))
    return pts


def add_extruded_poly(name, pts_2d, z_bot, z_top, mat, col, parent=None,
                      location=(0, 0, 0), rotation=(0, 0, 0), bevel_amt=0.0,
                      bevel_segs=2, planar_uv=True, smooth=True, chamfer_bottom=0.0):
    bm = bmesh.new()
    bottom_verts = [bm.verts.new((x, y, z_bot)) for (x, y) in pts_2d]
    top_verts = [bm.verts.new((x, y, z_top)) for (x, y) in pts_2d]
    if chamfer_bottom > 0.0:
        cx = sum(p[0] for p in pts_2d) / len(pts_2d)
        cy = sum(p[1] for p in pts_2d) / len(pts_2d)
        for v in bottom_verts:
            d = Vector((v.co.x - cx, v.co.y - cy, 0.0))
            if d.length > 1e-4:
                v.co.x -= (d.x / d.length) * chamfer_bottom
                v.co.y -= (d.y / d.length) * chamfer_bottom
    n = len(pts_2d)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([bottom_verts[i], bottom_verts[j], top_verts[j], top_verts[i]])
    bm.faces.new(list(reversed(bottom_verts)))
    bm.faces.new(top_verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel_amt > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_amt, segments=bevel_segs,
                        affect="EDGES", clamp_overlap=True, profile=0.5)
    mesh = finish_mesh(name, bm, mat, col, smooth=smooth, parent=parent,
                       location=location, rotation=rotation, auto_box_uv=not planar_uv)
    if planar_uv:
        xs = [p[0] for p in pts_2d]
        ys = [p[1] for p in pts_2d]
        xmin, xmax = min(xs), max(xs)
        ymin, ymax = min(ys), max(ys)
        uv_layer = mesh.data.uv_layers.new(name="UVMap")
        for poly in mesh.data.polygons:
            for li in poly.loop_indices:
                v = mesh.data.vertices[mesh.data.loops[li].vertex_index].co
                uv_layer.data[li].uv = (
                    (v.x - xmin) / max(1e-5, xmax - xmin),
                    (v.y - ymin) / max(1e-5, ymax - ymin),
                )
    return mesh


def add_strip_band(name, pts_2d, z_bot, z_top, inset, mat, col, parent=None,
                   front_only=False, u_along_x=False):
    """Create thin recessed LED strip following desk perimeter."""
    bm = bmesh.new()
    cx = sum(p[0] for p in pts_2d) / len(pts_2d)
    cy = sum(p[1] for p in pts_2d) / len(pts_2d)

    def inset_pt(p, d):
        vx, vy = p[0] - cx, p[1] - cy
        ln = math.hypot(vx, vy)
        if ln < 1e-5:
            return p
        return (p[0] - vx / ln * d, p[1] - vy / ln * d)

    outer = [inset_pt(p, inset) for p in pts_2d]
    inner = [inset_pt(p, inset + 0.014) for p in pts_2d]

    xs = [p[0] for p in outer]
    xmin, xmax = min(xs), max(xs)

    n = len(pts_2d)
    uv_data = []
    for i in range(n):
        j = (i + 1) % n
        if front_only and (outer[i][1] > -0.15 and outer[j][1] > -0.15):
            continue
        vo0 = bm.verts.new((outer[i][0], outer[i][1], z_bot))
        vo1 = bm.verts.new((outer[j][0], outer[j][1], z_bot))
        vo2 = bm.verts.new((outer[j][0], outer[j][1], z_top))
        vo3 = bm.verts.new((outer[i][0], outer[i][1], z_top))
        vi0 = bm.verts.new((inner[i][0], inner[i][1], z_bot))
        vi1 = bm.verts.new((inner[j][0], inner[j][1], z_bot))
        vi2 = bm.verts.new((inner[j][0], inner[j][1], z_top))
        vi3 = bm.verts.new((inner[i][0], inner[i][1], z_top))
        f_out = bm.faces.new([vo0, vo1, vo2, vo3])
        f_bot = bm.faces.new([vi0, vi1, vo1, vo0])
        f_top = bm.faces.new([vo3, vo2, vi2, vi3])
        for f in (f_out, f_bot, f_top):
            uv_data.append((f, outer[i][0], outer[j][0]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = finish_mesh(name, bm, mat, col, smooth=True, parent=parent, auto_box_uv=not u_along_x)
    if u_along_x:
        uv_layer = obj.data.uv_layers.new(name="UVMap")
        for poly in obj.data.polygons:
            for li in poly.loop_indices:
                v = obj.data.vertices[obj.data.loops[li].vertex_index].co
                u = max(0.0, min(1.0, (v.x - xmin) / max(1e-5, xmax - xmin)))
                uv_layer.data[li].uv = (u, 0.5)
    return obj


def add_box(name, size, mat, col, parent=None, location=(0, 0, 0),
            rotation=(0, 0, 0), bevel_amt=0.0, bevel_segs=2, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel_amt > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_amt, segments=bevel_segs,
                        affect="EDGES", clamp_overlap=True)
    return finish_mesh(name, bm, mat, col, smooth=smooth, parent=parent,
                       location=location, rotation=rotation)


def add_cylinder(name, radius_bottom, radius_top, depth, mat, col, segs=24,
                 parent=None, location=(0, 0, 0), rotation=(0, 0, 0), smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=radius_bottom, radius2=radius_top, depth=depth)
    return finish_mesh(name, bm, mat, col, smooth=smooth, parent=parent,
                       location=location, rotation=rotation)


def add_tube_between(name, p0, p1, r0, r1, mat, col, segs=16, parent=None):
    """Oriented cylinder connecting two 3D points."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    diff = v1 - v0
    length = diff.length
    if length < 1e-5:
        return None
    mid = (v0 + v1) * 0.5
    quat = Vector((0, 0, 1)).rotation_difference(diff.normalized())
    return add_cylinder(name, r0, r1, length, mat, col, segs=segs,
                        parent=parent, location=mid, rotation=quat.to_euler())


def add_box_between(name, p0, p1, w, t, mat, col, parent=None, bevel_amt=0.004):
    """Oriented rectangular bar connecting two 3D points."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    diff = v1 - v0
    length = diff.length
    if length < 1e-5:
        return None
    mid = (v0 + v1) * 0.5
    quat = Vector((0, 0, 1)).rotation_difference(diff.normalized())
    return add_box(name, (w, t, length), mat, col, parent=parent,
                   location=mid, rotation=quat.to_euler(), bevel_amt=bevel_amt, bevel_segs=2)


# ---------------------------------------------------------------------------
# Monitors (EXACT Screen_* Mesh Names + Clean Flat 0..1 Upright UVs Facing -Y)
# ---------------------------------------------------------------------------

def build_monitor(screen_name, width, height, bezel_mat, screen_mat, col, parent,
                  location, yaw_rad=0.0, curve_depth=0.0, segs_x=16, trim_mat=None):
    """Build monitor bezel shell + completely separate upright Screen_* mesh.
    Facing -Y in Blender space (exports to +Z in Godot/Three.js).
    """
    mon_root = make_empty(f"Mount_{screen_name}", col, parent=parent,
                          location=location, rotation=(0.0, 0.0, yaw_rad))

    bezel = 0.011
    bezel_bot = 0.016
    shell_depth = 0.020
    full_w = width + bezel * 2
    full_h = height + bezel + bezel_bot
    z_shift = (bezel - bezel_bot) * 0.5  # screen slightly higher than bottom chin

    def curve_y(x_norm):
        # Concave toward viewer (-Y): center at y=0, outer edges move toward -Y
        return -curve_depth * (x_norm * x_norm)

    # 1) Bezel / Housing shell (curved or flat)
    bm_bez = bmesh.new()
    segs = max(1, segs_x if curve_depth > 0.001 else 1)
    front_b, front_t, back_b, back_t = [], [], [], []
    for i in range(segs + 1):
        u = i / segs
        x = (u - 0.5) * full_w
        xn = (u - 0.5) * 2.0
        yf = curve_y(xn)
        yb = yf + shell_depth
        front_b.append(bm_bez.verts.new((x, yf, -full_h * 0.5 + z_shift)))
        front_t.append(bm_bez.verts.new((x, yf, full_h * 0.5 + z_shift)))
        back_b.append(bm_bez.verts.new((x, yb, -full_h * 0.5 + z_shift)))
        back_t.append(bm_bez.verts.new((x, yb, full_h * 0.5 + z_shift)))

    for i in range(segs):
        bm_bez.faces.new([front_b[i], front_b[i + 1], front_t[i + 1], front_t[i]])
        bm_bez.faces.new([back_b[i + 1], back_b[i], back_t[i], back_t[i + 1]])
        bm_bez.faces.new([front_t[i], front_t[i + 1], back_t[i + 1], back_t[i]])
        bm_bez.faces.new([back_b[i], back_b[i + 1], front_b[i + 1], front_b[i]])
    bm_bez.faces.new([back_b[0], front_b[0], front_t[0], back_t[0]])
    bm_bez.faces.new([front_b[-1], back_b[-1], back_t[-1], front_t[-1]])
    bmesh.ops.recalc_face_normals(bm_bez, faces=bm_bez.faces)
    bmesh.ops.bevel(bm_bez, geom=list(bm_bez.edges), offset=0.0025, segments=1,
                    affect="EDGES", clamp_overlap=True)
    finish_mesh(f"Bezel_{screen_name}", bm_bez, bezel_mat, col, smooth=True, parent=mon_root)

    # Rear VESA hub bump
    add_box(f"VesaHub_{screen_name}", (0.11, 0.024, 0.11), bezel_mat, col,
            parent=mon_root, location=(0.0, shell_depth + 0.011, z_shift), bevel_amt=0.004)

    # Optional subtle accent chin strip
    if trim_mat is not None:
        add_box(f"Trim_{screen_name}", (full_w * 0.35, 0.004, 0.003), trim_mat, col,
                parent=mon_root, location=(0.0, -0.002, -full_h * 0.5 + z_shift + 0.006))

    # 2) EXACT Screen display mesh (clean planar 0..1 upright UVs facing -Y -> glTF +Z)
    bm_scr = bmesh.new()
    uv_layer = bm_scr.loops.layers.uv.new("UVMap")
    sb_verts, st_verts = [], []
    for i in range(segs + 1):
        u = i / segs
        x = (u - 0.5) * width
        xn = (x / (full_w * 0.5))
        yf = curve_y(xn) - 0.0045  # cleanly proud of bezel front face (no z-fighting)
        sb_verts.append(bm_scr.verts.new((x, yf, -height * 0.5)))
        st_verts.append(bm_scr.verts.new((x, yf, height * 0.5)))

    for i in range(segs):
        u0 = i / segs
        u1 = (i + 1) / segs
        # Vertex order chosen so face normal points toward -Y (viewer / chair)
        f = bm_scr.faces.new([sb_verts[i], sb_verts[i + 1], st_verts[i + 1], st_verts[i]])
        uvs = [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)]
        for loop, uv in zip(f.loops, uvs):
            loop[uv_layer].uv = uv

    # Ensure normals explicitly point toward -Y (do NOT blind-recalc on open plane)
    for f in bm_scr.faces:
        f.normal_update()
        if f.normal.y > 0.0:
            f.normal_flip()

    scr_mesh = bpy.data.meshes.new(screen_name)
    bm_scr.to_mesh(scr_mesh)
    bm_scr.free()
    for p in scr_mesh.polygons:
        p.use_smooth = True
    scr_mesh.materials.append(screen_mat)
    scr_obj = bpy.data.objects.new(screen_name, scr_mesh)
    scr_obj.location = (0.0, 0.0, 0.0)
    col.objects.link(scr_obj)
    scr_obj.parent = mon_root
    return mon_root, scr_obj


def build_dual_monitor_arm(prefix, arm_mat, joint_mat, col, parent,
                           clamp_xy, desk_top_z, left_target, right_target):
    cx, cy = clamp_xy
    # Desk C-clamp base
    add_box(f"{prefix}_ClampBase", (0.11, 0.095, 0.022), arm_mat, col, parent=parent,
            location=(cx, cy, desk_top_z + 0.011), bevel_amt=0.004)
    add_cylinder(f"{prefix}_Post", 0.022, 0.022, 0.13, arm_mat, col, segs=20,
                 parent=parent, location=(cx, cy, desk_top_z + 0.075))
    hub = (cx, cy, desk_top_z + 0.14)
    add_cylinder(f"{prefix}_HubJoint", 0.030, 0.030, 0.045, joint_mat, col, segs=20,
                 parent=parent, location=hub)

    for side, target in (("L", left_target), ("R", right_target)):
        tx, ty, tz = target
        elbow = (cx + (tx - cx) * 0.52, cy - 0.03, desk_top_z + 0.25)
        add_box_between(f"{prefix}_ArmLower_{side}", hub, elbow, 0.034, 0.024, arm_mat, col, parent=parent)
        add_cylinder(f"{prefix}_Elbow_{side}", 0.020, 0.020, 0.036, joint_mat, col, segs=16,
                     parent=parent, location=elbow)
        add_box_between(f"{prefix}_ArmUpper_{side}", elbow, (tx, ty + 0.04, tz), 0.030, 0.022,
                        arm_mat, col, parent=parent)


# ---------------------------------------------------------------------------
# Shared Desk Props (Keyboard, Mouse, Mug, Ergonomic Chair)
# ---------------------------------------------------------------------------

def build_keyboard(prefix, body_mat, key_mat, accent_key_mat, col, parent,
                   location, mat_glow=None):
    kb = make_empty(f"{prefix}_Keyboard", col, parent=parent, location=location,
                    rotation=(math.radians(5.0), 0.0, 0.0))
    add_box(f"{prefix}_KB_Base", (0.335, 0.125, 0.015), body_mat, col, parent=kb,
            location=(0, 0, 0.0075), bevel_amt=0.003)
    if mat_glow is not None:
        add_box(f"{prefix}_KB_Glow", (0.320, 0.112, 0.003), mat_glow, col, parent=kb,
                location=(0, 0, 0.0015))
    # 5 neat rows of keycaps
    rows = [
        (0.042, 13, 0.019, 0.017),
        (0.021, 13, 0.019, 0.017),
        (0.000, 12, 0.020, 0.017),
        (-0.021, 11, 0.021, 0.017),
        (-0.042, 6, 0.024, 0.017),  # bottom row with wide spacebar
    ]
    bm_std = bmesh.new()
    bm_acc = bmesh.new()
    for ri, (ry, count, kw, kd) in enumerate(rows):
        if ri == 4:
            # Spacebar + modifier keys
            specs = [(-0.132, 0.032), (-0.095, 0.030), (0.0, 0.135), (0.095, 0.030), (0.132, 0.032)]
            for kx, sw in specs:
                res = bmesh.ops.create_cube(bm_std, size=1.0)
                bmesh.ops.scale(bm_std, vec=(sw, kd, 0.008), verts=res["verts"])
                bmesh.ops.translate(bm_std, vec=(kx, ry, 0.018), verts=res["verts"])
        else:
            span = 0.305
            for ci in range(count):
                kx = -span * 0.5 + (ci + 0.5) * (span / count)
                use_acc = (ri == 0 and ci == 0) or (ri == 2 and ci == count - 1)
                if accent_key_mat is not None and (ri % 2 == 1 and ci in (0, count - 1)):
                    use_acc = True
                target_bm = bm_acc if (use_acc and accent_key_mat is not None) else bm_std
                res = bmesh.ops.create_cube(target_bm, size=1.0)
                bmesh.ops.scale(target_bm, vec=(kw, kd, 0.008), verts=res["verts"])
                bmesh.ops.translate(target_bm, vec=(kx, ry, 0.018), verts=res["verts"])
    finish_mesh(f"{prefix}_KB_Keys", bm_std, key_mat, col, smooth=False, parent=kb)
    if accent_key_mat is not None and len(bm_acc.verts) > 0:
        finish_mesh(f"{prefix}_KB_KeysAccent", bm_acc, accent_key_mat, col, smooth=False, parent=kb)
    else:
        bm_acc.free()
    return kb


def build_mouse(prefix, body_mat, accent_mat, col, parent, location):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.0)
    for v in bm.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0
        v.co.x *= 0.031
        v.co.y *= 0.052
        v.co.z *= 0.032
    finish_mesh(f"{prefix}_Mouse", bm, body_mat, col, smooth=True, parent=parent, location=location)
    # Scroll wheel detail
    add_cylinder(f"{prefix}_MouseWheel", 0.006, 0.006, 0.005, accent_mat, col, segs=12,
                 parent=parent, location=(location[0], location[1] + 0.022, location[2] + 0.028),
                 rotation=(0, math.pi * 0.5, 0))


def build_mug(prefix, body_mat, accent_mat, col, parent, location, style="band"):
    mug = make_empty(f"{prefix}_Mug", col, parent=parent, location=location)
    r_out = 0.041
    h = 0.095
    # Hollow cylinder via revolved profile
    bm = bmesh.new()
    segs = 28
    prof = [
        (0.0, 0.0), (r_out * 0.88, 0.0), (r_out, 0.008), (r_out, h),
        (r_out - 0.006, h), (r_out - 0.006, 0.012), (0.0, 0.012),
    ]
    rings = []
    for pr, pz in prof:
        if pr < 1e-4:
            rings.append([bm.verts.new((0, 0, pz))])
        else:
            rings.append([
                bm.verts.new((pr * math.cos(2 * math.pi * i / segs),
                              pr * math.sin(2 * math.pi * i / segs), pz))
                for i in range(segs)
            ])
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        if len(r0) == 1:
            for i in range(segs):
                bm.faces.new([r0[0], r1[(i + 1) % segs], r1[i]])
        elif len(r1) == 1:
            for i in range(segs):
                bm.faces.new([r0[i], r0[(i + 1) % segs], r1[0]])
        else:
            for i in range(segs):
                j = (i + 1) % segs
                bm.faces.new([r0[i], r0[j], r1[j], r1[i]])
    finish_mesh(f"{prefix}_MugBody", bm, body_mat, col, smooth=True, parent=mug)

    # Dark coffee liquid disc
    coffee_mat = make_mat("Mat_Coffee_Liquid", "#2B1B12", roughness=0.08, metallic=0.0)
    add_cylinder(f"{prefix}_Coffee", r_out - 0.007, r_out - 0.007, 0.004, coffee_mat,
                 col, segs=24, parent=mug, location=(0, 0, h - 0.018))

    # D-handle
    bm_h = bmesh.new()
    h_steps = 12
    prev_ring = None
    for s in range(h_steps + 1):
        t = s / h_steps
        ang = -math.pi * 0.5 + t * math.pi
        hx = r_out - 0.002 + 0.025 * math.cos(ang)
        hz = h * 0.5 + 0.028 * math.sin(ang)
        tangent = Vector((-0.025 * math.sin(ang), 0.0, 0.028 * math.cos(ang))).normalized()
        normal = Vector((tangent.z, 0.0, -tangent.x))
        bino = Vector((0.0, 1.0, 0.0))
        ring = []
        for k in range(10):
            ca = math.cos(2 * math.pi * k / 10)
            sa = math.sin(2 * math.pi * k / 10)
            pt = Vector((hx, 0.0, hz)) + normal * (ca * 0.0065) + bino * (sa * 0.005)
            ring.append(bm_h.verts.new(pt))
        if prev_ring is not None:
            for k in range(10):
                kn = (k + 1) % 10
                bm_h.faces.new([prev_ring[k], prev_ring[kn], ring[kn], ring[k]])
        prev_ring = ring
    finish_mesh(f"{prefix}_MugHandle", bm_h, body_mat, col, smooth=True, parent=mug)

    # Distinct themed accent
    if style == "band":
        add_cylinder(f"{prefix}_MugAccentBand", r_out + 0.0008, r_out + 0.0008, 0.014,
                     accent_mat, col, segs=28, parent=mug, location=(0, 0, h * 0.24))
    elif style == "rim":
        # Open-ended hollow ring so dark coffee inside remains clearly visible
        bm_r = bmesh.new()
        segs_r = 28
        r_in = r_out - 0.0065
        r_ou = r_out + 0.0006
        z0, z1 = h - 0.008, h + 0.001
        v_o0 = [bm_r.verts.new((r_ou * math.cos(2 * math.pi * i / segs_r), r_ou * math.sin(2 * math.pi * i / segs_r), z0)) for i in range(segs_r)]
        v_o1 = [bm_r.verts.new((r_ou * math.cos(2 * math.pi * i / segs_r), r_ou * math.sin(2 * math.pi * i / segs_r), z1)) for i in range(segs_r)]
        v_i1 = [bm_r.verts.new((r_in * math.cos(2 * math.pi * i / segs_r), r_in * math.sin(2 * math.pi * i / segs_r), z1)) for i in range(segs_r)]
        v_i0 = [bm_r.verts.new((r_in * math.cos(2 * math.pi * i / segs_r), r_in * math.sin(2 * math.pi * i / segs_r), z0)) for i in range(segs_r)]
        for i in range(segs_r):
            j = (i + 1) % segs_r
            bm_r.faces.new([v_o0[i], v_o0[j], v_o1[j], v_o1[i]])
            bm_r.faces.new([v_o1[i], v_o1[j], v_i1[j], v_i1[i]])
            bm_r.faces.new([v_i1[i], v_i1[j], v_i0[j], v_i0[i]])
        finish_mesh(f"{prefix}_MugAccentRim", bm_r, accent_mat, col, smooth=True, parent=mug)
    elif style == "base":
        add_cylinder(f"{prefix}_MugAccentBase", r_out + 0.0007, r_out + 0.0007, 0.024,
                     accent_mat, col, segs=28, parent=mug, location=(0, 0, 0.018))
    return mug


def build_ergo_chair(prefix, frame_mat, seat_mat, back_mat, base_mat, accent_mat,
                     col, parent, location=(0.0, -0.66, 0.0), has_arms=True,
                     shell_back_mat=None):
    """Build articulated ergonomic task chair facing +Y (into desk monitors).
    Casters strictly touch Z = 0.0; seat top surface sits at Z = 0.46.
    """
    chair = make_empty(f"{prefix}_Chair", col, parent=parent, location=location)
    caster_mat = make_mat("Mat_Caster_Rubber", "#1D2024", roughness=0.72, metallic=0.1)

    # 5-star base + casters touching Z = 0.0
    hub_z = 0.092
    add_cylinder(f"{prefix}_ChairHub", 0.036, 0.032, 0.055, base_mat, col, segs=20,
                 parent=chair, location=(0, 0, hub_z))
    for i in range(5):
        ang = (2.0 * math.pi * i / 5.0) + math.pi * 0.1
        dx, dy = math.cos(ang), math.sin(ang)
        leg_end = (dx * 0.30, dy * 0.30, 0.068)
        add_tube_between(f"{prefix}_StarLeg_{i}", (dx * 0.02, dy * 0.02, hub_z), leg_end,
                         0.018, 0.013, base_mat, col, segs=12, parent=chair)
        # Caster stem + twin wheel (wheel radius 0.027 -> center at Z = 0.027!)
        add_cylinder(f"{prefix}_CasterStem_{i}", 0.008, 0.008, 0.042, base_mat, col, segs=10,
                     parent=chair, location=(leg_end[0], leg_end[1], 0.048))
        add_cylinder(f"{prefix}_CasterWheel_{i}", 0.027, 0.027, 0.036, caster_mat, col, segs=16,
                     parent=chair, location=(leg_end[0], leg_end[1], 0.027),
                     rotation=(0, math.pi * 0.5, ang))

    # Gas lift column + under-seat tilt mechanism
    add_cylinder(f"{prefix}_GasLift", 0.024, 0.020, 0.31, base_mat, col, segs=18,
                 parent=chair, location=(0, 0, 0.255))
    add_box(f"{prefix}_Mech", (0.20, 0.22, 0.048), base_mat, col, parent=chair,
            location=(0, -0.02, 0.39), bevel_amt=0.008)

    # Seat cushion (top surface strictly at Z = 0.46)
    seat_pts = rounded_rect_points(0.49, 0.45, 0.085, segs=6)
    add_extruded_poly(f"{prefix}_SeatBase", seat_pts, 0.402, 0.432, frame_mat, col,
                      parent=chair, location=(0, 0.01, 0), bevel_amt=0.008)
    add_extruded_poly(f"{prefix}_SeatPad", rounded_rect_points(0.47, 0.43, 0.08, segs=6),
                      0.428, 0.460, seat_mat, col, parent=chair, location=(0, 0.015, 0), bevel_amt=0.012)

    # Spine connecting seat to backrest
    if shell_back_mat is not None:
        # Mid-century curved molded walnut outer shell + oatmeal cushion (Claude!)
        add_box_between(f"{prefix}_BackStem", (0, -0.14, 0.41), (0, -0.24, 0.54),
                        0.06, 0.022, base_mat, col, parent=chair)
        shell_pts = rounded_rect_points(0.48, 0.44, 0.11, segs=8)
        # Build gently curved back shell leaning backward 12°
        back_grp = make_empty(f"{prefix}_BackGroup", col, parent=chair,
                              location=(0, -0.225, 0.69), rotation=(math.radians(-12.0), 0, 0))
        # Note: rotation (pi/2, 0, 0) maps local +Z -> world -Y (rearward) and -Z -> world +Y (forward toward agent!)
        add_extruded_poly(f"{prefix}_BackShell", shell_pts, 0.000, 0.026, shell_back_mat, col,
                          parent=back_grp, rotation=(math.pi * 0.5, 0, 0), bevel_amt=0.010, planar_uv=True)
        add_extruded_poly(f"{prefix}_BackCushion", rounded_rect_points(0.44, 0.40, 0.095, segs=8),
                          -0.026, 0.004, back_mat, col,
                          parent=back_grp, rotation=(math.pi * 0.5, 0, 0), bevel_amt=0.014, planar_uv=True)
    else:
        # Modern ergonomic mesh frame + lumbar accent cap (Antigravity & Codex!)
        add_box_between(f"{prefix}_BackStem", (0, -0.12, 0.40), (0, -0.255, 0.56),
                        0.068, 0.026, frame_mat, col, parent=chair, bevel_amt=0.008)
        back_grp = make_empty(f"{prefix}_BackGroup", col, parent=chair,
                              location=(0, -0.235, 0.72), rotation=(math.radians(-11.0), 0, 0))
        # Outer U-frame bars
        add_box(f"{prefix}_BackFrameL", (0.032, 0.030, 0.48), frame_mat, col, parent=back_grp,
                location=(-0.215, 0, 0), bevel_amt=0.008)
        add_box(f"{prefix}_BackFrameR", (0.032, 0.030, 0.48), frame_mat, col, parent=back_grp,
                location=(0.215, 0, 0), bevel_amt=0.008)
        add_box(f"{prefix}_BackFrameTop", (0.46, 0.030, 0.034), frame_mat, col, parent=back_grp,
                location=(0, 0, 0.235), bevel_amt=0.008)
        add_box(f"{prefix}_BackFrameBot", (0.45, 0.032, 0.042), frame_mat, col, parent=back_grp,
                location=(0, 0, -0.235), bevel_amt=0.008)
        # Breathable mesh panel inside frame
        add_box(f"{prefix}_BackMesh", (0.41, 0.012, 0.45), back_mat, col, parent=back_grp,
                location=(0, 0.004, 0), bevel_amt=0.003)
        # Y-spine lumbar support
        add_box(f"{prefix}_LumbarBar", (0.39, 0.020, 0.042), frame_mat, col, parent=back_grp,
                location=(0, -0.016, -0.06), bevel_amt=0.006)
        if accent_mat is not None:
            # Distinctive lumbar accent cap + subtle top rim trim
            add_box(f"{prefix}_LumbarAccent", (0.095, 0.012, 0.036), accent_mat, col, parent=back_grp,
                    location=(0, -0.027, -0.06), bevel_amt=0.004)
            add_box(f"{prefix}_TopTrimAccent", (0.36, 0.010, 0.008), accent_mat, col, parent=back_grp,
                    location=(0, -0.014, 0.252), bevel_amt=0.002)

    if has_arms:
        for side, sx in (("L", -0.268), ("R", 0.268)):
            add_box_between(f"{prefix}_ArmPost_{side}", (sx * 0.72, -0.02, 0.40),
                            (sx, -0.02, 0.50), 0.030, 0.026, frame_mat, col, parent=chair)
            add_box(f"{prefix}_ArmVert_{side}", (0.028, 0.032, 0.145), frame_mat, col, parent=chair,
                    location=(sx, -0.02, 0.56), bevel_amt=0.006)
            add_box(f"{prefix}_ArmPad_{side}", (0.072, 0.23, 0.024), seat_mat, col, parent=chair,
                    location=(sx, 0.01, 0.635), bevel_amt=0.008)
    return chair


# ---------------------------------------------------------------------------
# Workstation Builders
# ---------------------------------------------------------------------------

def build_antigravity_station():
    col = make_collection("Workstation_Antigravity")
    root = make_empty("Workstation_Antigravity", col)

    # Materials from docs/art_bible.md §1.2 & §2
    grad_img = make_gradient_image(
        "Tex_Antigravity_LED",
        [(0.0, "#00D4FF"), (0.48, "#4285F4"), (1.0, "#7C5CFF")],
    )
    mat_white = make_mat("Mat_AG_PearlWhite", "#F2F5F9", metallic=0.08, roughness=0.25, coat=0.3)
    mat_silver = make_mat("Mat_AG_SilverBrush", "#BFC7D1", metallic=0.90, roughness=0.28)
    mat_gray_mesh = make_mat("Mat_AG_CloudGray", "#8F98A3", metallic=0.0, roughness=0.78)
    mat_mat_pad = make_mat("Mat_AG_DeskMat", "#A7B1BD", metallic=0.0, roughness=0.86)
    mat_led_grad = make_mat("Mat_AG_LED_Grad", "#00D4FF", roughness=0.15,
                            emit_image=grad_img, emission_strength=3.6)
    mat_cyan = make_mat("Mat_AG_Emit_Cyan", "#00D4FF", roughness=0.15,
                        emission_hex="#00D4FF", emission_strength=3.4)
    mat_violet = make_mat("Mat_AG_Emit_Violet", "#7C5CFF", roughness=0.15,
                          emission_hex="#7C5CFF", emission_strength=3.0)
    mat_bezel = make_mat("Mat_AG_Bezel", "#2A313D", metallic=0.70, roughness=0.32)
    mat_prism = make_mat("Mat_AG_PrismGlass", "#DCE8FF", metallic=0.0, roughness=0.04,
                         emission_hex="#7C5CFF", emission_strength=0.45, alpha=0.48, ior=1.52)
    mat_scr_main = make_mat(
        "Mat_Screen_Antigravity_Main", "#101B2D", roughness=0.16,
        emit_image=make_screen_fallback_image("Fallback_AG_Main", "#101B2D", "#00D4FF"),
        emission_strength=1.25,
    )
    mat_scr_side = make_mat(
        "Mat_Screen_Antigravity_Side", "#101B2D", roughness=0.16,
        emit_image=make_screen_fallback_image("Fallback_AG_Side", "#101B2D", "#7C5CFF"),
        emission_strength=1.25,
    )

    # Tabletop (generously rounded corners, Z top = 0.74)
    top_pts = rounded_rect_points(1.74, 0.80, 0.12, segs=10)
    add_extruded_poly("AG_DeskTop", top_pts, 0.704, 0.740, mat_white, col, parent=root,
                      bevel_amt=0.008, bevel_segs=2)

    # Continuous cyan->blue->violet underglow LED strip
    add_strip_band("AG_UnderglowLED", top_pts, 0.695, 0.706, 0.016, mat_led_grad,
                   col, parent=root, front_only=False, u_along_x=True)

    # Subtle brushed silver splayed A-frame legs (touching Z = 0.0)
    for side, sx in (("L", -0.68), ("R", 0.68)):
        add_box_between(f"AG_LegFront_{side}", (sx, -0.26, 0.68), (sx * 1.07, -0.32, 0.012),
                        0.036, 0.052, mat_silver, col, parent=root, bevel_amt=0.006)
        add_box_between(f"AG_LegRear_{side}", (sx, 0.26, 0.68), (sx * 1.07, 0.32, 0.012),
                        0.036, 0.052, mat_silver, col, parent=root, bevel_amt=0.006)
        # Upper curved cross-rail + foot caps
        add_box(f"AG_LegTopRail_{side}", (0.042, 0.56, 0.038), mat_silver, col, parent=root,
                location=(sx, 0.0, 0.675), bevel_amt=0.006)
        add_cylinder(f"AG_FootF_{side}", 0.022, 0.024, 0.014, mat_bezel, col, segs=14,
                     parent=root, location=(sx * 1.07, -0.32, 0.007))
        add_cylinder(f"AG_FootR_{side}", 0.022, 0.024, 0.014, mat_bezel, col, segs=14,
                     parent=root, location=(sx * 1.07, 0.32, 0.007))
    # Rear structural modesty beam
    add_box("AG_CrossBeam", (1.36, 0.042, 0.036), mat_silver, col, parent=root,
            location=(0.0, 0.22, 0.65), bevel_amt=0.005)

    # Dual curved 16:9 monitors on silver articulated arm
    build_dual_monitor_arm("AG_MonArm", mat_silver, mat_bezel, col, root,
                           clamp_xy=(0.0, 0.34), desk_top_z=0.74,
                           left_target=(-0.315, 0.21, 1.06), right_target=(0.315, 0.21, 1.06))
    build_monitor("Screen_Antigravity_Main", 0.60, 0.3375, mat_bezel, mat_scr_main, col, root,
                  location=(-0.315, 0.21, 1.06), yaw_rad=0.13, curve_depth=0.018, trim_mat=mat_cyan)
    build_monitor("Screen_Antigravity_Side", 0.60, 0.3375, mat_bezel, mat_scr_side, col, root,
                  location=(0.315, 0.21, 1.06), yaw_rad=-0.13, curve_depth=0.018, trim_mat=mat_violet)

    # Desk mat, keyboard, mouse, cyan-band mug
    add_extruded_poly("AG_DeskMat", rounded_rect_points(0.78, 0.36, 0.018, segs=6),
                      0.740, 0.744, mat_mat_pad, col, parent=root, location=(0.0, -0.18, 0.0),
                      bevel_amt=0.0015)
    build_keyboard("AG", mat_white, mat_white, mat_cyan, col, root,
                   location=(-0.05, -0.22, 0.744), mat_glow=mat_led_grad)
    build_mouse("AG", mat_white, mat_silver, col, root, location=(0.24, -0.20, 0.744))
    build_mug("AG", mat_white, mat_cyan, col, root, location=(0.51, -0.05, 0.740), style="band")

    # Illuminated faceted prism desk lamp (left corner, matches concept sheet + brief!)
    prism_grp = make_empty("AG_PrismLamp", col, parent=root, location=(-0.58, 0.08, 0.740))
    add_cylinder("AG_PrismBase", 0.068, 0.064, 0.012, mat_silver, col, segs=32,
                 parent=prism_grp, location=(0, 0, 0.006))
    add_cylinder("AG_PrismRing", 0.054, 0.054, 0.005, mat_cyan, col, segs=32,
                 parent=prism_grp, location=(0, 0, 0.013))
    # Outer glass pyramid prism
    add_cylinder("AG_PrismOuter", 0.068, 0.002, 0.135, mat_prism, col, segs=4,
                 parent=prism_grp, location=(0, 0, 0.080), rotation=(0, 0, math.pi * 0.25), smooth=False)
    # Inner floating emissive core diamond
    bm_core = bmesh.new()
    bmesh.ops.create_icosphere(bm_core, subdivisions=0, radius=0.028)
    bmesh.ops.scale(bm_core, vec=(0.8, 0.8, 1.35), verts=bm_core.verts)
    finish_mesh("AG_PrismCore", bm_core, mat_violet, col, smooth=False,
                parent=prism_grp, location=(0, 0, 0.064))

    # Ergonomic white & gray mesh chair (sleek silver lumbar accent matching concept art)
    build_ergo_chair("AG", mat_white, mat_gray_mesh, mat_gray_mesh, mat_silver, mat_silver,
                     col, root, location=(0.0, -0.66, 0.0), has_arms=True)

    return col, root


def build_codex_station():
    col = make_collection("Workstation_Codex")
    root = make_empty("Workstation_Codex", col)

    # Materials from docs/art_bible.md §1.3 & §2
    mat_obs = make_mat("Mat_CX_Obsidian", "#222629", metallic=0.15, roughness=0.46)
    mat_black = make_mat("Mat_CX_BlackAnod", "#16191C", metallic=0.82, roughness=0.34)
    mat_gun = make_mat("Mat_CX_Gunmetal", "#444B52", metallic=0.88, roughness=0.32)
    mat_mat_pad = make_mat("Mat_CX_DeskMat", "#1A1D20", metallic=0.0, roughness=0.88)
    mat_mesh = make_mat("Mat_CX_ChairMesh", "#25292D", metallic=0.0, roughness=0.82)
    mat_mint = make_mat("Mat_CX_Emit_Mint", "#34E5A4", roughness=0.15,
                        emission_hex="#34E5A4", emission_strength=3.2)
    mat_emerald = make_mat("Mat_CX_EmeraldCore", "#10A37F", metallic=0.1, roughness=0.38,
                           emission_hex="#10A37F", emission_strength=0.6)
    mat_bezel = make_mat("Mat_CX_Bezel", "#16191C", metallic=0.75, roughness=0.30)
    mat_scr_main = make_mat(
        "Mat_Screen_Codex_Main", "#0F1616", roughness=0.16,
        emit_image=make_screen_fallback_image("Fallback_CX_Main", "#0F1616", "#34E5A4"),
        emission_strength=1.25,
    )
    mat_scr_side = make_mat(
        "Mat_Screen_Codex_Side", "#0F1616", roughness=0.16,
        emit_image=make_screen_fallback_image("Fallback_CX_Side", "#0F1616", "#34E5A4", w=144, h=256),
        emission_strength=1.25,
    )

    # Sharp chamfered obsidian tabletop
    top_pts = rounded_rect_points(1.78, 0.80, 0.025, segs=4)
    add_extruded_poly("CX_DeskTop", top_pts, 0.704, 0.740, mat_obs, col, parent=root,
                      bevel_amt=0.006, bevel_segs=1)

    # Crisp emerald-mint LED edge strip along front underside lip
    add_strip_band("CX_EmeraldLED", top_pts, 0.697, 0.705, 0.012, mat_mint,
                   col, parent=root, front_only=True)

    # Height-adjust control paddle box under front-right lip
    add_box("CX_ControlPaddle", (0.11, 0.055, 0.022), mat_black, col, parent=root,
            location=(0.56, -0.37, 0.690), bevel_amt=0.004)

    # Heavy matte-black anodized T-legs (touching Z = 0.0)
    for side, sx in (("L", -0.71), ("R", 0.71)):
        # Flat sled foot
        add_box(f"CX_SledFoot_{side}", (0.072, 0.68, 0.022), mat_black, col, parent=root,
                location=(sx, 0.0, 0.016), bevel_amt=0.005)
        add_box(f"CX_FootPadF_{side}", (0.064, 0.06, 0.006), mat_gun, col, parent=root,
                location=(sx, -0.29, 0.003))
        add_box(f"CX_FootPadR_{side}", (0.064, 0.06, 0.006), mat_gun, col, parent=root,
                location=(sx, 0.29, 0.003))
        # Dual telescoping square column
        add_box(f"CX_ColLower_{side}", (0.064, 0.088, 0.36), mat_black, col, parent=root,
                location=(sx, 0.03, 0.20), bevel_amt=0.004)
        add_box(f"CX_ColUpper_{side}", (0.054, 0.076, 0.34), mat_black, col, parent=root,
                location=(sx, 0.03, 0.52), bevel_amt=0.004)
        # Top mounting bracket
        add_box(f"CX_TopBracket_{side}", (0.068, 0.54, 0.028), mat_black, col, parent=root,
                location=(sx, 0.0, 0.690), bevel_amt=0.004)
    add_box("CX_CrossFrame", (1.38, 0.065, 0.042), mat_black, col, parent=root,
            location=(0.0, 0.14, 0.665), bevel_amt=0.004)

    # Ultrawide curved main + VERTICAL 9:16 portrait coding side monitor
    build_dual_monitor_arm("CX_MonArm", mat_black, mat_gun, col, root,
                           clamp_xy=(0.02, 0.34), desk_top_z=0.74,
                           left_target=(-0.14, 0.21, 1.07), right_target=(0.43, 0.19, 1.08))
    build_monitor("Screen_Codex_Main", 0.78, 0.334, mat_bezel, mat_scr_main, col, root,
                  location=(-0.14, 0.21, 1.07), yaw_rad=0.04, curve_depth=0.024, trim_mat=mat_mint)
    build_monitor("Screen_Codex_Side", 0.285, 0.506, mat_bezel, mat_scr_side, col, root,
                  location=(0.43, 0.19, 1.08), yaw_rad=-0.18, curve_depth=0.0, trim_mat=mat_mint)

    # Desk mat, dark mechanical keyboard, mouse, mint-rim mug
    add_extruded_poly("CX_DeskMat", rounded_rect_points(0.82, 0.36, 0.012, segs=4),
                      0.740, 0.744, mat_mat_pad, col, parent=root, location=(-0.03, -0.18, 0.0),
                      bevel_amt=0.001)
    build_keyboard("CX", mat_black, mat_obs, mat_emerald, col, root,
                   location=(-0.08, -0.22, 0.744), mat_glow=mat_mint)
    build_mouse("CX", mat_obs, mat_mint, col, root, location=(0.22, -0.20, 0.744))
    build_mug("CX", mat_obs, mat_mint, col, root, location=(0.52, -0.06, 0.740), style="rim")

    # Minimalist matte-black L-bar desk lamp on left edge
    lamp = make_empty("CX_DeskLamp", col, parent=root, location=(-0.69, 0.16, 0.740))
    add_cylinder("CX_LampBase", 0.062, 0.062, 0.014, mat_black, col, segs=24,
                 parent=lamp, location=(0, 0, 0.007))
    add_box("CX_LampStem", (0.018, 0.018, 0.42), mat_black, col, parent=lamp,
            location=(0, 0, 0.22), bevel_amt=0.003)
    add_box("CX_LampHead", (0.20, 0.022, 0.016), mat_black, col, parent=lamp,
            location=(0.09, -0.02, 0.425), bevel_amt=0.003)
    add_box("CX_LampGlow", (0.175, 0.012, 0.004), mat_mint, col, parent=lamp,
            location=(0.09, -0.02, 0.416))

    # Dark ergonomic chair with emerald lumbar cap
    build_ergo_chair("CX", mat_black, mat_mesh, mat_mesh, mat_black, mat_emerald,
                     col, root, location=(0.0, -0.66, 0.0), has_arms=True)

    return col, root


def build_claude_station():
    col = make_collection("Workstation_Claude")
    root = make_empty("Workstation_Claude", col)

    # Embedded procedural textures matching claude_station.png
    walnut_img = make_walnut_image()
    rug_img = make_woven_rug_image()
    speckle_img = make_speckle_ceramic_image()

    # Materials from docs/art_bible.md §1.4 & §2
    mat_walnut = make_mat("Mat_CL_Walnut", "#6F4B32", metallic=0.0, roughness=0.42,
                          coat=0.12, image=walnut_img)
    mat_cream = make_mat("Mat_CL_CreamCeramic", "#EFE7DA", metallic=0.0, roughness=0.34,
                         coat=0.18)
    mat_speckle = make_mat("Mat_CL_CreamSpeckle", "#EFE7DA", metallic=0.0, roughness=0.38,
                           image=speckle_img)
    mat_terra = make_mat("Mat_CL_Terracotta", "#C97A57", metallic=0.0, roughness=0.78)
    mat_rug = make_mat("Mat_CL_TerracottaRug", "#C97A57", metallic=0.0, roughness=0.92,
                       image=rug_img)
    mat_taupe = make_mat("Mat_CL_OatmealTaupe", "#9A8A7B", metallic=0.0, roughness=0.86)
    mat_brass = make_mat("Mat_CL_Brass", "#C19E5F", metallic=0.95, roughness=0.26)
    mat_bronze = make_mat("Mat_CL_Bronze", "#3A2F28", metallic=0.82, roughness=0.38)
    mat_amber = make_mat("Mat_CL_Emit_Amber", "#FFB969", roughness=0.15,
                         emission_hex="#FFB969", emission_strength=3.6)
    mat_succulent = make_mat("Mat_CL_Succulent", "#5B7E52", metallic=0.0, roughness=0.45)
    mat_soil = make_mat("Mat_CL_Soil", "#3E2F26", metallic=0.0, roughness=0.95)
    mat_scr_main = make_mat(
        "Mat_Screen_Claude_Main", "#231A15", roughness=0.18,
        emit_image=make_screen_fallback_image("Fallback_CL_Main", "#F7EFE4", "#C97A57"),
        emission_strength=1.12,
    )
    mat_scr_side = make_mat(
        "Mat_Screen_Claude_Side", "#231A15", roughness=0.18,
        emit_image=make_screen_fallback_image("Fallback_CL_Side", "#F7EFE4", "#D98E5C"),
        emission_strength=1.12,
    )

    # Terracotta oval flat-woven rug under desk + chair (slight lift to avoid z-fighting)
    rug_pts = oval_points(1.25, 0.94, segs=56)
    add_extruded_poly("CL_OvalRug", rug_pts, 0.001, 0.010, mat_rug, col, parent=root,
                      location=(0.0, -0.26, 0.0), bevel_amt=0.004, bevel_segs=2)

    # Warm oiled walnut rounded desktop with mid-century chamfered underside
    top_pts = rounded_rect_points(1.70, 0.78, 0.10, segs=10)
    add_extruded_poly("CL_DeskTop", top_pts, 0.706, 0.740, mat_walnut, col, parent=root,
                      bevel_amt=0.006, bevel_segs=2, chamfer_bottom=0.016)

    # Apron frame under desktop
    add_box("CL_ApronFront", (1.30, 0.026, 0.056), mat_walnut, col, parent=root,
            location=(0.0, -0.26, 0.678), bevel_amt=0.004)
    add_box("CL_ApronRear", (1.30, 0.026, 0.056), mat_walnut, col, parent=root,
            location=(0.0, 0.26, 0.678), bevel_amt=0.004)
    add_box("CL_ApronL", (0.026, 0.52, 0.056), mat_walnut, col, parent=root,
            location=(-0.65, 0.0, 0.678), bevel_amt=0.004)
    add_box("CL_ApronR", (0.026, 0.52, 0.056), mat_walnut, col, parent=root,
            location=(0.65, 0.0, 0.678), bevel_amt=0.004)

    # Tapered angled walnut legs tipped with brushed brass ferrules (Z = 0.0)
    leg_coords = [
        ("FL", (-0.64, -0.26, 0.705), (-0.72, -0.32, 0.0)),
        ("FR", (0.64, -0.26, 0.705), (0.72, -0.32, 0.0)),
        ("RL", (-0.64, 0.26, 0.705), (-0.72, 0.32, 0.0)),
        ("RR", (0.64, 0.26, 0.705), (0.72, 0.32, 0.0)),
    ]
    for tag, p_top, p_bot in leg_coords:
        v_top = Vector(p_top)
        v_bot = Vector(p_bot)
        split = v_bot.lerp(v_top, 0.13)  # bottom ~9 cm brass ferrule
        add_tube_between(f"CL_LegWood_{tag}", split, v_top, 0.021, 0.032, mat_walnut, col, segs=20, parent=root)
        add_tube_between(f"CL_LegBrass_{tag}", v_bot, split, 0.019, 0.0215, mat_brass, col, segs=20, parent=root)

    # Dual flat 16:9 monitors on aged-bronze articulated arm
    build_dual_monitor_arm("CL_MonArm", mat_bronze, mat_brass, col, root,
                           clamp_xy=(0.0, 0.33), desk_top_z=0.74,
                           left_target=(-0.305, 0.21, 1.06), right_target=(0.305, 0.21, 1.06))
    build_monitor("Screen_Claude_Main", 0.58, 0.326, mat_bronze, mat_scr_main, col, root,
                  location=(-0.305, 0.21, 1.06), yaw_rad=0.12, curve_depth=0.0, trim_mat=mat_brass)
    build_monitor("Screen_Claude_Side", 0.58, 0.326, mat_bronze, mat_scr_side, col, root,
                  location=(0.305, 0.21, 1.06), yaw_rad=-0.12, curve_depth=0.0, trim_mat=mat_brass)

    # Iconic cream ceramic dome desk lamp on left corner
    lamp = make_empty("CL_DomeLamp", col, parent=root, location=(-0.62, 0.10, 0.740))
    add_cylinder("CL_LampBase", 0.072, 0.070, 0.014, mat_brass, col, segs=32,
                 parent=lamp, location=(0, 0, 0.007))
    add_cylinder("CL_LampStem", 0.0075, 0.0075, 0.28, mat_brass, col, segs=18,
                 parent=lamp, location=(0, 0, 0.15))
    # Hemispherical cream ceramic dome shade
    bm_dome = bmesh.new()
    bmesh.ops.create_uvsphere(bm_dome, u_segments=32, v_segments=16, radius=0.115)
    for v in list(bm_dome.verts):
        if v.co.z < -0.002:
            bm_dome.verts.remove(v)
    bmesh.ops.solidify(bm_dome, geom=list(bm_dome.faces), thickness=0.007)
    finish_mesh("CL_LampShade", bm_dome, mat_cream, col, smooth=True,
                parent=lamp, location=(0, 0, 0.265))
    # Finial knob + warm amber inner bulb
    add_cylinder("CL_LampFinial", 0.010, 0.008, 0.016, mat_brass, col, segs=16,
                 parent=lamp, location=(0, 0, 0.386))
    bm_bulb = bmesh.new()
    bmesh.ops.create_uvsphere(bm_bulb, u_segments=16, v_segments=10, radius=0.032)
    finish_mesh("CL_LampBulb", bm_bulb, mat_amber, col, smooth=True,
                parent=lamp, location=(0, 0, 0.275))

    # Warm oatmeal felt desk mat, cream/terracotta keyboard, cream mouse, speckled mug
    add_extruded_poly("CL_DeskMat", rounded_rect_points(0.76, 0.35, 0.016, segs=6),
                      0.740, 0.744, mat_taupe, col, parent=root, location=(0.0, -0.18, 0.0),
                      bevel_amt=0.0015)
    build_keyboard("CL", mat_cream, mat_cream, mat_terra, col, root,
                   location=(-0.05, -0.22, 0.744), mat_glow=None)
    build_mouse("CL", mat_cream, mat_brass, col, root, location=(0.24, -0.20, 0.744))
    build_mug("CL", mat_speckle, mat_terra, col, root, location=(0.48, -0.05, 0.740), style="base")

    # Small desk succulent in terracotta pot
    succ = make_empty("CL_Succulent", col, parent=root, location=(0.62, 0.14, 0.740))
    add_cylinder("CL_SuccPot", 0.034, 0.044, 0.068, mat_terra, col, segs=22,
                 parent=succ, location=(0, 0, 0.034))
    add_cylinder("CL_SuccRim", 0.046, 0.047, 0.012, mat_terra, col, segs=22,
                 parent=succ, location=(0, 0, 0.066))
    add_cylinder("CL_SuccSoil", 0.040, 0.040, 0.008, mat_soil, col, segs=18,
                 parent=succ, location=(0, 0, 0.064))
    # Layered rosette succulent petals
    bm_leaves = bmesh.new()
    for ring_i, (cnt, rad, tilt, sc) in enumerate([(5, 0.010, 0.35, 0.7), (8, 0.022, 0.75, 0.9), (10, 0.032, 1.12, 1.0)]):
        for li in range(cnt):
            ang = 2 * math.pi * li / cnt + ring_i * 0.4
            res = bmesh.ops.create_uvsphere(bm_leaves, u_segments=8, v_segments=6, radius=0.018 * sc)
            bmesh.ops.scale(bm_leaves, vec=(0.7, 1.45, 0.35), verts=res["verts"])
            rot = Euler((tilt, 0.0, ang)).to_matrix()
            bmesh.ops.rotate(bm_leaves, cent=(0, 0, 0), matrix=rot, verts=res["verts"])
            bmesh.ops.translate(bm_leaves, vec=(
                -math.sin(ang) * rad, math.cos(ang) * rad, 0.076 + (2 - ring_i) * 0.008
            ), verts=res["verts"])
    finish_mesh("CL_SuccLeaves", bm_leaves, mat_succulent, col, smooth=True, parent=succ)

    # Mid-century curved walnut & oatmeal-taupe chair (armless silhouette per claude_station.png)
    build_ergo_chair("CL", mat_walnut, mat_taupe, mat_taupe, mat_bronze, None,
                     col, root, location=(0.0, -0.66, 0.0), has_arms=False,
                     shell_back_mat=mat_walnut)

    return col, root


# ---------------------------------------------------------------------------
# Export & Reporting
# ---------------------------------------------------------------------------

def count_col_tris(col):
    tris = 0
    for obj in col.objects:
        if obj.type == "MESH":
            for p in obj.data.polygons:
                tris += max(1, len(p.vertices) - 2)
    return tris


def export_collection_glb(col, filename):
    os.makedirs(MODELS_OUT, exist_ok=True)
    out_path = os.path.join(MODELS_OUT, filename)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in col.objects:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_apply=False,
    )
    size_kb = os.path.getsize(out_path) / 1024.0
    print(f"[EXPORT] {filename}: {size_kb:.1f} KB | {count_col_tris(col):,} tris | {len(col.objects)} objs")


def main():
    clear_scene()
    ag_col, _ = build_antigravity_station()
    cx_col, _ = build_codex_station()
    cl_col, _ = build_claude_station()

    # Export each workstation independently centered at its OWN local origin (0,0,0)
    export_collection_glb(ag_col, "workstation_antigravity.glb")
    export_collection_glb(cx_col, "workstation_codex.glb")
    export_collection_glb(cl_col, "workstation_claude.glb")

    # Spread copies side by side in the saved .blend file for convenient human inspection
    ag_col.objects["Workstation_Antigravity"].location = (-2.6, 0.0, 0.0)
    cx_col.objects["Workstation_Codex"].location = (0.0, 0.0, 0.0)
    cl_col.objects["Workstation_Claude"].location = (2.6, 0.0, 0.0)

    os.makedirs(os.path.dirname(BLEND_OUT), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print(f"[SAVED] {BLEND_OUT}")


if __name__ == "__main__":
    main()
