"""Build stylized studio props matched to assets/concepts/office_props.png and export office_props.glb.

Includes:
- Glass-door server rack with stacked 1U/2U blades & glowing status LEDs (back-left)
- Potted Monstera Deliciosa plants in ribbed cream ceramic pots on oak cross-stands (back corners + side accent)
- Low slatted walnut/oak storage credenza with books, vase & mini succulent (back-right)
- Minimalist round lounge side tables with books & ceramic coffee mugs (side windows)
- Framed geometric wall artwork (right felt wall) & modular oak acoustic slat panel (left felt wall)

Coordinate contract:
- Blender Z-up exported with export_yup=True so props land at exact art_bible.md world positions in Godot/Three.js.

Run:
    blender --background --factory-startup --python blender/scripts/office_props.py
"""

import math
import os
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler


REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_GLB = os.path.join(REPO_ROOT, "assets", "models", "office_props.glb")
OUT_BLEND = os.path.join(REPO_ROOT, "blender", "blend", "office_props.blend")
TEX_DIR = os.path.join(REPO_ROOT, "blender", "blend", "textures")
os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
os.makedirs(TEX_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Color & Texture Helpers
# ---------------------------------------------------------------------------

def hex_to_linear_rgba(hex_str: str, alpha: float = 1.0):
    h = hex_str.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), alpha)


def srgb_bytes(hex_str: str):
    h = hex_str.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def create_server_blades_texture(name="Tex_Server_Blades", w=256, h=512):
    """Generates crisp stacked rack blade faces + cyan/emerald/amber LED status indicators."""
    path = os.path.join(TEX_DIR, f"{name}.png")
    img = bpy.data.images.new(name, width=w, height=h, alpha=False)
    emit_img = bpy.data.images.new(name + "_Emit", width=w, height=h, alpha=False)
    rng = random.Random(2026)

    c_dark = srgb_bytes("#1A1D21")
    c_blade = srgb_bytes("#2A2F36")
    c_vent = srgb_bytes("#121518")
    c_rail = srgb_bytes("#3F464F")
    c_cyan = srgb_bytes("#00D4FF")
    c_mint = srgb_bytes("#34E5A4")
    c_amber = srgb_bytes("#FFB969")

    pix = [0.0] * (w * h * 4)
    epix = [0.0] * (w * h * 4)
    num_units = 12
    uh = h / num_units

    # Precompute LEDs per blade unit
    leds = []
    for u in range(num_units):
        unit_leds = []
        if u in (0, 1):
            pass  # blank/PSU lower units
        else:
            for k in range(rng.randint(3, 6)):
                lx = int(w * (0.68 + k * 0.045))
                ly = int((u + 0.50) * uh)
                col = rng.choice([c_cyan, c_mint, c_mint, c_amber])
                unit_leds.append((lx, ly, col))
            # Left tiny power dot
            unit_leds.append((int(w * 0.08), int((u + 0.50) * uh), rng.choice([c_cyan, c_mint])))
        leds.append(unit_leds)

    for y in range(h):
        u = min(num_units - 1, int(y / uh))
        local_y = (y - u * uh) / uh
        for x in range(w):
            nx = x / w
            idx = (y * w + x) * 4
            if local_y < 0.09 or local_y > 0.91 or nx < 0.03 or nx > 0.97:
                r, g, b = c_dark
            elif nx < 0.05 or nx > 0.95:
                r, g, b = c_rail
            elif 0.14 < nx < 0.60 and 0.24 < local_y < 0.76 and ((x % 8) < 5):
                r, g, b = c_vent
            else:
                r, g, b = c_blade
            pix[idx], pix[idx + 1], pix[idx + 2], pix[idx + 3] = r, g, b, 1.0
            epix[idx], epix[idx + 1], epix[idx + 2], epix[idx + 3] = 0.0, 0.0, 0.0, 1.0

        for lx, ly, col in leds[u]:
            if abs(y - ly) <= 2:
                for dx in range(-2, 3):
                    xx = lx + dx
                    if 0 <= xx < w and dx * dx + (y - ly) ** 2 <= 6:
                        idx = (y * w + xx) * 4
                        pix[idx], pix[idx + 1], pix[idx + 2] = col
                        epix[idx], epix[idx + 1], epix[idx + 2] = col

    img.pixels.foreach_set(pix)
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    img.pack()

    epath = os.path.join(TEX_DIR, f"{name}_Emit.png")
    emit_img.pixels.foreach_set(epix)
    emit_img.filepath_raw = epath
    emit_img.file_format = "PNG"
    emit_img.save()
    emit_img.pack()
    return img, emit_img


