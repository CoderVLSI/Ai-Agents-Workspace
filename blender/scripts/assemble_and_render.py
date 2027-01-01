"""Assemble all 9 modular GLBs into one master Blender scene, apply live screen PNGs, and render beauty shots.

Usage:
    # Full 9-GLB assembly & 5 beauty renders:
    /usr/bin/blender --background --factory-startup --python blender/scripts/assemble_and_render.py

    # Env + props quick preview while waiting on workstations/agents:
    /usr/bin/blender --background --factory-startup --python blender/scripts/assemble_and_render.py -- --env-only --samples 24 --res 960x540

    # Custom quality / single shot:
    /usr/bin/blender --background --factory-startup --python blender/scripts/assemble_and_render.py -- --samples 48 --res 1280x720 --only overview

CRITICAL (Ubuntu Blender 4.0.2):
    Built without OpenImageDenoiser — MUST set scene.cycles.use_denoising = False!
"""

import argparse
import math
import os
import sys
import bpy
from mathutils import Vector


REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MODELS_DIR = os.path.join(REPO_ROOT, "assets", "models")
SCREENS_DIR = os.path.join(REPO_ROOT, "assets", "screens")
RENDERS_DIR = os.path.join(REPO_ROOT, "assets", "renders")
MASTER_BLEND = os.path.join(REPO_ROOT, "blender", "blend", "master_office.blend")
os.makedirs(RENDERS_DIR, exist_ok=True)
os.makedirs(os.path.dirname(MASTER_BLEND), exist_ok=True)


# Exact contract from docs/art_bible.md §3.2 (Godot Y-up -> Blender Z-up: (gx, -gz, gy))
def godot_to_blender(gx, gy, gz):
    return Vector((gx, -gz, gy))


STATIONS = {
    "antigravity": {
        "workstation_glb": "workstation_antigravity.glb",
        "agent_glb": "agent_antigravity.glb",
        "pos_godot": (-3.2, 0.0, -0.7),
        "yaw_rad": 0.35,
        "agent_local_godot": (0.0, 0.0, 0.66),
        "accent_hex": "#00D4FF",
    },
    "codex": {
        "workstation_glb": "workstation_codex.glb",
        "agent_glb": "agent_codex.glb",
        "pos_godot": (0.0, 0.0, -1.6),
        "yaw_rad": 0.0,
        "agent_local_godot": (0.0, 0.0, 0.66),
        "accent_hex": "#34E5A4",
    },
    "claude": {
        "workstation_glb": "workstation_claude.glb",
        "agent_glb": "agent_claude.glb",
        "pos_godot": (3.2, 0.0, -0.7),
        "yaw_rad": -0.35,
        "agent_local_godot": (0.0, 0.0, 0.66),
        "accent_hex": "#FFB969",
    },
}

SCREEN_TEXTURES = {
    "Screen_Wall_Hub": "wall_hub.png",
    "Screen_Antigravity_Main": "antigravity_main.png",
    "Screen_Antigravity_Side": "antigravity_side.png",
    "Screen_Codex_Main": "codex_main.png",
    "Screen_Codex_Side": "codex_side.png",
    "Screen_Claude_Main": "claude_main.png",
    "Screen_Claude_Side": "claude_side.png",
}


def hex_to_linear_rgb(hex_str: str):
    h = hex_str.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b))


