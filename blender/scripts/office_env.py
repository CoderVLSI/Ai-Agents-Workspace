"""Build the 12x10x3.4m AI Agents Studio environment in Blender 4.0+ and export office_env.glb.

Coordinate contract (per docs/art_bible.md):
- Blender authoring space: right-handed, +Z Up, +X Right, +Y Into Scene (toward back wall).
- glTF / Godot / Three.js world space (exported with export_yup=True):
    Blender (bx, by, bz) -> Godot (bx, bz, -by)
    Godot   (gx, gy, gz) -> Blender (gx, -gz, gy)
- Room floor top at Blender Z = 0.0 (Godot Y = 0.0), X in [-6, +6], Y in [-5, +5], ceiling at Z = 3.4.
- Central wall hub Screen_Wall_Hub centered at Godot (0.0, 1.85, -4.3) -> Blender (0.0, +4.3, 1.85),
  display face normal pointing Blender -Y (Godot +Z), upright planar UVs [0,1]x[0,1].

Run:
    blender --background --factory-startup --python blender/scripts/office_env.py
"""

import math
import os
import random
import bpy
import bmesh
from mathutils import Vector, Matrix


REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_GLB = os.path.join(REPO_ROOT, "assets", "models", "office_env.glb")
OUT_BLEND = os.path.join(REPO_ROOT, "blender", "blend", "office_env.blend")
TEX_DIR = os.path.join(REPO_ROOT, "blender", "blend", "textures")
os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
os.makedirs(TEX_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Color & Texture Helpers (pure Python — Blender's system Python lacks PIL/numpy)
# ---------------------------------------------------------------------------

def hex_to_linear_rgba(hex_str: str, alpha: float = 1.0):
    h = hex_str.lstrip("#")
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0

    def srgb_to_lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), alpha)


def srgb_hex_bytes(hex_str: str):
    h = hex_str.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def create_terrazzo_image(name="Tex_Terrazzo", size=512):
    """Generate a subtle light warm-gray speckled terrazzo texture and pack it."""
    path = os.path.join(TEX_DIR, f"{name}.png")
    img = bpy.data.images.new(name, width=size, height=size, alpha=False)
    rng = random.Random(42)
    base_r, base_g, base_b = srgb_hex_bytes("#C8C2B8")

    # Start with subtle smooth macro variation using coarse value grid
    grid = 16
    coarse = [[rng.uniform(-0.024, 0.024) for _ in range(grid)] for _ in range(grid)]

    pixels = [0.0] * (size * size * 4)
    for y in range(size):
        gy = (y / size) * grid
        y0 = int(gy) % grid
        y1 = (y0 + 1) % grid
        fy = gy - int(gy)
        for x in range(size):
            gx = (x / size) * grid
            x0 = int(gx) % grid
            x1 = (x0 + 1) % grid
            fx = gx - int(gx)
            v = (
                coarse[y0][x0] * (1 - fx) * (1 - fy)
                + coarse[y0][x1] * fx * (1 - fy)
                + coarse[y1][x0] * (1 - fx) * fy
                + coarse[y1][x1] * fx * fy
            )
            grain = rng.uniform(-0.015, 0.015)
            r = min(1.0, max(0.0, base_r + v + grain))
            g = min(1.0, max(0.0, base_g + v + grain))
            b = min(1.0, max(0.0, base_b + v + grain))
            idx = (y * size + x) * 4
            pixels[idx] = r
            pixels[idx + 1] = g
            pixels[idx + 2] = b
            pixels[idx + 3] = 1.0

    # Scatter subtle terrazzo aggregate chips
    chip_colors = [
        srgb_hex_bytes("#A39C90"),
        srgb_hex_bytes("#B3ACA0"),
        srgb_hex_bytes("#837C72"),
        srgb_hex_bytes("#E0DCD2"),
        srgb_hex_bytes("#9C8A76"),
    ]
    for _ in range(1800):
        cx = rng.randint(0, size - 1)
        cy = rng.randint(0, size - 1)
        rad = rng.randint(1, 3)
        cr, cg, cb = rng.choice(chip_colors)
        blend = rng.uniform(0.42, 0.80)
        for dy in range(-rad, rad + 1):
            yy = (cy + dy) % size
            for dx in range(-rad, rad + 1):
                if dx * dx + dy * dy <= rad * rad + 0.5:
                    xx = (cx + dx) % size
                    idx = (yy * size + xx) * 4
                    pixels[idx] = pixels[idx] * (1 - blend) + cr * blend
                    pixels[idx + 1] = pixels[idx + 1] * (1 - blend) + cg * blend
                    pixels[idx + 2] = pixels[idx + 2] * (1 - blend) + cb * blend

    img.pixels.foreach_set(pixels)
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    img.pack()
    return img