def create_bauhaus_artwork_texture(name="Tex_Wall_Artwork", w=384, h=512):
    """Minimalist mid-century geometric studio print matching studio palette."""
    path = os.path.join(TEX_DIR, f"{name}.png")
    img = bpy.data.images.new(name, width=w, height=h, alpha=False)
    bg = srgb_bytes("#EFE9DE")
    terracotta = srgb_bytes("#C97A57")
    slate = srgb_bytes("#263038")
    emerald = srgb_bytes("#3B8C72")
    amber = srgb_bytes("#E6AE67")
    cobalt = srgb_bytes("#4285F4")

    pix = [0.0] * (w * h * 4)
    for y in range(h):
        ny = y / (h - 1)
        for x in range(w):
            nx = x / (w - 1)
            r, g, b = bg
            # Subtle inner mat margin
            if 0.08 < nx < 0.92 and 0.07 < ny < 0.93:
                # Tall terracotta arch on bottom-left
                dx, dy = (nx - 0.38) / 0.24, (ny - 0.44) / 0.24
                if (0.14 <= nx <= 0.62 and 0.14 <= ny <= 0.44) or (dx * dx + dy * dy <= 1.0 and ny >= 0.44):
                    r, g, b = terracotta
                # Deep slate horizontal pill bar
                if 0.34 <= nx <= 0.84 and 0.19 <= ny <= 0.27:
                    r, g, b = slate
                # Emerald quarter/circle top-right
                ex, ey = (nx - 0.68) / 0.19, (ny - 0.68) / 0.145
                if ex * ex + ey * ey <= 1.0:
                    r, g, b = emerald
                # Amber sun circle top-left
                ax, ay = (nx - 0.30) / 0.11, (ny - 0.77) / 0.082
                if ax * ax + ay * ay <= 1.0:
                    r, g, b = amber
                # Cobalt accent dot
                cx, cy = (nx - 0.74) / 0.055, (ny - 0.42) / 0.042
                if cx * cx + cy * cy <= 1.0:
                    r, g, b = cobalt
                # Crisp dark vertical accent line
                if abs(nx - 0.56) < 0.006 and 0.32 <= ny <= 0.85:
                    r, g, b = slate
            idx = (y * w + x) * 4
            pix[idx], pix[idx + 1], pix[idx + 2], pix[idx + 3] = r, g, b, 1.0

    img.pixels.foreach_set(pix)
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    img.pack()
    return img


# ---------------------------------------------------------------------------
# Material & Geometry Helpers
# ---------------------------------------------------------------------------

def make_mat(name, base_hex, metallic=0.0, roughness=0.5, alpha=1.0, ior=1.45,
             emission_hex=None, emission_strength=0.0, image=None, emission_image=None):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (80, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba(base_hex)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["IOR"].default_value = ior
    bsdf.inputs["Alpha"].default_value = alpha
    if alpha < 0.999:
        mat.blend_method = "BLEND"
        mat.shadow_method = "NONE"

    if image is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.location = (-220, 120)
        tex.image = image
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if emission_image is not None:
        tex_e = nt.nodes.new("ShaderNodeTexImage")
        tex_e.location = (-220, -160)
        tex_e.image = emission_image
        nt.links.new(tex_e.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    elif emission_hex and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = hex_to_linear_rgba(emission_hex)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def link_mesh_obj(name, bm, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False):
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    col.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def add_box(name, size, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, segs=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((size[0], size[1], size[2], 1.0)))
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=segs,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    return link_mesh_obj(name, bm, mat, col, parent, loc, rot, smooth=(bevel > 0 and segs >= 2))


def add_cyl(name, r1, r2, depth, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), segs=24):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=r1, radius2=r2, depth=depth)
    return link_mesh_obj(name, bm, mat, col, parent, loc, rot, smooth=True)