def import_glb_under_empty(glb_path, name, parent=None, loc=(0, 0, 0), yaw_rad=0.0):
    """Import a GLB and parent its top-level imported objects under a transform empty."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb_path)
    after = set(bpy.data.objects)
    new_objs = list(after - before)

    root = bpy.data.objects.new(name, None)
    root.location = Vector(loc)
    root.rotation_euler = (0.0, 0.0, yaw_rad)
    bpy.context.scene.collection.objects.link(root)
    if parent is not None:
        root.parent = parent

    new_set = set(new_objs)
    for obj in new_objs:
        if obj.parent is None or obj.parent not in new_set:
            obj.parent = root

    tris = sum(
        sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
        for obj in new_objs if obj.type == "MESH"
    )
    print(f"[assemble] Imported {os.path.basename(glb_path)} -> {name}: {len(new_objs)} objs, {tris} tris")
    return root, new_objs, tris


def make_screen_material(name, img_path, emission_strength=1.25):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (420, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (100, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-240, 60)
    img = bpy.data.images.load(img_path, check_existing=True)
    img.pack()
    tex.image = img
    tex.extension = "CLIP"

    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = emission_strength
    bsdf.inputs["Roughness"].default_value = 0.22
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.18
    return mat


def apply_live_screen_textures():
    """Find all 7 named Screen_* meshes and bind their crisp sample PNGs from assets/screens/."""
    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    bound = []
    missing = []

    for screen_name, png_name in SCREEN_TEXTURES.items():
        png_path = os.path.join(SCREENS_DIR, png_name)
        if not os.path.isfile(png_path):
            print(f"[assemble] WARN: screen PNG missing: {png_path}")
            missing.append(screen_name)
            continue

        # Exact match first
        target = bpy.data.objects.get(screen_name)
        if target is None or target.type != "MESH":
            # Fallback check for glTF-suffixed names like Screen_Codex_Main.001
            matches = [o for o in mesh_objs if o.name.startswith(screen_name)]
            target = matches[0] if matches else None

        if target is None:
            missing.append(screen_name)
            continue

        strength = 1.15 if screen_name == "Screen_Wall_Hub" else 1.35
        mat = make_screen_material(f"Mat_Live_{screen_name}", png_path, emission_strength=strength)
        target.data.materials.clear()
        target.data.materials.append(mat)
        bound.append(f"{screen_name} -> {png_name} (obj={target.name})")

    print(f"[assemble] Bound {len(bound)}/{len(SCREEN_TEXTURES)} live screens.")
    for b in bound:
        print(f"  + {b}")
    if missing:
        print(f"[assemble] Missing screens: {missing}")


def aim_object_at(obj, target: Vector):
    direction = target - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def add_area_light(name, loc_godot, target_godot, color_hex, energy, size_x, size_y=None):
    ldata = bpy.data.lights.new(name=name, type="AREA")
    ldata.color = hex_to_linear_rgb(color_hex)
    ldata.energy = energy
    if size_y is not None:
        ldata.shape = "RECTANGLE"
        ldata.size = size_x
        ldata.size_y = size_y
    else:
        ldata.shape = "SQUARE"
        ldata.size = size_x
    lobj = bpy.data.objects.new(name=name, object_data=ldata)
    lobj.location = godot_to_blender(*loc_godot)
    aim_object_at(lobj, godot_to_blender(*target_godot))
    bpy.context.scene.collection.objects.link(lobj)
    return lobj


def add_spot_light(name, loc_godot, target_godot, color_hex, energy, spot_deg=55.0, blend=0.55):
    ldata = bpy.data.lights.new(name=name, type="SPOT")
    ldata.color = hex_to_linear_rgb(color_hex)
    ldata.energy = energy
    ldata.spot_size = math.radians(spot_deg)
    ldata.spot_blend = blend
    ldata.shadow_soft_size = 0.14
    lobj = bpy.data.objects.new(name=name, object_data=ldata)
    lobj.location = godot_to_blender(*loc_godot)
    aim_object_at(lobj, godot_to_blender(*target_godot))
    bpy.context.scene.collection.objects.link(lobj)
    return lobj


def add_point_light(name, loc_godot, color_hex, energy, radius=0.32):
    ldata = bpy.data.lights.new(name=name, type="POINT")
    ldata.color = hex_to_linear_rgb(color_hex)
    ldata.energy = energy
    ldata.shadow_soft_size = radius
    lobj = bpy.data.objects.new(name=name, object_data=ldata)
    lobj.location = godot_to_blender(*loc_godot)
    bpy.context.scene.collection.objects.link(lobj)
    return lobj


def setup_world_and_lighting():
    scene = bpy.context.scene
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        # Clean light architectural studio backdrop matching office_overview.png
        bg.inputs["Color"].default_value = (*hex_to_linear_rgb("#DFDDD8"), 1.0)
        bg.inputs["Strength"].default_value = 0.50

    # Key cool-neutral daylight pouring from left glass wall + front-above
    add_area_light("Key_Window_Left", (-7.6, 4.0, 2.8), (0.0, 0.8, -1.2), "#F5F9FF", 780.0, 5.5, 3.2)
    # Soft elevated overhead studio fill
    add_area_light("Fill_Overhead", (1.6, 6.4, 4.0), (0.0, 0.7, -1.0), "#FFF4E6", 440.0, 7.5, 5.5)
    # Subtle warm right-side bounce fill
    add_area_light("Fill_Right", (7.4, 2.8, 2.2), (0.4, 0.9, -1.2), "#FFF0DC", 270.0, 4.8, 2.8)

    # Warm grazing downlights washing the oak slat wall & flanking charcoal felt (cleared below soffit!)
    for i, sx in enumerate([-4.35, -1.65, 1.65, 4.10]):
        add_spot_light(f"WallWash_{i}", (sx, 2.94, -3.92), (sx, 1.55, -4.40), "#FFE3B3", 145.0, spot_deg=66.0, blend=0.72)

    # Subtle per-station signature accent glow pools (strictly clear of tabletop Y=0.74!)
    # Cyan & emerald sit BELOW desk tops for clean underglow halos on floor/legs
    add_point_light("Accent_Antigravity_Under", (-3.15, 0.34, -0.60), "#00D4FF", 32.0, radius=0.22)
    add_point_light("Accent_Codex_Under", (0.0, 0.34, -1.55), "#34E5A4", 30.0, radius=0.22)
    # Claude warm amber light placed cleanly at its cream ceramic dome desk lamp on the desk's left corner
    cl_lamp_pos = station_local_to_world_godot("claude", -0.60, 0.99, -0.10)
    add_point_light("Accent_Claude_Lamp", cl_lamp_pos, "#FFB969", 24.0, radius=0.10)
    add_point_light("Accent_Claude_Under", (3.15, 0.34, -0.60), "#E08A58", 16.0, radius=0.22)

    # Subtle cyan-blue glow on server rack corner
    add_point_light("Accent_ServerRack", (-3.78, 1.05, -3.35), "#5BB8D8", 14.0, radius=0.32)


def setup_render_settings(samples=48, res_x=1280, res_y=720):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False  # REQUIRED: Ubuntu Blender 4.0.2 lacks OIDN!
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.sample_clamp_direct = 6.0
    scene.cycles.sample_clamp_indirect = 3.0

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    # Blender 4.0 AgX tone mapping for pleasing clean highlights on white desks & glowing screens
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "None"
    scene.view_settings.exposure = -0.05


def station_local_to_world_godot(station_key, lx, ly, lz):
    st = STATIONS[station_key]
    px, py, pz = st["pos_godot"]
    yaw = st["yaw_rad"]
    c, s = math.cos(yaw), math.sin(yaw)
    wx = px + lx * c + lz * s
    wy = py + ly
    wz = pz - lx * s + lz * c
    return (wx, wy, wz)


def build_cameras():
    shots = {
        # Matching assets/concepts/office_overview.png: gentle elevated 3/4 cutaway showing full slab & both glass walls
        "overview": {
            "loc_godot": (3.45, 5.45, 12.15),
            "target_godot": (-0.08, 0.92, -0.52),
            "lens": 36.0,
            "filename": "render_overview.png",
        },
        "antigravity": {
            "loc_godot": station_local_to_world_godot("antigravity", 1.72, 1.48, 2.02),
            "target_godot": station_local_to_world_godot("antigravity", -0.05, 0.90, -0.10),
            "lens": 38.0,
            "filename": "render_antigravity.png",
        },
        "codex": {
            "loc_godot": station_local_to_world_godot("codex", 1.68, 1.46, 2.15),
            "target_godot": station_local_to_world_godot("codex", 0.05, 0.92, -0.12),
            "lens": 36.0,
            "filename": "render_codex.png",
        },
        "claude": {
            "loc_godot": station_local_to_world_godot("claude", -1.72, 1.46, 2.02),
            "target_godot": station_local_to_world_godot("claude", 0.05, 0.88, -0.10),
            "lens": 38.0,
            "filename": "render_claude.png",
        },
        "closeup_screens": {
            "loc_godot": (0.0, 1.68, 3.10),
            "target_godot": (0.0, 1.25, -2.55),
            "lens": 31.0,
            "filename": "render_closeup_screens.png",
        },
    }

    cam_objs = {}
    for key, cfg in shots.items():
        cdata = bpy.data.cameras.new(name=f"Cam_{key}")
        cdata.lens = cfg["lens"]
        cdata.clip_start = 0.05
        cdata.clip_end = 100.0
        cobj = bpy.data.objects.new(name=f"Cam_{key}", object_data=cdata)
        cobj.location = godot_to_blender(*cfg["loc_godot"])
        aim_object_at(cobj, godot_to_blender(*cfg["target_godot"]))
        bpy.context.scene.collection.objects.link(cobj)
        cam_objs[key] = (cobj, os.path.join(RENDERS_DIR, cfg["filename"]))
    return cam_objs


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-only", action="store_true")
    parser.add_argument("--samples", type=int, default=48)
    parser.add_argument("--res", type=str, default="1280x720")
    parser.add_argument("--only", type=str, default="")
    parser.add_argument("--agent-z-offset", type=float, default=0.66)
    parser.add_argument("--agent-yaw-offset", type=float, default=0.0,
                        help="Extra yaw in radians applied to all imported agents if facing needs flipping.")
    return parser.parse_args(argv)


def main():
    args = parse_args()
    res_x, res_y = [int(x) for x in args.res.lower().split("x")]

    bpy.ops.wm.read_factory_settings(use_empty=True)

    total_tris = 0
    # 1. Environment & Props (always imported)
    for key, fname in [("EnvRoot", "office_env.glb"), ("PropsRoot", "office_props.glb")]:
        path = os.path.join(MODELS_DIR, fname)
        if not os.path.isfile(path):
            raise FileNotFoundError(f"Missing required GLB: {path}")
        _, _, t = import_glb_under_empty(path, key, loc=(0, 0, 0), yaw_rad=0.0)
        total_tris += t

    # 2. Workstations & Agents
    if not args.env_only:
        _, _, t = import_glb_under_empty(
            os.path.join(MODELS_DIR, "hr_lead.glb"), "HRLead",
            loc=godot_to_blender(1.35, 0, 1.35), yaw_rad=-0.18,
        )
        total_tris += t
        for st_key, cfg in STATIONS.items():
            ws_path = os.path.join(MODELS_DIR, cfg["workstation_glb"])
            ag_path = os.path.join(MODELS_DIR, cfg["agent_glb"])
            ws_loc = godot_to_blender(*cfg["pos_godot"])
            ws_root = None
            if os.path.isfile(ws_path):
                ws_root, _, t = import_glb_under_empty(
                    ws_path, f"WS_{st_key}", loc=ws_loc, yaw_rad=cfg["yaw_rad"]
                )
                total_tris += t
            else:
                print(f"[assemble] WARN: missing {ws_path}")

            if os.path.isfile(ag_path):
                ag_local = (cfg["agent_local_godot"][0], cfg["agent_local_godot"][1], args.agent_z_offset)
                ag_b_local = godot_to_blender(*ag_local)
                _, _, t = import_glb_under_empty(
                    ag_path,
                    f"Agent_{st_key}",
                    parent=ws_root,
                    loc=ag_b_local if ws_root else (ws_loc + ag_b_local),
                    yaw_rad=args.agent_yaw_offset if ws_root else (cfg["yaw_rad"] + args.agent_yaw_offset),
                )
                total_tris += t
            else:
                print(f"[assemble] WARN: missing {ag_path}")

    print(f"[assemble] Total scene triangles: {total_tris}")

    # 3. Apply crisp sample live screen PNGs
    apply_live_screen_textures()

    # 4. Lighting, world & Cycles CPU setup
    setup_world_and_lighting()
    setup_render_settings(samples=args.samples, res_x=res_x, res_y=res_y)
    cams = build_cameras()

    bpy.context.scene.camera = cams["overview"][0]
    bpy.ops.wm.save_as_mainfile(filepath=MASTER_BLEND)
    print(f"[assemble] Saved master blend: {MASTER_BLEND}")

    # 5. Render requested shots
    only_set = set(x.strip() for x in args.only.split(",") if x.strip())
    for key, (cam_obj, out_path) in cams.items():
        if only_set and key not in only_set:
            continue
        bpy.context.scene.camera = cam_obj
        bpy.context.scene.render.filepath = out_path
        print(f"[assemble] Rendering {key} -> {out_path} ({res_x}x{res_y} @ {args.samples} spp)...")
        bpy.ops.render.render(write_still=True)
        print(f"[assemble] Saved {out_path} ({os.path.getsize(out_path) / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