def create_oak_grain_image(name="Tex_Oak_Slat", w=256, h=512):
    """Generate a vertical warm natural oak wood grain texture."""
    path = os.path.join(TEX_DIR, f"{name}.png")
    img = bpy.data.images.new(name, width=w, height=h, alpha=False)
    rng = random.Random(101)
    br, bg, bb = srgb_hex_bytes("#B88B5A")
    streak_amp = [rng.uniform(-0.075, 0.065) for _ in range(w)]
    freq = [rng.uniform(0.015, 0.045) for _ in range(w)]
    phase = [rng.uniform(0, 6.28) for _ in range(w)]

    # Smooth streaks across x
    smooth_s = []
    for x in range(w):
        s = (streak_amp[(x - 2) % w] + streak_amp[(x - 1) % w] * 2 + streak_amp[x] * 3
             + streak_amp[(x + 1) % w] * 2 + streak_amp[(x + 2) % w]) / 9.0
        smooth_s.append(s)

    pixels = [0.0] * (w * h * 4)
    for y in range(h):
        yv = y / h
        for x in range(w):
            wave = math.sin(yv * 2.0 * math.pi * (2.0 + freq[x] * 40.0) + phase[x]) * 0.018
            fiber = math.sin((x + math.sin(yv * 6.28) * 2.5) * 0.95) * 0.016
            delta = smooth_s[x] + wave + fiber + rng.uniform(-0.008, 0.008)
            idx = (y * w + x) * 4
            pixels[idx] = min(1.0, max(0.0, br + delta))
            pixels[idx + 1] = min(1.0, max(0.0, bg + delta * 0.85))
            pixels[idx + 2] = min(1.0, max(0.0, bb + delta * 0.65))
            pixels[idx + 3] = 1.0

    img.pixels.foreach_set(pixels)
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    img.pack()
    return img


def create_rug_image(name="Tex_Studio_Rug", size=512):
    """Generate a subtle woven warm greige studio rug with a refined border frame."""
    path = os.path.join(TEX_DIR, f"{name}.png")
    img = bpy.data.images.new(name, width=size, height=size, alpha=False)
    rng = random.Random(77)
    base_r, base_g, base_b = srgb_hex_bytes("#C6BFA9")
    border_r, border_g, border_b = srgb_hex_bytes("#A39A8B")
    inner_r, inner_g, inner_b = srgb_hex_bytes("#CFC9BC")

    pixels = [0.0] * (size * size * 4)
    for y in range(size):
        ny = abs(y / (size - 1) - 0.5) * 2.0
        for x in range(size):
            nx = abs(x / (size - 1) - 0.5) * 2.0
            edge = max(nx, ny)
            weave = ((x % 4 < 2) ^ (y % 4 < 2)) * 0.020 - 0.010
            noise = rng.uniform(-0.014, 0.014)
            if edge > 0.90:
                r, g, b = border_r, border_g, border_b
            elif 0.84 < edge < 0.865:
                r, g, b = border_r * 0.97, border_g * 0.97, border_b * 0.97
            else:
                r, g, b = inner_r, inner_g, inner_b
            # Blend subtle warmth
            r = r * 0.88 + base_r * 0.12 + weave + noise
            g = g * 0.88 + base_g * 0.12 + weave + noise
            b = b * 0.88 + base_b * 0.12 + weave + noise
            idx = (y * size + x) * 4
            pixels[idx] = min(1.0, max(0.0, r))
            pixels[idx + 1] = min(1.0, max(0.0, g))
            pixels[idx + 2] = min(1.0, max(0.0, b))
            pixels[idx + 3] = 1.0

    img.pixels.foreach_set(pixels)
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    img.pack()
    return img