def add_front_quad(name, width, height, mat, col, parent=None, loc=(0, 0, 0)):
    """Upright quad facing Blender -Y (= Godot +Z) with clean [0,1] UVs."""
    bm = bmesh.new()
    hw, hh = width * 0.5, height * 0.5
    v0 = bm.verts.new((-hw, 0, -hh))
    v1 = bm.verts.new((hw, 0, -hh))
    v2 = bm.verts.new((hw, 0, hh))
    v3 = bm.verts.new((-hw, 0, hh))
    f = bm.faces.new([v0, v1, v2, v3])
    uv = bm.loops.layers.uv.new("UVMap")
    uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
    for loop, coord in zip(f.loops, uvs):
        loop[uv].uv = coord
    return link_mesh_obj(name, bm, mat, col, parent, loc)


def make_empty(name, loc, yaw_rad, col):
    e = bpy.data.objects.new(name, None)
    e.location = Vector(loc)
    e.rotation_euler = (0.0, 0.0, yaw_rad)
    col.objects.link(e)
    return e


# ---------------------------------------------------------------------------
# Prop Builders
# ---------------------------------------------------------------------------

def build_server_rack(name, loc, yaw, mats, col):
    root = make_empty(name, loc, yaw, col)
    w, d, h = 0.78, 0.72, 1.78
    foot_h = 0.055
    body_z = foot_h + h * 0.5

    # 4 rubber feet
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_cyl(f"{name}_Foot_{sx}_{sy}", 0.036, 0.032, foot_h, mats["black"], col, root,
                    loc=(sx * (w * 0.41), sy * (d * 0.40), foot_h * 0.5), segs=16)

    # Outer chassis walls (hollow front so blades sit inside behind glass)
    wall_t = 0.045
    add_box(f"{name}_Top", (w, d, wall_t), mats["chassis"], col, root, loc=(0, 0, foot_h + h - wall_t * 0.5), bevel=0.008)
    add_box(f"{name}_Bottom", (w, d, wall_t), mats["chassis"], col, root, loc=(0, 0, foot_h + wall_t * 0.5), bevel=0.008)
    add_box(f"{name}_Back", (w, wall_t, h - wall_t * 2), mats["chassis"], col, root, loc=(0, d * 0.5 - wall_t * 0.5, body_z), bevel=0.006)
    add_box(f"{name}_Side_L", (wall_t, d, h - wall_t * 2), mats["chassis"], col, root, loc=(-w * 0.5 + wall_t * 0.5, 0, body_z), bevel=0.006)
    add_box(f"{name}_Side_R", (wall_t, d, h - wall_t * 2), mats["chassis"], col, root, loc=(w * 0.5 - wall_t * 0.5, 0, body_z), bevel=0.006)

    # Recessed front interior stacked server blades plane w/ LED texture
    inner_w = w - wall_t * 2 - 0.02
    inner_h = h - wall_t * 2 - 0.04
    add_front_quad(
        f"{name}_Blades",
        width=inner_w,
        height=inner_h,
        mat=mats["server_blades"],
        col=col,
        parent=root,
        loc=(0.0, -d * 0.5 + 0.095, body_z),
    )

    # Framed tinted glass front door
    frame_t = 0.042
    frame_d = 0.032
    door_y = -d * 0.5 + frame_d * 0.5 - 0.004
    door_w = w - 0.02
    door_h = h - 0.02
    add_box(f"{name}_Door_Top", (door_w, frame_d, frame_t), mats["black"], col, root, loc=(0, door_y, foot_h + door_h - frame_t * 0.5), bevel=0.004)
    add_box(f"{name}_Door_Bot", (door_w, frame_d, frame_t), mats["black"], col, root, loc=(0, door_y, foot_h + frame_t * 0.5), bevel=0.004)
    add_box(f"{name}_Door_L", (frame_t, frame_d, door_h - frame_t * 2), mats["black"], col, root, loc=(-door_w * 0.5 + frame_t * 0.5, door_y, body_z), bevel=0.004)
    add_box(f"{name}_Door_R", (frame_t, frame_d, door_h - frame_t * 2), mats["black"], col, root, loc=(door_w * 0.5 - frame_t * 0.5, door_y, body_z), bevel=0.004)
    add_box(f"{name}_Door_Glass", (door_w - frame_t * 2, 0.010, door_h - frame_t * 2), mats["glass"], col, root, loc=(0, door_y, body_z))

    # Vertical handle on left edge of glass door
    add_box(f"{name}_Handle", (0.022, 0.034, 0.14), mats["gunmetal"], col, root,
            loc=(-door_w * 0.5 + frame_t * 0.55, door_y - 0.022, body_z - 0.08), bevel=0.004)

    return root


