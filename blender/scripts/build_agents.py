"""Build 3 distinct stylized AI agent avatar 3D models matching docs/art_bible.md
and assets/concepts/*_station.png, save blender/blend/agents.blend, and export
modular glTF/GLB files (+Y Up) into assets/models/:

  - agent_antigravity.glb  (pearl white / silver / cyan-violet prism visor & chest diamond)
  - agent_codex.glb        (obsidian / gunmetal / emerald terminal visor & hex chest emblem)
  - agent_claude.glb       (cream ceramic / terracotta / warm amber eyes & sunburst emblem)

Orientation & Coordinate Contract:
  - Blender authoring space: +Z Up, +X Right, +Y Forward (facing monitors!)
  - Exported with export_yup=True -> glTF/Godot/Three.js faces -Z (into desk monitors).
  - Origin (0, 0, 0) at floor center beneath hips (chair seat center):
      - Boot soles rest strictly at Z = 0.000
      - Seated hips/pelvis bottom rests at Z = 0.460 (matches chair seat top!)
      - Seated head crown reaches Z ~= 1.24 m
      - Hands hover forward around Y = +0.40 m, Z = 0.77 m (right above keyboard when placed
        at desk local glTF (0, 0, +0.66)!)

Rig / Animation Hierarchy (exact names for Godot agent_animator.gd & Three.js web_viewer):
  AgentRoot
    ├── Legs    (pivot at hip Z=0.52)
    └── Torso   (pivot at waist Z=0.56)
          ├── Head   (pivot at neck base Z=0.86)
          │     └── Visor  (curved faceplate + glowing eyes/terminal bar)
          ├── Arm_L  (pivot at left shoulder  (-0.175, 0.02, 0.83))
          └── Arm_R  (pivot at right shoulder (+0.175, 0.02, 0.83))

Run headless:
  blender --background --factory-startup --python blender/scripts/build_agents.py
"""

import math
import os
import bpy
import bmesh
from mathutils import Vector, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
BLEND_OUT = os.path.join(REPO_ROOT, "blender", "blend", "agents.blend")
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
    return (
        srgb_to_linear(int(h[0:2], 16) / 255.0),
        srgb_to_linear(int(h[2:4], 16) / 255.0),
        srgb_to_linear(int(h[4:6], 16) / 255.0),
        alpha,
    )