def create_hub_led_gradient_image(name="Tex_Hub_LED_Grad", w=512, h=16):
    """Gradient light bar matching office_props.png: Cyan -> Emerald -> Amber."""
    path = os.path.join(TEX_DIR, f"{name}.png")
    img = bpy.data.images.new(name, width=w, height=h, alpha=False)
    c0 = srgb_hex_bytes("#00D4FF")  # Antigravity Cyan
    c1 = srgb_hex_bytes("#34E5A4")  # Codex Emerald
    c2 = srgb_hex_bytes("#FFB969")  # Claude Amber

    pixels = [0.0] * (w * h * 4)
    for x in range(w):
        t = x / (w - 1)
        if t < 0.5:
            u = t / 0.5
            r = c0[0] * (1 - u) + c1[0] * u
            g = c0[1] * (1 - u) + c1[1] * u
            b = c0[2] * (1 - u) + c1[2] * u
        else:
            u = (t - 0.5) / 0.5
            r = c1[0] * (1 - u) + c2[0] * u
            g = c1[1] * (1 - u) + c2[1] * u
            b = c1[2] * (1 - u) + c2[2] * u
        for y in range(h):
            idx = (y * w + x) * 4
            pixels[idx] = r
            pixels[idx + 1] = g
            pixels[idx + 2] = b
            pixels[idx + 3] = 1.0

    img.pixels.foreach_set(pixels)
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    img.pack()
    return img


def create_hub_placeholder_image(name="Tex_Hub_Placeholder", w=640, h=256):
    """Clean deep-slate architectural UI placeholder for standalone office_env.glb."""
    path = os.path.join(TEX_DIR, f"{name}.png")
    img = bpy.data.images.new(name, width=w, height=h, alpha=False)
    bg = srgb_hex_bytes("#131A22")
    card = srgb_hex_bytes("#1A2430")
    border = srgb_hex_bytes("#2B3B4D")
    cyan = srgb_hex_bytes("#00D4FF")
    mint = srgb_hex_bytes("#34E5A4")
    amber = srgb_hex_bytes("#FFB969")

    # 6 modular cards matching office_overview.png
    cards = [
        (0.03, 0.53, 0.28, 0.92, cyan),
        (0.31, 0.53, 0.69, 0.92, mint),
        (0.72, 0.53, 0.97, 0.92, amber),
        (0.03, 0.08, 0.28, 0.47, cyan),
        (0.31, 0.08, 0.69, 0.47, mint),
        (0.72, 0.08, 0.97, 0.47, amber),
    ]

    pixels = [0.0] * (w * h * 4)
    for y in range(h):
        ny = y / h
        for x in range(w):
            nx = x / w
            r, g, b = bg
            for x0, y0, x1, y1, ac in cards:
                if x0 <= nx <= x1 and y0 <= ny <= y1:
                    if nx - x0 < 0.004 or x1 - nx < 0.004 or ny - y0 < 0.008 or y1 - ny < 0.008:
                        r, g, b = border
                    elif y1 - ny < 0.028 and nx - x0 < (x1 - x0) * 0.45:
                        r, g, b = ac
                    else:
                        r, g, b = card
                    break
            idx = (y * w + x) * 4
            pixels[idx] = r
            pixels[idx + 1] = g
            pixels[idx + 2] = b
            pixels[idx + 3] = 1.0

    img.pixels.foreach_set(pixels)
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    img.pack()
    return img


# ---------------------------------------------------------------------------
# Material Builders (Blender 4.0 Principled BSDF)
# ---------------------------------------------------------------------------