def create_monstera_leaf_bmesh(length=0.34, width=0.28):
    """Sculpted heart-shaped slightly cupped Monstera leaf with subtle fenestration notches."""
    bm = bmesh.new()
    # Outline points around half-leaf, mirrored cleanly for organic silhouette with side splits
    outline_r = [
        (0.00, 0.00),
        (0.11, -0.02),
        (0.24, 0.03),
        (0.38, 0.13),
        (0.45, 0.25),
        # Split notch 1
        (0.25, 0.30),
        (0.49, 0.37),
        (0.50, 0.52),
        # Split notch 2
        (0.27, 0.57),
        (0.44, 0.65),
        (0.35, 0.80),
        # Split notch 3
        (0.18, 0.83),
        (0.23, 0.90),
        (0.09, 0.98),
        (0.00, 1.00),
    ]
    pts = []
    for x, y in outline_r:
        pts.append((x * width, y * length))
    for x, y in reversed(outline_r[1:-1]):
        pts.append((-x * width, y * length))

    def z_curve(x, y):
        ny = y / length
        nx = abs(x) / max(0.001, width * 0.5)
        # Gentle arch downward along length + slight V-cup along midrib
        return math.sin(ny * math.pi * 0.85) * 0.055 - (ny * ny) * 0.075 + nx * 0.018

    center_v = bm.verts.new((0.0, length * 0.42, z_curve(0.0, length * 0.42)))
    ring = [bm.verts.new((x, y, z_curve(x, y))) for x, y in pts]
    n = len(ring)
    for i in range(n):
        bm.faces.new([center_v, ring[i], ring[(i + 1) % n]])

    # Slight solid thickness via solidify so both top & underside render cleanly in Cycles/Godot/Three.js
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.006)
    bm.normal_update()
    return bm