def make_mat(name, base_hex="#FFFFFF", metallic=0.0, roughness=0.4,
             emission_hex=None, emission_strength=0.0, alpha=1.0,
             coat=0.0, coat_roughness=0.12, ior=1.45):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = hex_rgba(base_hex, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = ior
    if "Coat Weight" in bsdf.inputs and coat > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if emission_hex is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = hex_rgba(emission_hex, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.blend_method = "BLEND"
    return mat


# ---------------------------------------------------------------------------
# Scene & Geometry Helpers
# ---------------------------------------------------------------------------

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_collection(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def make_empty(name, col, parent=None, location=(0, 0, 0), rotation=(0, 0, 0)):
    emp = bpy.data.objects.new(name, None)
    emp.location = location
    emp.rotation_euler = rotation
    col.objects.link(emp)
    if parent is not None:
        emp.parent = parent
    return emp


def finish_mesh(name, bm, mat, col, smooth=True, parent=None, location=(0, 0, 0),
                rotation=(0, 0, 0), scale=(1, 1, 1)):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    if mat is not None:
        mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    obj.scale = scale
    col.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def add_sphere(name, radius, mat, col, parent=None, location=(0, 0, 0),
               rotation=(0, 0, 0), scale=(1, 1, 1), u=28, v=18, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=radius)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    return finish_mesh(name, bm, mat, col, smooth=smooth, parent=parent,
                       location=location, rotation=rotation)


def add_capsule(name, radius, length, mat, col, parent=None, location=(0, 0, 0),
                rotation=(0, 0, 0), scale=(1, 1, 1), segs=22):
    """Smooth capsule aligned along local Z."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=14, radius=radius)
    half = max(0.0, length * 0.5)
    for v in bm.verts:
        if v.co.z > 0.0:
            v.co.z += half
        elif v.co.z < 0.0:
            v.co.z -= half
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    return finish_mesh(name, bm, mat, col, smooth=True, parent=parent,
                       location=location, rotation=rotation)


def add_cylinder(name, r1, r2, depth, mat, col, parent=None, location=(0, 0, 0),
                 rotation=(0, 0, 0), segs=24, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=r1, radius2=r2, depth=depth)
    return finish_mesh(name, bm, mat, col, smooth=smooth, parent=parent,
                       location=location, rotation=rotation)


def add_torus(name, major_r, minor_r, mat, col, parent=None, location=(0, 0, 0),
              rotation=(0, 0, 0), segs_maj=28, segs_min=10):
    bm = bmesh.new()
    rings = []
    for i in range(segs_maj):
        a = 2.0 * math.pi * i / segs_maj
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(segs_min):
            b = 2.0 * math.pi * j / segs_min
            cb, sb = math.cos(b), math.sin(b)
            r = major_r + minor_r * cb
            ring.append(bm.verts.new((r * ca, r * sa, minor_r * sb)))
        rings.append(ring)
    for i in range(segs_maj):
        inext = (i + 1) % segs_maj
        for j in range(segs_min):
            jnext = (j + 1) % segs_min
            bm.faces.new([rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]])
    return finish_mesh(name, bm, mat, col, smooth=True, parent=parent,
                       location=location, rotation=rotation)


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


def add_capsule_between(name, p0, p1, r, mat, col, parent=None, segs=20):
    v0 = Vector(p0)
    v1 = Vector(p1)
    diff = v1 - v0
    length = diff.length
    mid = (v0 + v1) * 0.5
    quat = Vector((0, 0, 1)).rotation_difference(diff.normalized())
    return add_capsule(name, r, length, mat, col, parent=parent,
                       location=mid, rotation=quat.to_euler(), segs=segs)


def add_cylinder_between(name, p0, p1, r0, r1, mat, col, parent=None, segs=20):
    v0 = Vector(p0)
    v1 = Vector(p1)
    diff = v1 - v0
    length = diff.length
    mid = (v0 + v1) * 0.5
    quat = Vector((0, 0, 1)).rotation_difference(diff.normalized())
    return add_cylinder(name, r0, r1, length, mat, col, parent=parent,
                        location=mid, rotation=quat.to_euler(), segs=segs)


def build_curved_visor_patch(name, rx, ry, rz, mat, col, parent,
                             theta_span=1.02, phi_span=0.58, segs_u=22, segs_v=14,
                             offset_out=0.004):
    """Curved ellipsoidal faceplate conforming smoothly to front (+Y) of robot head."""
    bm = bmesh.new()
    grid = []
    for iv in range(segs_v + 1):
        v = (iv / segs_v - 0.5) * 2.0
        phi = v * phi_span
        cp, sp = math.cos(phi), math.sin(phi)
        row = []
        for iu in range(segs_u + 1):
            u = (iu / segs_u - 0.5) * 2.0
            # Soft rounded rectangle corner pull-in
            corner_scale = 1.0 - 0.14 * (u * u * v * v)
            theta = u * theta_span * corner_scale
            st, ct = math.sin(theta), math.cos(theta)
            x = (rx + offset_out) * cp * st
            y = (ry + offset_out) * cp * ct
            z = (rz + offset_out) * sp
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for iv in range(segs_v):
        for iu in range(segs_u):
            bm.faces.new([grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]])
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.008)
    return finish_mesh(name, bm, mat, col, smooth=True, parent=parent)


def build_boot(prefix, side, mat_shell, mat_sole, mat_accent, col, parent, pos_xy,
               toe_y=0.075):
    """Chunky rounded robot sneaker-boot resting strictly with sole bottom at Z = 0.00."""
    bx, by = pos_xy
    # Sole bottom at Z = 0.000, top at Z = 0.026
    add_box(f"{prefix}_Sole_{side}", (0.104, 0.165, 0.026), mat_sole, col, parent=parent,
            location=(bx, by + 0.032, 0.013), bevel_amt=0.010, bevel_segs=2)
    # Rounded upper boot shell
    add_sphere(f"{prefix}_BootUpper_{side}", 1.0, mat_shell, col, parent=parent,
               location=(bx, by + 0.032, 0.056), scale=(0.050, 0.078, 0.044), u=20, v=12)
    # Ankle cuff ring
    add_cylinder(f"{prefix}_BootCuff_{side}", 0.044, 0.046, 0.024, mat_accent, col,
                 parent=parent, location=(bx, by, 0.095), segs=20)
    # Toe cap accent
    add_sphere(f"{prefix}_ToeCap_{side}", 1.0, mat_accent, col, parent=parent,
               location=(bx, by + toe_y, 0.038), scale=(0.040, 0.034, 0.022), u=16, v=10)


def build_hand(prefix, side, mat_shell, mat_joint, col, parent, local_pos):
    """Stylized rounded robot typing hand with gentle downward typing curl."""
    hand = make_empty(f"{prefix}_Hand_{side}", col, parent=parent, location=local_pos,
                      rotation=(math.radians(-18.0), 0.0, 0.0))
    add_box(f"{prefix}_Palm_{side}", (0.062, 0.062, 0.026), mat_shell, col, parent=hand,
            location=(0, 0.025, 0), bevel_amt=0.010)
    # 3 stylized rounded fingers angled slightly down toward keyboard
    for fi, fx in enumerate((-0.020, 0.0, 0.020)):
        add_capsule_between(f"{prefix}_Finger_{side}_{fi}",
                            (fx, 0.052, 0.002), (fx, 0.088, -0.014),
                            0.0085, mat_shell, col, parent=hand, segs=10)
    # Thumb tucked slightly inward
    tsign = 1.0 if side == "L" else -1.0
    add_capsule_between(f"{prefix}_Thumb_{side}",
                        (tsign * 0.030, 0.022, -0.002), (tsign * 0.044, 0.050, -0.012),
                        0.008, mat_joint, col, parent=hand, segs=10)
    return hand


# ---------------------------------------------------------------------------
# Modular Shared Chibi-Tech Robot Builder
# ---------------------------------------------------------------------------

def build_agent(agent_key, style):
    """Build one seated stylized AI agent avatar facing +Y (exports to glTF -Z).

    style dict keys:
      shell_mat, secondary_mat, joint_mat, visor_mat, sole_mat,
      ear_accent_mat, wrist_mat, knee_mat, waist_mat,
      head_scale, head_smooth, visor_callback, emblem_callback,
      ear_ring_emit_mat
    """
    col = make_collection(f"Agent_{agent_key}")
    root = make_empty(f"Agent_{agent_key}", col)

    sh = style["shell_mat"]
    sec = style["secondary_mat"]
    jt = style["joint_mat"]
    vs = style["visor_mat"]
    sole = style["sole_mat"]
    ear_acc = style["ear_accent_mat"]
    wrist_m = style["wrist_mat"]
    knee_m = style["knee_mat"]
    waist_m = style["waist_mat"]

    # ------------------------------------------------------------------
    # 1) Legs (pivot at hip center Z = 0.52; boot soles at Z = 0.00!)
    # ------------------------------------------------------------------
    legs = make_empty("Legs", col, parent=root, location=(0.0, 0.0, 0.52))
    # Pelvis block bottom at world Z = 0.460 (resting cleanly on chair seat!)
    add_sphere(f"{agent_key}_Pelvis", 1.0, sh, col, parent=legs,
               location=(0.0, 0.0, 0.015), scale=(0.132, 0.105, 0.075),
               u=26, v=16, smooth=style["head_smooth"])

    for side, sx in (("L", -0.095), ("R", 0.095)):
        # Coordinates relative to `Legs` pivot (world Z = 0.52)
        hip = (sx, 0.01, 0.0)
        knee = (sx * 1.04, 0.23, 0.0)
        ankle = (sx * 1.04, 0.24, -0.425)  # world Z = 0.095

        add_sphere(f"{agent_key}_HipJoint_{side}", 0.044, jt, col, parent=legs, location=hip)
        add_capsule_between(f"{agent_key}_Thigh_{side}", hip, knee, 0.048, sh, col, parent=legs)
        # Knee joint + distinct knee cap accent
        add_sphere(f"{agent_key}_KneeJoint_{side}", 0.044, jt, col, parent=legs, location=knee)
        add_sphere(f"{agent_key}_KneeCap_{side}", 0.036, knee_m, col, parent=legs,
                   location=(knee[0], knee[1] + 0.028, knee[2] + 0.005),
                   scale=(0.85, 0.65, 0.95), u=16, v=12)
        add_cylinder_between(f"{agent_key}_Shin_{side}", knee, ankle, 0.045, 0.040, sh, col, parent=legs)
        # Boot soles strictly at local Z = -0.520 -> world Z = 0.000!
        bx, by = knee[0], knee[1] + 0.01
        add_box(f"{agent_key}_Sole_{side}", (0.104, 0.165, 0.026), sole, col, parent=legs,
                location=(bx, by + 0.032, -0.520 + 0.013), bevel_amt=0.010, bevel_segs=2)
        add_sphere(f"{agent_key}_BootUpper_{side}", 1.0, sh, col, parent=legs,
                   location=(bx, by + 0.032, -0.520 + 0.056), scale=(0.050, 0.078, 0.044), u=20, v=12)
        add_cylinder(f"{agent_key}_BootCuff_{side}", 0.043, 0.045, 0.022, sec, col,
                     parent=legs, location=(bx, by, -0.520 + 0.095), segs=20)
        add_sphere(f"{agent_key}_ToeCap_{side}", 1.0, sec, col, parent=legs,
                   location=(bx, by + 0.075, -0.520 + 0.038), scale=(0.040, 0.034, 0.022), u=16, v=10)

    # ------------------------------------------------------------------
    # 2) Torso (pivot at waist Z = 0.56, subtle 6° forward engagement lean)
    # ------------------------------------------------------------------
    torso = make_empty("Torso", col, parent=root, location=(0.0, 0.0, 0.56),
                       rotation=(math.radians(-6.0), 0.0, 0.0))
    # Waist band / articulated abdomen ring
    add_cylinder(f"{agent_key}_Waist", 0.105, 0.118, 0.078, waist_m, col, parent=torso,
                 location=(0.0, 0.0, 0.038), segs=28)
    # Rounded chest torso shell
    add_sphere(f"{agent_key}_Chest", 1.0, sh, col, parent=torso,
               location=(0.0, 0.0, 0.175), scale=(0.155, 0.125, 0.135),
               u=30, v=20, smooth=style["head_smooth"])
    # Subtle rear backpack/spine detail so 3/4 rear camera looks super finished!
    add_box(f"{agent_key}_BackPack", (0.14, 0.046, 0.14), sec, col, parent=torso,
            location=(0.0, -0.115, 0.18), bevel_amt=0.016, bevel_segs=2)
    add_cylinder(f"{agent_key}_BackCore", 0.030, 0.030, 0.016, ear_acc, col, parent=torso,
                 location=(0.0, -0.136, 0.18), rotation=(math.pi * 0.5, 0, 0), segs=20)
    # Neck collar & articulated cylinder
    add_cylinder(f"{agent_key}_NeckCollar", 0.074, 0.068, 0.024, jt, col, parent=torso,
                 location=(0.0, 0.0, 0.285), segs=24)
    add_cylinder(f"{agent_key}_Neck", 0.046, 0.046, 0.055, jt, col, parent=torso,
                 location=(0.0, 0.0, 0.310), segs=20)

    # Chest emblem callback (unique prism / hex / sunburst per AI!)
    style["emblem_callback"](agent_key, col, torso)

    # ------------------------------------------------------------------
    # 3) Head (child of Torso; pivot at neck base local (0, 0, 0.30))
    # ------------------------------------------------------------------
    head = make_empty("Head", col, parent=torso, location=(0.0, 0.0, 0.30),
                      rotation=(math.radians(8.0), 0.0, 0.0))  # slight gaze down toward monitors
    hx, hy, hz = style["head_scale"]
    add_sphere(f"{agent_key}_HeadShell", 1.0, sh, col, parent=head,
               location=(0.0, 0.0, 0.165), scale=(hx, hy, hz),
               u=34, v=24, smooth=style["head_smooth"])

    # Side circular ear pods + glowing ring / accent disc
    for side, sx in (("L", -hx + 0.008), ("R", hx - 0.008)):
        sign = -1.0 if side == "L" else 1.0
        add_cylinder(f"{agent_key}_EarPod_{side}", 0.072, 0.068, 0.032, sec, col, parent=head,
                     location=(sx, 0.0, 0.162), rotation=(0, math.pi * 0.5, 0), segs=28)
        add_cylinder(f"{agent_key}_EarCap_{side}", 0.052, 0.052, 0.012, style["ear_cap_mat"],
                     col, parent=head, location=(sx + sign * 0.014, 0.0, 0.162),
                     rotation=(0, math.pi * 0.5, 0), segs=28)
        if style["ear_ring_mat"] is not None:
            add_torus(f"{agent_key}_EarRing_{side}", 0.058, 0.006, style["ear_ring_mat"], col,
                      parent=head, location=(sx + sign * 0.016, 0.0, 0.162),
                      rotation=(0, math.pi * 0.5, 0), segs_maj=28, segs_min=10)

    # ------------------------------------------------------------------
    # 4) Visor (child of Head — glossy curved faceplate + emissive eyes!)
    # ------------------------------------------------------------------
    visor = make_empty("Visor", col, parent=head, location=(0.0, 0.0, 0.165))
    # Subtle bezel rim framing the visor
    build_curved_visor_patch(f"{agent_key}_VisorRim", hx * 0.99, hy * 0.99, hz * 0.96,
                             sec, col, parent=visor, theta_span=1.06, phi_span=0.61,
                             offset_out=0.003)
    build_curved_visor_patch(f"{agent_key}_VisorGlass", hx, hy, hz,
                             vs, col, parent=visor, theta_span=0.98, phi_span=0.54,
                             offset_out=0.010)
    # Unique glowing eyes / terminal bar / smile arc per AI!
    style["visor_callback"](agent_key, col, visor, hx, hy, hz)

    # ------------------------------------------------------------------
    # 5) Arms (children of Torso; pivot at shoulder sockets!)
    #    Positioned in forward seated typing pose so hands hover cleanly
    #    above the keyboard keys when placed at desk local glTF (0,0,+0.66)!
    # ------------------------------------------------------------------
    for side, sx in (("L", -0.172), ("R", 0.172)):
        arm = make_empty(f"Arm_{side}", col, parent=torso, location=(sx, 0.015, 0.25))
        # Shoulder joint + styled cap
        add_sphere(f"{agent_key}_ShoulderJoint_{side}", 0.044, jt, col, parent=arm, location=(0, 0, 0))
        add_sphere(f"{agent_key}_ShoulderCap_{side}", 0.048, style["shoulder_cap_mat"], col, parent=arm,
                   location=(sx * 0.08, 0.0, 0.016), scale=(1.0, 1.0, 0.85), u=20, v=14)
        # Upper arm extending forward & slightly outward/down to elbow
        elbow = (sx * 0.22, 0.185, -0.068)
        add_capsule_between(f"{agent_key}_UpperArm_{side}", (0, 0, 0), elbow, 0.036, sh, col, parent=arm)
        add_sphere(f"{agent_key}_ElbowJoint_{side}", 0.033, jt, col, parent=arm, location=elbow)
        # Forearm reaching forward & slightly inward over keyboard!
        wrist = (-sx * 0.34, 0.365, -0.055)
        add_cylinder_between(f"{agent_key}_Forearm_{side}", elbow, wrist, 0.036, 0.030, sh, col, parent=arm)
        # Glowing/themed wrist cuff ring
        wdir = (Vector(wrist) - Vector(elbow)).normalized()
        wquat = Vector((0, 0, 1)).rotation_difference(wdir)
        add_torus(f"{agent_key}_WristRing_{side}", 0.033, 0.0055, wrist_m, col, parent=arm,
                  location=Vector(wrist) - wdir * 0.024, rotation=wquat.to_euler(),
                  segs_maj=22, segs_min=8)
        # Hand curled gently toward keyboard keys
        build_hand(agent_key, side, sh, jt, col, arm, local_pos=wrist)

    return col, root


# ---------------------------------------------------------------------------
# Unique Agent Emblems & Visor Expressions (Matched to Concept Sheets!)
# ---------------------------------------------------------------------------

def build_antigravity_agent():
    mat_white = make_mat("Mat_Agent_AG_White", "#F2F5F9", metallic=0.08, roughness=0.24, coat=0.35)
    mat_silver = make_mat("Mat_Agent_AG_Silver", "#BFC7D1", metallic=0.90, roughness=0.26)
    mat_visor = make_mat("Mat_Agent_AG_Visor", "#111622", metallic=0.05, roughness=0.05, coat=0.8)
    mat_cyan = make_mat("Mat_Agent_AG_Cyan", "#00D4FF", roughness=0.12,
                        emission_hex="#00D4FF", emission_strength=4.2)
    mat_violet = make_mat("Mat_Agent_AG_Violet", "#7C5CFF", roughness=0.12,
                          emission_hex="#7C5CFF", emission_strength=4.2)
    mat_blue = make_mat("Mat_Agent_AG_Blue", "#4285F4", roughness=0.15,
                        emission_hex="#4285F4", emission_strength=3.0)
    mat_sole = make_mat("Mat_Agent_AG_Sole", "#8F98A3", metallic=0.0, roughness=0.68)

    def visor_cb(k, col, visor, hx, hy, hz):
        # Two vertical rounded-pill glowing eyes shifting cyan -> violet
        add_capsule(f"{k}_Eye_L", 0.022, 0.036, mat_cyan, col, parent=visor,
                    location=(-0.056, hy + 0.011, 0.004), scale=(0.95, 0.45, 1.0))
        add_capsule(f"{k}_Eye_R", 0.022, 0.036, mat_violet, col, parent=visor,
                    location=(0.056, hy + 0.011, 0.004), scale=(0.95, 0.45, 1.0))

    def emblem_cb(k, col, torso):
        # Glowing faceted diamond-prism emblem on chest (cyan + violet crystal)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=0, radius=0.038)
        bmesh.ops.scale(bm, vec=(0.75, 0.35, 1.15), verts=bm.verts)
        finish_mesh(f"{k}_ChestPrism", bm, mat_blue, col, smooth=False,
                    parent=torso, location=(0.0, 0.122, 0.185))
        bm2 = bmesh.new()
        bmesh.ops.create_cone(bm2, cap_ends=True, segments=4, radius1=0.024, radius2=0.001, depth=0.036)
        finish_mesh(f"{k}_ChestPrismGlow", bm2, mat_cyan, col, smooth=False,
                    parent=torso, location=(0.0, 0.128, 0.200), rotation=(0, 0, math.pi * 0.25))

    return build_agent("Antigravity", {
        "shell_mat": mat_white,
        "secondary_mat": mat_silver,
        "joint_mat": mat_silver,
        "visor_mat": mat_visor,
        "sole_mat": mat_sole,
        "ear_accent_mat": mat_cyan,
        "ear_cap_mat": mat_silver,
        "ear_ring_mat": mat_cyan,
        "shoulder_cap_mat": mat_silver,
        "wrist_mat": mat_cyan,
        "knee_mat": mat_silver,
        "waist_mat": mat_silver,
        "head_scale": (0.215, 0.190, 0.182),
        "head_smooth": True,
        "visor_callback": visor_cb,
        "emblem_callback": emblem_cb,
    })


def build_codex_agent():
    mat_obs = make_mat("Mat_Agent_CX_Obsidian", "#222629", metallic=0.16, roughness=0.44, coat=0.15)
    mat_dark = make_mat("Mat_Agent_CX_Dark", "#16191C", metallic=0.75, roughness=0.34)
    mat_gun = make_mat("Mat_Agent_CX_Gunmetal", "#444B52", metallic=0.88, roughness=0.30)
    mat_visor = make_mat("Mat_Agent_CX_Visor", "#0B1110", metallic=0.08, roughness=0.05, coat=0.85)
    mat_mint = make_mat("Mat_Agent_CX_Mint", "#34E5A4", roughness=0.12,
                        emission_hex="#34E5A4", emission_strength=4.2)
    mat_em = make_mat("Mat_Agent_CX_Emerald", "#10A37F", roughness=0.2,
                      emission_hex="#10A37F", emission_strength=1.8)

    def visor_cb(k, col, visor, hx, hy, hz):
        # Crisp glowing horizontal terminal light bar + subtle downward chevron
        add_box(f"{k}_VisorBar", (0.145, 0.012, 0.022), mat_mint, col, parent=visor,
                location=(0.0, hy + 0.014, 0.012), bevel_amt=0.005)
        add_box(f"{k}_ChevronL", (0.032, 0.010, 0.007), mat_em, col, parent=visor,
                location=(-0.012, hy + 0.011, -0.026), rotation=(0, math.radians(32.0), 0))
        add_box(f"{k}_ChevronR", (0.032, 0.010, 0.007), mat_em, col, parent=visor,
                location=(0.012, hy + 0.011, -0.026), rotation=(0, math.radians(-32.0), 0))

    def emblem_cb(k, col, torso):
        # Interlocking hexagonal-node chest emblem
        add_torus(f"{k}_HexOuter", 0.034, 0.006, mat_mint, col, parent=torso,
                  location=(0.0, 0.126, 0.185), rotation=(math.pi * 0.5, 0, 0),
                  segs_maj=6, segs_min=8)
        add_cylinder(f"{k}_HexInner", 0.018, 0.018, 0.008, mat_gun, col, parent=torso,
                     location=(0.0, 0.126, 0.185), rotation=(math.pi * 0.5, 0, 0),
                     segs=6, smooth=False)

    return build_agent("Codex", {
        "shell_mat": mat_obs,
        "secondary_mat": mat_dark,
        "joint_mat": mat_gun,
        "visor_mat": mat_visor,
        "sole_mat": mat_dark,
        "ear_accent_mat": mat_mint,
        "ear_cap_mat": mat_dark,
        "ear_ring_mat": mat_mint,
        "shoulder_cap_mat": mat_obs,
        "wrist_mat": mat_mint,
        "knee_mat": mat_gun,
        "waist_mat": mat_dark,
        "head_scale": (0.210, 0.188, 0.182),
        "head_smooth": True,
        "visor_callback": visor_cb,
        "emblem_callback": emblem_cb,
    })


def build_claude_agent():
    mat_cream = make_mat("Mat_Agent_CL_Cream", "#EFE7DA", metallic=0.0, roughness=0.34, coat=0.20)
    mat_terra = make_mat("Mat_Agent_CL_Terracotta", "#C97A57", metallic=0.0, roughness=0.72)
    mat_brass = make_mat("Mat_Agent_CL_Brass", "#C19E5F", metallic=0.95, roughness=0.26)
    mat_visor = make_mat("Mat_Agent_CL_Visor", "#241B16", metallic=0.05, roughness=0.06, coat=0.75)
    mat_amber = make_mat("Mat_Agent_CL_Amber", "#FFB969", roughness=0.14,
                         emission_hex="#FFB969", emission_strength=4.0)
    mat_sole = make_mat("Mat_Agent_CL_Sole", "#A66246", metallic=0.0, roughness=0.76)

    def visor_cb(k, col, visor, hx, hy, hz):
        # Two friendly warm amber dot eyes + gentle curved smile arc!
        add_sphere(f"{k}_Eye_L", 0.020, mat_amber, col, parent=visor,
                   location=(-0.054, hy + 0.011, 0.014), scale=(1.0, 0.45, 1.0))
        add_sphere(f"{k}_Eye_R", 0.020, mat_amber, col, parent=visor,
                   location=(0.054, hy + 0.011, 0.014), scale=(1.0, 0.45, 1.0))
        # Curved smile arc from small smooth capsule segments
        smile_segs = 7
        for i in range(smile_segs):
            t0 = -0.85 + 1.70 * (i / smile_segs)
            t1 = -0.85 + 1.70 * ((i + 1) / smile_segs)
            p0 = (0.042 * t0, hy + 0.012, -0.022 + 0.016 * (t0 * t0))
            p1 = (0.042 * t1, hy + 0.012, -0.022 + 0.016 * (t1 * t1))
            add_capsule_between(f"{k}_Smile_{i}", p0, p1, 0.0072, mat_amber, col, parent=visor, segs=8)

    def emblem_cb(k, col, torso):
        # Terracotta 12-ray sunburst/spark emblem on chest!
        for ri in range(12):
            ang = 2.0 * math.pi * ri / 12.0
            rx = math.cos(ang)
            rz = math.sin(ang)
            r_in = 0.010
            r_out = 0.038 if (ri % 2 == 0) else 0.029
            p0 = (rx * r_in, 0.125, 0.185 + rz * r_in)
            p1 = (rx * r_out, 0.122, 0.185 + rz * r_out)
            add_capsule_between(f"{k}_Ray_{ri}", p0, p1, 0.0042, mat_terra, col, parent=torso, segs=8)
        add_sphere(f"{k}_RayCenter", 0.010, mat_terra, col, parent=torso,
                   location=(0.0, 0.126, 0.185), scale=(1.0, 0.5, 1.0))

    return build_agent("Claude", {
        "shell_mat": mat_cream,
        "secondary_mat": mat_terra,
        "joint_mat": mat_brass,
        "visor_mat": mat_visor,
        "sole_mat": mat_sole,
        "ear_accent_mat": mat_terra,
        "ear_cap_mat": mat_terra,
        "ear_ring_mat": mat_brass,
        "shoulder_cap_mat": mat_terra,
        "wrist_mat": mat_terra,
        "knee_mat": mat_terra,
        "waist_mat": mat_terra,
        "head_scale": (0.214, 0.188, 0.182),
        "head_smooth": True,
        "visor_callback": visor_cb,
        "emblem_callback": emblem_cb,
    })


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
    # Export each agent from a fresh scene so node names are EXACTLY
    # Legs, Torso, Head, Visor, Arm_L, Arm_R with ZERO .001/.002 suffixes!
    specs = [
        (build_antigravity_agent, "agent_antigravity.glb"),
        (build_codex_agent, "agent_codex.glb"),
        (build_claude_agent, "agent_claude.glb"),
    ]
    for builder_fn, glb_name in specs:
        clear_scene()
        col, _ = builder_fn()
        export_collection_glb(col, glb_name)

    # Now build all 3 side-by-side in a combined .blend file for inspection
    clear_scene()
    ag_col, ag_root = build_antigravity_agent()
    cx_col, cx_root = build_codex_agent()
    cl_col, cl_root = build_claude_agent()
    ag_root.location = (-1.1, 0.0, 0.0)
    cx_root.location = (0.0, 0.0, 0.0)
    cl_root.location = (1.1, 0.0, 0.0)

    os.makedirs(os.path.dirname(BLEND_OUT), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print(f"[SAVED] {BLEND_OUT}")


if __name__ == "__main__":
    main()