def make_pbr_mat(
    name: str,
    base_hex: str,
    metallic: float = 0.0,
    roughness: float = 0.5,
    emission_hex: str = None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
    ior: float = 1.45,
    image=None,
    emission_image=None,
    uv_scale=(1.0, 1.0),
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (100, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba(base_hex, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["IOR"].default_value = ior
    bsdf.inputs["Alpha"].default_value = alpha

    if alpha < 0.999:
        mat.blend_method = "BLEND"
        mat.shadow_method = "NONE"

    if image is not None:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        tex_coord.location = (-600, 0)
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.location = (-400, 0)
        mapping.inputs["Scale"].default_value = (uv_scale[0], uv_scale[1], 1.0)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.location = (-180, 120)
        tex.image = image
        nt.links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])
        nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if emission_image == "SAME":
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = emission_strength

    if emission_image is not None and emission_image != "SAME":
        tex_e = nt.nodes.new("ShaderNodeTexImage")
        tex_e.location = (-180, -180)
        tex_e.image = emission_image
        nt.links.new(tex_e.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    elif emission_hex and emission_strength > 0.0 and emission_image is None:
        bsdf.inputs["Emission Color"].default_value = hex_to_linear_rgba(emission_hex, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    return mat


# ---------------------------------------------------------------------------
# Geometry Helpers
# ---------------------------------------------------------------------------

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name="OfficeEnv"):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def add_box(name, center, size, mat, collection, bevel_width=0.0, bevel_segments=2, uv_box=True):
    """Create an axis-aligned box with optional bevel and box-projected UVs."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((size[0], size[1], size[2], 1.0)))
    if bevel_width > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel_width,
            segments=bevel_segments,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
    bm.normal_update()

    if uv_box:
        uv_layer = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if az >= ax and az >= ay:
                    loop[uv_layer].uv = (co.x * 0.5 + 0.5, co.y * 0.5 + 0.5)
                elif ax >= ay:
                    loop[uv_layer].uv = (co.y * 0.5 + 0.5, co.z * 0.5 + 0.5)
                else:
                    loop[uv_layer].uv = (co.x * 0.5 + 0.5, co.z * 0.5 + 0.5)

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center)
    obj.data.materials.append(mat)
    collection.objects.link(obj)
    return obj


def add_rounded_rect_plate(name, center, width, depth, thickness, corner_r, mat, collection, segs=8):
    """Horizontal rounded-rectangle plate (used for cozy studio rug)."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    hw = width / 2.0 - corner_r
    hd = depth / 2.0 - corner_r
    corners = [
        (hw, hd, 0.0),
        (-hw, hd, math.pi * 0.5),
        (-hw, -hd, math.pi),
        (hw, -hd, math.pi * 1.5),
    ]
    pts = []
    for cx, cy, start_a in corners:
        for i in range(segs + 1):
            a = start_a + (math.pi * 0.5) * (i / segs)
            pts.append((cx + math.cos(a) * corner_r, cy + math.sin(a) * corner_r))

    top_verts = [bm.verts.new((x, y, thickness * 0.5)) for x, y in pts]
    bot_verts = [bm.verts.new((x, y, -thickness * 0.5)) for x, y in pts]
    bm.faces.new(top_verts)
    bm.faces.new(list(reversed(bot_verts)))
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([bot_verts[i], bot_verts[j], top_verts[j], top_verts[i]])

    # Slight top edge bevel for soft rug lip
    top_edges = [e for e in bm.edges if all(v.co.z > 0 for v in e.verts)]
    bmesh.ops.bevel(bm, geom=top_edges, offset=min(thickness * 0.45, 0.006), segments=2,
                    profile=0.5, affect="EDGES", clamp_overlap=True)
    bm.normal_update()

    uv_layer = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            u = (co.x + width * 0.5) / width
            v = (co.y + depth * 0.5) / depth
            loop[uv_layer].uv = (min(1.0, max(0.0, u)), min(1.0, max(0.0, v)))

    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center)
    obj.data.materials.append(mat)
    collection.objects.link(obj)
    return obj


def add_cylinder(name, center, radius, depth, mat, collection, segments=24, rot=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=depth,
    )
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center)
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    collection.objects.link(obj)
    return obj


def add_screen_quad(name, center, width, height, mat, collection):
    """Exact upright planar display quad facing Blender -Y (= Godot +Z) with clean [0,1] UVs.

    Viewer stands at Blender Y < center.y looking toward +Y:
      Left  (-X) -> u = 0.0, Right (+X) -> u = 1.0
      Bottom(-Z) -> v = 0.0, Top   (+Z) -> v = 1.0
    Normal = (0, -1, 0) in Blender -> (0, 0, +1) in Godot/Three.js.
    """
    mesh = bpy.data.meshes.new(name)
    hw = width * 0.5
    hh = height * 0.5
    verts = [
        (-hw, 0.0, -hh),  # bottom-left
        (hw, 0.0, -hh),   # bottom-right
        (hw, 0.0, hh),    # top-right
        (-hw, 0.0, hh),   # top-left
    ]
    faces = [(0, 1, 2, 3)]
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    uv_layer = mesh.uv_layers.new(name="UVMap")
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop_idx, uv in enumerate(uvs):
        uv_layer.data[loop_idx].uv = uv

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center)
    obj.data.materials.append(mat)
    collection.objects.link(obj)
    return obj