def build_potted_monstera(name, loc, scale, yaw, mats, col, seed=1):
    root = make_empty(name, loc, yaw, col)
    root.scale = (scale, scale, scale)
    rng = random.Random(seed)

    # 1. Warm oiled oak 4-leg cross-stand (matches office_props.png)
    leg_h = 0.23
    leg_r = 0.016
    cross_r = 0.165
    for ang in (math.pi * 0.25, math.pi * 0.75, math.pi * 1.25, math.pi * 1.75):
        lx = math.cos(ang) * cross_r
        ly = math.sin(ang) * cross_r
        add_cyl(f"{name}_StandLeg_{int(math.degrees(ang))}", leg_r, leg_r, leg_h,
                mats["oak_stand"], col, root, loc=(lx, ly, leg_h * 0.5), segs=12)
    # Crossbars holding pot bottom
    add_box(f"{name}_CrossA", (cross_r * 2.0, 0.026, 0.028), mats["oak_stand"], col, root,
            loc=(0, 0, 0.115), rot=(0, 0, math.pi * 0.25), bevel=0.004)
    add_box(f"{name}_CrossB", (cross_r * 2.0, 0.026, 0.028), mats["oak_stand"], col, root,
            loc=(0, 0, 0.115), rot=(0, 0, -math.pi * 0.25), bevel=0.004)

    # 2. Ribbed cylindrical matte cream ceramic pot
    pot_z0 = 0.129
    pot_h = 0.34
    pot_r = 0.185
    bm_pot = bmesh.new()
    segs = 64
    rings = []
    profile = [
        (0.0, pot_r * 0.86),
        (0.03, pot_r * 0.96),
        (0.08, pot_r),
        (pot_h - 0.02, pot_r),
        (pot_h, pot_r * 0.97),
        (pot_h, pot_r * 0.88),
        (pot_h - 0.06, pot_r * 0.87),
    ]
    for z, r_base in profile:
        ring = []
        rib_amp = 0.0045 if (0.04 <= z <= pot_h - 0.015 and r_base > pot_r * 0.91) else 0.0
        for i in range(segs):
            a = (i / segs) * 2.0 * math.pi
            r = r_base + math.cos(a * 32) * rib_amp
            ring.append(bm_pot.verts.new((math.cos(a) * r, math.sin(a) * r, pot_z0 + z)))
        rings.append(ring)

    for ri in range(len(rings) - 1):
        for i in range(segs):
            j = (i + 1) % segs
            bm_pot.faces.new([rings[ri][i], rings[ri][j], rings[ri + 1][j], rings[ri + 1][i]])
    bm_pot.faces.new(list(reversed(rings[0])))
    bm_pot.faces.new(rings[-1])
    link_mesh_obj(f"{name}_Pot", bm_pot, mats["ceramic_ribbed"], col, root, smooth=True)

    # Soil disc
    add_cyl(f"{name}_Soil", pot_r * 0.87, pot_r * 0.87, 0.02, mats["soil"], col, root,
            loc=(0, 0, pot_z0 + pot_h - 0.045), segs=24)

    # 3. Arching stems & sculpted fenestrated Monstera leaves (11 lush leaves)
    soil_top = pot_z0 + pot_h - 0.04
    num_leaves = 11
    for li in range(num_leaves):
        tier = li / max(1, num_leaves - 1)
        az = li * 2.39996 + rng.uniform(-0.22, 0.22)  # golden angle phyllotaxis
        stem_h = 0.28 + tier * 0.42 + rng.uniform(-0.04, 0.05)
        spread = 0.14 + (1.0 - tier * 0.48) * 0.30 + rng.uniform(-0.03, 0.04)

        tip = Vector((math.cos(az) * spread, math.sin(az) * spread, soil_top + stem_h))
        base = Vector((math.cos(az) * 0.03, math.sin(az) * 0.03, soil_top))
        vec = tip - base
        mid = (base + tip) * 0.5
        rot_q = Vector((0, 0, 1)).rotation_difference(vec.normalized())
        add_cyl(f"{name}_Stem_{li}", 0.0085, 0.0055, vec.length, mats["stem"], col, root,
                loc=mid, rot=rot_q.to_euler(), segs=8)

        leaf_len = 0.28 + (1.0 - abs(tier - 0.5)) * 0.14 + rng.uniform(-0.03, 0.03)
        leaf_bm = create_monstera_leaf_bmesh(length=leaf_len, width=leaf_len * 0.86)
        pitch = math.radians(18.0 + (1.0 - tier) * 32.0 + rng.uniform(-8, 8))
        leaf_rot = Euler((-pitch, rng.uniform(-0.18, 0.18), az - math.pi * 0.5), "XYZ")
        link_mesh_obj(f"{name}_Leaf_{li}", leaf_bm, mats["leaf"], col, root,
                      loc=tip, rot=leaf_rot, smooth=True)
    return root


def build_credenza(name, loc, yaw, mats, col):
    """Sleek low walnut & oak-slatted storage credenza w/ minimalist decor."""
    root = make_empty(name, loc, yaw, col)
    w, d, h = 1.28, 0.40, 0.48
    leg_h = 0.24

    # 4 tapered black steel legs
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_cyl(f"{name}_Leg_{sx}_{sy}", 0.014, 0.020, leg_h, mats["black"], col, root,
                    loc=(sx * (w * 0.43), sy * (d * 0.34), leg_h * 0.5), segs=12)

    # Walnut main cabinet body
    cab_z = leg_h + h * 0.5
    add_box(f"{name}_Body", (w, d, h), mats["walnut"], col, root, loc=(0, 0, cab_z), bevel=0.010)
    # Recessed slatted oak front doors (vertical ribs across front face)
    door_y = -d * 0.5 - 0.008
    n_ribs = 24
    for i in range(n_ribs):
        rx = -w * 0.46 + (w * 0.92) * (i / (n_ribs - 1))
        add_box(f"{name}_DoorSlat_{i}", (0.024, 0.016, h - 0.05), mats["oak_stand"], col, root,
                loc=(rx, door_y, cab_z), bevel=0.003, segs=1)
    # Two slim brass pulls
    for sx in (-0.06, 0.06):
        add_box(f"{name}_Pull_{sx}", (0.014, 0.024, 0.09), mats["brass"], col, root,
                loc=(sx, door_y - 0.012, cab_z + 0.05), bevel=0.003)

    top_z = leg_h + h
    # Stack of 3 minimalist design books on left side
    book_specs = [
        (0.28, 0.21, 0.032, mats["terracotta"], 0.04),
        (0.25, 0.19, 0.026, mats["ceramic_ribbed"], -0.06),
        (0.22, 0.17, 0.022, mats["chassis"], 0.10),
    ]
    bz = top_z
    for bi, (bw, bd, bh, bm, brot) in enumerate(book_specs):
        add_box(f"{name}_Book_{bi}", (bw, bd, bh), bm, col, root,
                loc=(-0.34, 0.01, bz + bh * 0.5), rot=(0, 0, brot), bevel=0.003, segs=1)
        bz += bh

    # Sculptural cream ceramic vase on right side
    add_cyl(f"{name}_Vase_Base", 0.055, 0.078, 0.16, mats["ceramic_ribbed"], col, root,
            loc=(0.32, 0.0, top_z + 0.08), segs=24)
    add_cyl(f"{name}_Vase_Neck", 0.078, 0.034, 0.12, mats["ceramic_ribbed"], col, root,
            loc=(0.32, 0.0, top_z + 0.22), segs=24)
    # Subtle brass tabletop ring accent
    add_cyl(f"{name}_Tray", 0.10, 0.10, 0.012, mats["brass"], col, root,
            loc=(0.06, -0.04, top_z + 0.006), segs=24)
    return root


def build_coffee_mug(name, loc, body_mat, band_mat, col, parent=None):
    """Smooth ceramic mug matching office_props.png silhouette."""
    root = make_empty(name, loc, 0.35, col)
    if parent:
        root.parent = parent
    r, h = 0.040, 0.095
    add_cyl(f"{name}_Body", r * 0.94, r, h, body_mat, col, root, loc=(0, 0, h * 0.5), segs=24)
    add_cyl(f"{name}_Band", r * 1.015, r * 1.015, 0.016, band_mat, col, root, loc=(0, 0, h * 0.84), segs=24)
    add_cyl(f"{name}_Coffee", r * 0.86, r * 0.86, 0.006, mats_global["coffee"], col, root, loc=(0, 0, h - 0.012), segs=20)
    # Handle (curved torus half-ring approximated with small rotated cylinders/boxes)
    bm = bmesh.new()
    segs = 12
    for i in range(segs):
        a0 = -math.pi * 0.45 + math.pi * 0.90 * (i / segs)
        a1 = -math.pi * 0.45 + math.pi * 0.90 * ((i + 1) / segs)
        p0 = Vector((r + math.cos(a0) * 0.025, 0, h * 0.52 + math.sin(a0) * 0.028))
        p1 = Vector((r + math.cos(a1) * 0.025, 0, h * 0.52 + math.sin(a1) * 0.028))
        v = p1 - p0
        m = Matrix.Translation((p0 + p1) * 0.5) @ Vector((0, 0, 1)).rotation_difference(v.normalized()).to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.0058, radius2=0.0058, depth=v.length + 0.004, matrix=m)
    link_mesh_obj(f"{name}_Handle", bm, body_mat, col, root, smooth=True)
    return root


def build_side_table(name, loc, top_mat, mug_body, mug_band, mats, col, include_book=True):
    root = make_empty(name, loc, 0.0, col)
    h = 0.50
    top_r = 0.27
    add_cyl(f"{name}_Top", top_r, top_r, 0.032, top_mat, col, root, loc=(0, 0, h - 0.016), segs=32)
    # 3 slender splayed black steel legs
    for i in range(3):
        a = i * (2.0 * math.pi / 3.0) + 0.4
        top_p = Vector((math.cos(a) * 0.13, math.sin(a) * 0.13, h - 0.03))
        bot_p = Vector((math.cos(a) * 0.22, math.sin(a) * 0.22, 0.0))
        vec = top_p - bot_p
        rot_q = Vector((0, 0, 1)).rotation_difference(vec.normalized())
        add_cyl(f"{name}_Leg_{i}", 0.010, 0.013, vec.length, mats["black"], col, root,
                loc=(top_p + bot_p) * 0.5, rot=rot_q.to_euler(), segs=12)

    if include_book:
        add_box(f"{name}_Book", (0.20, 0.15, 0.024), mats["ceramic_ribbed"], col, root,
                loc=(-0.05, 0.03, h + 0.012), rot=(0, 0, 0.28), bevel=0.003, segs=1)
        build_coffee_mug(f"{name}_Mug", (0.09, -0.06, h), mug_body, mug_band, col, root)
    else:
        add_cyl(f"{name}_MiniPot", 0.065, 0.072, 0.11, mats["terracotta"], col, root,
                loc=(-0.06, 0.04, h + 0.055), segs=20)
        build_coffee_mug(f"{name}_Mug", (0.09, -0.07, h), mug_body, mug_band, col, root)
    return root