def build_rounded_bezel_frame(name, center, inner_w, inner_h, border, depth, mat, collection):
    """Four-bar crisp dark anodized bezel frame surrounding Screen_Wall_Hub."""
    bm = bmesh.new()
    outer_w = inner_w + border * 2.0
    outer_h = inner_h + border * 2.0

    bars = [
        # (cx, cy, cz, sx, sy, sz)
        (0.0, 0.0, (inner_h + border) * 0.5, outer_w, depth, border),       # top
        (0.0, 0.0, -(inner_h + border) * 0.5, outer_w, depth, border),      # bottom
        (-(inner_w + border) * 0.5, 0.0, 0.0, border, depth, inner_h),      # left
        ((inner_w + border) * 0.5, 0.0, 0.0, border, depth, inner_h),       # right
        (0.0, depth * 0.30, 0.0, outer_w - 0.01, depth * 0.40, outer_h - 0.01),  # solid back plate
    ]
    for cx, cy, cz, sx, sy, sz in bars:
        m = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=m)

    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.008, segments=2, profile=0.5,
                    affect="EDGES", clamp_overlap=True)
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center)
    obj.data.materials.append(mat)
    collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# Main Office Environment Builder
# ---------------------------------------------------------------------------

def build_office_env():
    clear_scene()
    col = get_or_create_collection("OfficeEnv")

    # Procedural textures
    tex_terrazzo = create_terrazzo_image()
    tex_oak = create_oak_grain_image()
    tex_rug = create_rug_image()
    tex_hub_grad = create_hub_led_gradient_image()
    tex_hub_ui = create_hub_placeholder_image()

    # Materials from docs/art_bible.md
    mat_floor = make_pbr_mat(
        "Mat_Floor_Terrazzo", "#C8C2B8", metallic=0.0, roughness=0.42,
        image=tex_terrazzo, uv_scale=(4.0, 3.3),
    )
    mat_slab_edge = make_pbr_mat("Mat_Floor_Edge", "#AFA99F", metallic=0.0, roughness=0.62)
    mat_plaster = make_pbr_mat("Mat_Plaster_White", "#ECEAE5", metallic=0.0, roughness=0.84)
    mat_felt = make_pbr_mat("Mat_Wall_Felt", "#2A2C2F", metallic=0.0, roughness=0.97)
    mat_felt.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.06
    mat_oak = make_pbr_mat(
        "Mat_Wood_OakSlat", "#B28453", metallic=0.0, roughness=0.58,
        image=tex_oak, uv_scale=(1.0, 1.0),
    )
    mat_black_metal = make_pbr_mat("Mat_Metal_BlackAnod", "#1E2023", metallic=0.85, roughness=0.34)
    mat_hub_bezel = make_pbr_mat("Mat_Hub_Bezel", "#23262B", metallic=0.82, roughness=0.32)
    mat_glass = make_pbr_mat(
        "Mat_Glass_Partition", "#C9D6D8", metallic=0.0, roughness=0.06,
        alpha=0.14, ior=1.22,
    )
    mat_cove = make_pbr_mat(
        "Mat_Emit_Cove", "#FFE4B5", metallic=0.0, roughness=0.20,
        emission_hex="#FFE2AC", emission_strength=4.8,
    )
    mat_downlight = make_pbr_mat(
        "Mat_Emit_Downlight", "#FFE9C2", metallic=0.0, roughness=0.15,
        emission_hex="#FFE9C2", emission_strength=4.2,
    )
    mat_hub_led = make_pbr_mat(
        "Mat_Hub_Bottom_LED", "#FFFFFF", metallic=0.0, roughness=0.15,
        image=tex_hub_grad, emission_image="SAME", emission_strength=2.6,
    )
    mat_screen_hub = make_pbr_mat(
        "Mat_Screen_Wall_Hub", "#131A22", metallic=0.0, roughness=0.18,
        image=tex_hub_ui, emission_image="SAME", emission_strength=1.15,
    )
    mat_rug = make_pbr_mat(
        "Mat_Rug_Center", "#C6BFA9", metallic=0.0, roughness=0.92,
        image=tex_rug, uv_scale=(1.0, 1.0),
    )

    # 1. Floor Slab (12m x 10m, top surface exactly Z = 0.0, cutaway thickness 0.28m)
    slab_h = 0.28
    floor_obj = add_box("Floor_Slab", (0.0, 0.0, -slab_h * 0.5), (12.0, 10.0, slab_h),
                        mat_slab_edge, col, bevel_width=0.008, bevel_segments=2, uv_box=False)
    floor_obj.data.materials.append(mat_floor)
    # Assign terrazzo material + world-scaled UVs to the top face only
    uv_layer = floor_obj.data.uv_layers.new(name="UVMap")
    for poly in floor_obj.data.polygons:
        if poly.normal.z > 0.9:
            poly.material_index = 1
        else:
            poly.material_index = 0
        for li in poly.loop_indices:
            vi = floor_obj.data.loops[li].vertex_index
            co = floor_obj.data.vertices[vi].co
            uv_layer.data[li].uv = ((co.x + 6.0) / 12.0, (co.y + 5.0) / 10.0)

    # 2. Subtle Center Studio Rug (under Codex desk zone; clear of Antigravity & Claude oval rug)
    add_rounded_rect_plate(
        "Rug_Center_Studio",
        center=(0.0, 1.25, 0.0055),  # Godot (0.0, 0.0055, -1.25)
        width=3.55,
        depth=2.55,
        thickness=0.011,
        corner_r=0.22,
        mat=mat_rug,
        collection=col,
        segs=8,
    )

    # 3. Back Wall Structure (outer plaster shell + charcoal acoustic felt backing)
    # Back outer wall: Y in [+4.55, +5.00], X in [-6.0, +6.0], Z in [0.0, 3.40]
    add_box("Wall_Back_Shell", (0.0, 4.775, 1.70), (12.0, 0.45, 3.40), mat_plaster, col)
    # Charcoal acoustic felt inner layer spanning full back wall (Y in [+4.44, +4.55])
    add_box("Wall_Back_Felt", (0.0, 4.495, 1.54), (11.20, 0.11, 3.08), mat_felt, col)
    # Recessed dark baseboard along back wall bottom
    add_box("Wall_Back_Baseboard", (0.0, 4.405, 0.025), (11.20, 0.07, 0.05), mat_black_metal, col)

    # 4. Vertical Oak Wood-Slat Accent Wall (centered, ~6.8m wide matching office_overview.png)
    slat_bm = bmesh.new()
    slat_w = 0.054
    slat_d = 0.068
    slat_h = 3.03
    pitch = 0.094
    x_min, x_max = -3.38, 3.38
    n_slats = int((x_max - x_min) / pitch) + 1
    start_x = -0.5 * (n_slats - 1) * pitch
    slat_y = 4.44 - slat_d * 0.5  # front face at Y = 4.372

    for i in range(n_slats):
        sx = start_x + i * pitch
        mat_t = Matrix.Translation((sx, slat_y, 0.05 + slat_h * 0.5)) @ Matrix.Diagonal((slat_w, slat_d, slat_h, 1.0))
        bmesh.ops.create_cube(slat_bm, size=1.0, matrix=mat_t)

    bmesh.ops.bevel(slat_bm, geom=list(slat_bm.edges), offset=0.004, segments=1,
                    profile=0.5, affect="EDGES", clamp_overlap=True)
    slat_bm.normal_update()
    slat_uv = slat_bm.loops.layers.uv.new("UVMap")
    rng = random.Random(12)
    # Shift U slightly per slat region so adjacent slats feel distinct
    for f in slat_bm.faces:
        cx = f.calc_center_median().x
        u_off = ((int(round((cx - start_x) / pitch)) * 37) % 100) / 100.0
        n = f.normal
        for loop in f.loops:
            co = loop.vert.co
            if abs(n.y) > 0.5:
                loop[slat_uv].uv = (co.x * 0.7 + u_off, co.z * 0.34)
            else:
                loop[slat_uv].uv = (co.y * 0.9 + u_off, co.z * 0.34)
    slat_mesh = bpy.data.meshes.new("Wall_Oak_Slats")
    slat_bm.to_mesh(slat_mesh)
    slat_bm.free()
    slat_obj = bpy.data.objects.new("Wall_Oak_Slats", slat_mesh)
    slat_obj.data.materials.append(mat_oak)
    col.objects.link(slat_obj)

    # 5. Central Wall Hub Frame + EXACT `Screen_Wall_Hub` (Godot (0, 1.85, -4.3) -> Blender (0, +4.30, 1.85))
    hub_y = 4.30
    hub_z = 1.85
    screen_w = 2.80
    screen_h = 1.12  # exact 2.5:1 matching 1280x512 wall_hub.png
    bezel_border = 0.068
    bezel_depth = 0.088

    # Mount bezel flush against front of oak slats (Y = 4.372)
    build_rounded_bezel_frame(
        "Wall_Hub_Bezel",
        center=(0.0, hub_y + 0.032, hub_z),
        inner_w=screen_w,
        inner_h=screen_h,
        border=bezel_border,
        depth=bezel_depth,
        mat=mat_hub_bezel,
        collection=col,
    )
    # Recessed dark backing behind Screen_Wall_Hub
    add_box(
        "Wall_Hub_Backplate",
        center=(0.0, hub_y + 0.018, hub_z),
        size=(screen_w + 0.04, 0.02, screen_h + 0.04),
        mat=mat_black_metal,
        collection=col,
    )
    # Exact Screen_Wall_Hub planar display mesh (front facing Blender -Y = Godot +Z)
    add_screen_quad(
        "Screen_Wall_Hub",
        center=(0.0, hub_y - 0.002, hub_z),
        width=screen_w,
        height=screen_h,
        mat=mat_screen_hub,
        collection=col,
    )
    # Slim continuous glowing gradient LED bar along bottom lip of hub bezel (cyan -> emerald -> amber)
    led_bar = add_screen_quad(
        "Wall_Hub_LED_Bar",
        center=(0.0, hub_y - 0.013, hub_z - screen_h * 0.5 - bezel_border * 0.52),
        width=screen_w + bezel_border * 0.85,
        height=0.022,
        mat=mat_hub_led,
        collection=col,
    )

    # 6. Side Walls — Plaster White Architectural Pillars + Cutaway Glass Partitions w/ Black Mullions
    for side_label, sign in [("Left", -1.0), ("Right", 1.0)]:
        wall_x = sign * 5.80
        # Back corner white plaster pillar (stops cleanly before Wall_Back_Shell Y=4.55)
        add_box(f"Wall_{side_label}_Pillar_Back", (wall_x, 4.28, 1.70), (0.40, 0.54, 3.40), mat_plaster, col)
        # Upper plaster header above glass partition (spans strictly between front & back pillars!)
        y_front = -4.60 if sign < 0 else -4.40
        header_len = 4.01 - y_front
        header_cy = (4.01 + y_front) * 0.5
        add_box(f"Wall_{side_label}_Header", (wall_x, header_cy, 3.075), (0.40, header_len, 0.65), mat_plaster, col)
        # Front vertical corner pillar
        if sign < 0:
            add_box(f"Wall_{side_label}_Pillar_Front", (wall_x, -4.80, 1.70), (0.40, 0.40, 3.40), mat_plaster, col)
            glass_y0, glass_y1 = -4.60, 4.01
        else:
            add_box(f"Wall_{side_label}_Pillar_Front", (wall_x, -4.60, 1.70), (0.40, 0.40, 3.40), mat_plaster, col)
            glass_y0, glass_y1 = -4.40, 4.01

        # White inner reveal soffit / sill strip at bottom
        g_len = glass_y1 - glass_y0
        g_cy = (glass_y0 + glass_y1) * 0.5
        mull_x = sign * 5.76
        # Matte black aluminum curtain-wall frame (bottom sill, top rail, mid transom, 5 vertical mullions)
        add_box(f"GlassFrame_{side_label}_Bot", (mull_x, g_cy, 0.04), (0.11, g_len, 0.08), mat_black_metal, col)
        add_box(f"GlassFrame_{side_label}_Top", (mull_x, g_cy, 2.71), (0.11, g_len, 0.08), mat_black_metal, col)
        add_box(f"GlassFrame_{side_label}_Transom", (mull_x, g_cy, 1.92), (0.09, g_len, 0.055), mat_black_metal, col)

        num_bays = 4
        for bi in range(num_bays + 1):
            my = glass_y0 + g_len * (bi / num_bays)
            mw = 0.075 if 0 < bi < num_bays else 0.085
            add_box(f"GlassFrame_{side_label}_Mullion_{bi}", (mull_x, my, 1.375),
                    (0.10, mw, 2.68), mat_black_metal, col)

        # Low-iron tinted glass pane spanning full curtain opening
        add_box(f"GlassPane_{side_label}", (mull_x, g_cy, 1.375),
                (0.018, g_len - 0.06, 2.60), mat_glass, col, uv_box=False)

    # 7. Cutaway Ceiling Perimeter Soffits + Recessed Warm Cove Lighting Channel (zero coplanar overlaps!)
    # Back ceiling soffit tucked strictly between X in [-5.60, +5.60] and Y in [3.85, 4.55], top slightly recessed at 3.385
    add_box("Ceiling_Soffit_Back", (0.0, 4.20, 3.2325), (11.20, 0.70, 0.305), mat_plaster, col)
    add_box("Ceiling_CoveLip_Back", (0.0, 3.80, 3.08), (11.20, 0.14, 0.09), mat_plaster, col)
    add_box("Ceiling_CoveStrip_Back", (0.0, 3.84, 3.145), (10.70, 0.07, 0.032), mat_cove, col)

    # Side ceiling soffits tucked strictly inside side walls X=±5.60 and forward of back soffit Y=3.85
    for side_label, sign in [("Left", -1.0), ("Right", 1.0)]:
        y_end = -4.60 if sign < 0 else -4.40
        soff_len = 3.85 - y_end
        soff_cy = (3.85 + y_end) * 0.5
        add_box(f"Ceiling_Soffit_{side_label}", (sign * 5.20, soff_cy, 3.2325), (0.80, soff_len, 0.305), mat_plaster, col)
        lip_len = 3.80 - y_end
        lip_cy = (3.80 + y_end) * 0.5
        add_box(f"Ceiling_CoveLip_{side_label}", (sign * 4.74, lip_cy, 3.08), (0.14, lip_len, 0.09), mat_plaster, col)
        add_box(f"Ceiling_CoveStrip_{side_label}", (sign * 4.78, lip_cy, 3.145), (0.07, lip_len - 0.10, 0.032), mat_cove, col)

    # 8. Overhead Wall-Wash Recessed Downlights & Architectural Track Spotlights along Back & Side Soffits
    back_spot_xs = [-4.2, -1.65, 1.65, 4.2]
    for i, sx in enumerate(back_spot_xs):
        add_cylinder(f"Downlight_Trim_{i}", (sx, 4.10, 3.078), 0.068, 0.018, mat_black_metal, col, segments=20)
        add_cylinder(f"Downlight_Lens_{i}", (sx, 4.10, 3.072), 0.048, 0.010, mat_downlight, col, segments=20)

    # Sleek matte black ceiling track rails on back soffit + side soffits with directional cylindrical spot cans
    add_box("TrackRail_Back", (0.0, 3.96, 3.055), (8.20, 0.045, 0.038), mat_black_metal, col)
    track_cans_back = [
        (-3.2, 3.96, 0.15),
        (-1.0, 3.96, 0.0),
        (1.0, 3.96, 0.0),
        (3.2, 3.96, -0.15),
    ]
    for i, (cx, cy, yaw) in enumerate(track_cans_back):
        add_cylinder(f"TrackCan_Stem_{i}", (cx, cy, 3.005), 0.010, 0.08, mat_black_metal, col, segments=12)
        add_cylinder(
            f"TrackCan_Body_{i}",
            (cx, cy + 0.015, 2.945),
            0.036,
            0.115,
            mat_black_metal,
            col,
            segments=18,
            rot=(math.radians(-38.0), 0.0, yaw),
        )
        add_cylinder(
            f"TrackCan_Lens_{i}",
            (cx, cy + 0.052, 2.900),
            0.028,
            0.012,
            mat_downlight,
            col,
            segments=16,
            rot=(math.radians(-38.0), 0.0, yaw),
        )

    # Side subtle track rails + pendant accents tucked near left/right soffit inner face
    for side_label, sign in [("Left", -1.0), ("Right", 1.0)]:
        rx = sign * 4.92
        add_box(f"TrackRail_{side_label}", (rx, 0.80, 3.055), (0.045, 5.20, 0.038), mat_black_metal, col)
        for j, ty in enumerate([-0.90, 0.85, 2.50]):
            add_cylinder(f"TrackCan_{side_label}_Stem_{j}", (rx, ty, 3.005), 0.010, 0.08, mat_black_metal, col, segments=12)
            add_cylinder(
                f"TrackCan_{side_label}_Body_{j}",
                (rx - sign * 0.015, ty, 2.945),
                0.034,
                0.108,
                mat_black_metal,
                col,
                segments=18,
                rot=(0.0, sign * math.radians(32.0), 0.0),
            )
            add_cylinder(
                f"TrackCan_{side_label}_Lens_{j}",
                (rx - sign * 0.044, ty, 2.900),
                0.026,
                0.012,
                mat_downlight,
                col,
                segments=16,
                rot=(0.0, sign * math.radians(32.0), 0.0),
            )

    # Apply smooth normal angle on architectural curved cylinders only (already set)
    # Count triangles for log
    total_tris = 0
    for obj in col.objects:
        if obj.type == "MESH":
            total_tris += sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
    print(f"[office_env] Built {len(col.objects)} objects, {total_tris} triangles.")

    # Save .blend source file
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"[office_env] Saved blend: {OUT_BLEND}")

    # Export GLB with glTF +Y Up
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_lights=False,
        export_cameras=False,
    )
    print(f"[office_env] Exported GLB: {OUT_GLB} ({os.path.getsize(OUT_GLB) / 1024:.1f} KB)")


if __name__ == "__main__":
    build_office_env()