def build_wall_artwork(name, loc, mats, col):
    root = make_empty(name, loc, 0.0, col)
    w, h = 0.72, 0.96
    frame_t = 0.028
    frame_d = 0.040
    # Dark aluminum frame
    add_box(f"{name}_Top", (w + frame_t * 2, frame_d, frame_t), mats["black"], col, root, loc=(0, 0, h * 0.5 + frame_t * 0.5), bevel=0.003)
    add_box(f"{name}_Bot", (w + frame_t * 2, frame_d, frame_t), mats["black"], col, root, loc=(0, 0, -h * 0.5 - frame_t * 0.5), bevel=0.003)
    add_box(f"{name}_L", (frame_t, frame_d, h), mats["black"], col, root, loc=(-w * 0.5 - frame_t * 0.5, 0, 0), bevel=0.003)
    add_box(f"{name}_R", (frame_t, frame_d, h), mats["black"], col, root, loc=(w * 0.5 + frame_t * 0.5, 0, 0), bevel=0.003)
    add_box(f"{name}_Back", (w, 0.014, h), mats["chassis"], col, root, loc=(0, frame_d * 0.3, 0))
    add_front_quad(f"{name}_Print", w, h, mats["artwork"], col, root, loc=(0, -frame_d * 0.25, 0))
    return root


def build_acoustic_slat_panel(name, loc, mats, col):
    """Modular beveled oak acoustic slat panel matching office_props.png item 6."""
    root = make_empty(name, loc, 0.0, col)
    w, h = 0.68, 0.88
    add_box(f"{name}_FeltBack", (w, 0.022, h), mats["felt"], col, root, loc=(0, 0, 0))
    n = 11
    pitch = (w - 0.04) / (n - 1)
    start_x = -0.5 * (n - 1) * pitch
    for i in range(n):
        sx = start_x + i * pitch
        add_box(f"{name}_Slat_{i}", (0.036, 0.032, h - 0.01), mats["oak_stand"], col, root,
                loc=(sx, -0.024, 0), bevel=0.003, segs=1)
    return root


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

mats_global = {}


def build_office_props():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = bpy.data.collections.new("OfficeProps")
    bpy.context.scene.collection.children.link(col)

    tex_blades, tex_blades_emit = create_server_blades_texture()
    tex_art = create_bauhaus_artwork_texture()

    mats = {
        "chassis": make_mat("Mat_Prop_ServerChassis", "#26292E", metallic=0.75, roughness=0.38),
        "black": make_mat("Mat_Prop_BlackMetal", "#1E2023", metallic=0.85, roughness=0.34),
        "gunmetal": make_mat("Mat_Prop_Gunmetal", "#444B52", metallic=0.88, roughness=0.30),
        "brass": make_mat("Mat_Prop_Brass", "#C19E5F", metallic=0.95, roughness=0.26),
        "glass": make_mat("Mat_Prop_Glass", "#B8C8CA", metallic=0.0, roughness=0.05, alpha=0.09, ior=1.12),
        "server_blades": make_mat(
            "Mat_Prop_ServerBlades", "#FFFFFF", metallic=0.35, roughness=0.42,
            image=tex_blades, emission_image=tex_blades_emit, emission_strength=6.0,
        ),
        "ceramic_ribbed": make_mat("Mat_Prop_CeramicCream", "#E4DDD0", metallic=0.0, roughness=0.46),
        "ceramic_white": make_mat("Mat_Prop_CeramicWhite", "#F2F5F9", metallic=0.0, roughness=0.28),
        "ceramic_charcoal": make_mat("Mat_Prop_CeramicCharcoal", "#222629", metallic=0.05, roughness=0.48),
        "accent_cyan": make_mat("Mat_Prop_CyanBand", "#00D4FF", metallic=0.0, roughness=0.22),
        "accent_mint": make_mat("Mat_Prop_MintRim", "#34E5A4", metallic=0.0, roughness=0.28),
        "terracotta": make_mat("Mat_Prop_Terracotta", "#C97A57", metallic=0.0, roughness=0.78),
        "oak_stand": make_mat("Mat_Prop_OakStand", "#9B744E", metallic=0.0, roughness=0.52),
        "walnut": make_mat("Mat_Prop_Walnut", "#6F4B32", metallic=0.0, roughness=0.42),
        "leaf": make_mat("Mat_Prop_MonsteraLeaf", "#4C7244", metallic=0.0, roughness=0.34),
        "stem": make_mat("Mat_Prop_MonsteraStem", "#3D5E37", metallic=0.0, roughness=0.48),
        "soil": make_mat("Mat_Prop_Soil", "#3A2C23", metallic=0.0, roughness=0.95),
        "felt": make_mat("Mat_Prop_Felt", "#2E3033", metallic=0.0, roughness=0.95),
        "artwork": make_mat("Mat_Prop_WallArtwork", "#FFFFFF", metallic=0.0, roughness=0.55, image=tex_art),
        "coffee": make_mat("Mat_Prop_Coffee", "#2A1B14", metallic=0.0, roughness=0.14),
    }
    mats_global.update(mats)

    # Exact placements (Godot -> Blender: (gx, -gz, gy))
    # 1. Glass-door Server Rack: Godot (-3.82, 0.0, -3.88)
    build_server_rack("Prop_Server_Rack", (-3.82, 3.88, 0.0), 0.0, mats, col)

    # 2. Corner Potted Monstera Deliciosa Plants:
    #    Left:  Godot (-5.02, 0.0, -3.85)
    #    Right: Godot (+5.02, 0.0, -3.85)
    build_potted_monstera("Prop_Monstera_Left", (-5.02, 3.85, 0.0), 1.12, 0.45, mats, col, seed=11)
    build_potted_monstera("Prop_Monstera_Right", (4.86, 3.74, 0.0), 0.96, -0.75, mats, col, seed=29)
    # Compact accent monstera near right glass wall: Godot (+5.12, 0.0, +0.15)
    build_potted_monstera("Prop_Monstera_Side", (5.12, -0.15, 0.0), 0.68, 1.35, mats, col, seed=47)

    # 3. Low Modern Storage Credenza along back-right felt wall: Godot (+3.90, 0.0, -4.16)
    build_credenza("Prop_Credenza_Right", (3.90, 4.16, 0.0), 0.0, mats, col)

    # 4. Minimalist Lounge Side Tables w/ books & themed mugs
    build_side_table(
        "Prop_SideTable_Left",
        (-4.95, -1.85, 0.0),
        mats["oak_stand"],
        mats["ceramic_white"],
        mats["accent_cyan"],
        mats, col, include_book=True,
    )
    build_side_table(
        "Prop_SideTable_Right",
        (4.95, -1.65, 0.0),
        mats["walnut"],
        mats["ceramic_ribbed"],
        mats["terracotta"],
        mats, col, include_book=False,
    )

    # 5. Wall Artwork (centered over right credenza) & Modular Oak Acoustic Panel (left felt wall)
    build_wall_artwork("Prop_Wall_Artwork", (3.90, 4.41, 1.98), mats, col)
    build_acoustic_slat_panel("Prop_Acoustic_Panel_Left", (-4.92, 4.41, 2.22), mats, col)

    # Triangle summary
    total_tris = sum(
        sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
        for obj in col.objects if obj.type == "MESH"
    )
    print(f"[office_props] Built {len(col.objects)} objects, {total_tris} triangles.")

    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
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
    print(f"[office_props] Exported GLB: {OUT_GLB} ({os.path.getsize(OUT_GLB) / 1024:.1f} KB)")


if __name__ == "__main__":
    build_office_props()
