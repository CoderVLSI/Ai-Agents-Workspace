"""Build the HR lead from the portrait and two casual outfit references.

blender -b --factory-startup --python blender/scripts/build_hr_lead.py
The mesh faces Blender -Y (glTF +Z). Each moving part has a neutral pivot
so both runtime walk cycles can drive the same GLB without a skeleton plugin.
"""

import math
from pathlib import Path
import sys

import bpy
import bmesh
from mathutils import Euler, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_agents as geo

ROOT = Path(geo.REPO_ROOT)
# Model in the front reference's 576 x 1024 layout: x relative to the
# centreline, y down from the top of the picture, depth towards the viewer.
UNIT = 1.76 / (978 - 37)


def point(x, y, depth):
    return Vector((x, -depth, 978 - y)) * UNIT


def joint(name, parent, x, y, depth):
    origin = point(x, y, depth)
    obj = geo.make_empty(name, collection, parent, origin - origins[parent])
    origins[obj] = origin
    obj.empty_display_size = 0.035
    return obj


def texture(filename):
    mat = geo.make_mat(filename, roughness=0.78)
    tree = mat.node_tree
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(ROOT / "assets/concepts" / (filename + ".jpg")))
    tex.image.pack()
    shader = tree.nodes.get("Principled BSDF")
    shader.inputs["Specular IOR Level"].default_value = 0.16
    tree.links.new(tex.outputs["Color"], shader.inputs["Base Color"])
    return mat


def interpolate(rows, steps):
    """Cubic interpolation along a series of horizontal contour rings."""
    for i, b in enumerate(rows[:-1]):
        a, c, d = rows[max(i - 1, 0)], rows[i + 1], rows[min(i + 2, len(rows) - 1)]
        for j in range(steps):
            t = j / steps
            yield tuple(q + 0.5 * t * (r - p + t * (2*p - 5*q + 4*r - s +
                        t * (3*q - p - 3*r + s))) for p, q, r, s in zip(a, b, c, d))
    yield rows[-1]


def loft(name, parent, rows, materials, project=None, sculpt=None, sides=32, steps=2):
    """Closed mesh. Each section gives (y, centre x, half-width, front, back).

    The front and rear photographs meet at the lateral seam. UVs are stored
    per loop so vertices stay shared there, including during normal smoothing.
    """
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap") if project else None
    last = None
    coords = {}
    for row in interpolate(rows, steps):
        y, cx, radius, front, back = row[:5]
        ring = []
        for i in range(sides):
            angle = math.tau * i / sides
            u, v = math.sin(angle), math.cos(angle)
            x, depth = cx + radius*u, (front+back + (front-back)*v) / 2
            pos = sculpt(x, y, depth, u, v) if sculpt else (x, y, depth)
            vert = bm.verts.new(point(*pos) - origins[parent])
            ring.append(vert)
            if project:
                coords[vert] = project(row, u, v)
        if last:
            for i in range(sides):
                j = (i + 1) % sides
                face = bm.faces.new((last[i], ring[i], ring[j], last[j]))
                if project:
                    rear = sides // 4 <= i < 3*sides // 4
                    face.material_index = int(rear)
                    for loop in face.loops:
                        x_tex, y_tex = coords[loop.vert][rear]
                        loop[uv].uv = (x_tex / (1024 if materials[0] == portrait and not rear else 576),
                                       1 - y_tex / 1024)
        else:
            top = ring
        last = ring
    for cap in (top, last):
        face = bm.faces.new(cap)
        if project:
            for loop in face.loops:
                x_tex, y_tex = coords[loop.vert][0]
                loop[uv].uv = (x_tex / (1024 if materials[0] == portrait else 576), 1-y_tex / 1024)
    obj = geo.finish_mesh(name, bm, materials[0], collection, parent=parent)
    for mat in materials[1:]:
        obj.data.materials.append(mat)
    return obj


def oval(name, parent, material, pos, radii, tilt=0):
    return geo.add_sphere(name, UNIT, material, collection, parent,
                          point(*pos) - origins[parent], (0, tilt, 0), radii, u=16, v=10)


def line(name, parent, material, start, end, radius):
    geo.add_capsule_between(name, point(*start)-origins[parent], point(*end)-origins[parent],
                            radius*UNIT, material, collection, parent, segs=10)


def face_shape(x, y, depth, u, v):
    if v <= 0:
        return x, y, depth

    def bump(cx, cy, width, height):
        return math.exp(-(((abs(x)-cx)/width)**2 + ((y-cy)/height)**2))

    # Relief is in reference pixels, about 1.87 mm per unit. Keep the eye
    # sockets behind the brows, and form the bridge, tip and alae separately.
    depth += (3.3*bump(20, 96, 15, 5) - 4.5*bump(19, 106, 13, 7)
              + 2.3*bump(19, 107, 7, 3) + 4.2*bump(25, 118, 13, 11)
              + 8*bump(0, 119, 5, 16) + 9*bump(0, 128, 7, 5)
              + 4*bump(8, 129, 4, 4) + 2.6*bump(0, 142, 15, 2.6)
              + 3*bump(0, 148, 12, 3) + 1.9*bump(0, 161, 14, 6)) * v
    return x, y, depth


def build_head(torso):
    head = joint("Head", torso, 0, 163, 5)
    # Skull narrows towards the chin in both dimensions. The extra two
    # columns trace the outline of the high-resolution portrait for UVs.
    rows = [
        (37, -3, 1, 2, 0, 500, 2), (39, -4, 19, 25, -18, 507, 52),
        (44, -5, 31, 44, -33, 508, 105), (53, -5, 40, 58, -43, 507, 159),
        (65, -4, 46, 63, -50, 498, 194), (76, -2, 48, 60, -54, 503, 222),
        (87, -1, 46, 59, -55, 510, 225), (99, 0, 43, 60, -54, 511, 214),
        (110, 0, 41, 58, -51, 513, 201), (120, 0, 40, 59, -45, 516, 194),
        (130, 0, 38, 60, -34, 517, 184), (140, 0, 35, 61, -19, 518, 167),
        (150, 0, 30, 60, 0, 520, 144), (158, 0, 23, 59, 20, 521, 111),
        (165, 0, 16, 57, 34, 521, 74), (169, 0, 10, 54, 41, 520, 46),
        (171, 0, 1, 49, 47, 520, 2),
    ]

    def face_uv(row, u, v):
        y, _, radius, _, _, center, span = row
        return ((center + u*span, 48 + (y-37)*4.89),
                (289 - u*min(0.78*radius, 38 if y < 127 else 28), min(y+7, 152)))

    loft("Face", head, rows, [portrait, rear_view], face_uv, face_shape, sides=112, steps=5)
    for sign in (-1, 1):
        def ear_uv(row, u, v):
            return ((514 + sign*220 + 19*u, 400 + (row[0]-104)*3.55 - 11*sign),
                    (288 - sign*43 - u*3, row[0]))

        loft("Ear", head, [(104, 46*sign, 1, 8, 4), (106, 46*sign, 6, 13, 1),
                           (112, 45*sign, 8, 15, -2), (124, 43*sign, 7, 16, 1),
                           (131, 42*sign, 5, 13, 4), (134, 42*sign, 1, 10, 7)],
             [portrait, rear_view], ear_uv, sides=20)
        geo.add_torus("Gold hoop", 3.2*UNIT, 0.65*UNIT, gold, collection, head,
                      point(42*sign, 134, 11)-origins[head], (1.57, 0, sign*0.9), 14, 6)


def build_shirt(torso):
    loft("Neck", torso, [(120, 0, 26, 29, -26), (144, 0, 29, 40, -29),
                         (174, 0, 30, 36, -32), (193, 0, 36, 35, -35),
                         (211, 0, 42, 35, -36)], outfit,
         lambda row, u, v: ((287+u*25, max(171, row[0])), (288-u*26, min(row[0], 155))))

    def shirt_uv(row, u, v):
        y, _, r = row[:3]
        # Keep the button plackets straight; avoid sampling the hanging hands.
        span = min(0.94*r, 90, 32 + 1.12*(y-168))
        # The photos show the curved hem against dark jeans. Sample *inside*
        # the fabric, not the background at the outer shoulder and hip.
        hem = 497 if abs(u) < 0.42 else 521
        return ((287 + u*span, min(y, hem)),
                (288 - u*min(span, 85), min(row[5], 521 - 34*u**4)))

    def folds(x, y, depth, u, v):
        edge = 18 + max(0, y-284)*0.09
        if v > 0:
            depth += v * (3*math.tanh((abs(x)-edge)*0.8) + 1.5*math.sin(x*0.24+y*0.02))
        else:
            depth += v * math.sin(0.17*x + 0.03*y)
        if y > 475:
            y -= (y-475) * (0.31*u**4 + (0.53 if v > 0 and abs(x) < 43 else 0))
        return x, y, depth

    loft("Oxford and tee", torso, [
        (168, 0, 32, 26, -38, 160), (176, 0, 36, 38, -41, 171),
        (190, 0, 47, 45, -49, 180), (205, 0, 81, 51, -56, 199),
        (218, 0, 104, 57, -60, 216), (239, 0, 109, 63, -62, 238),
        (269, 0, 100, 69, -63, 266), (303, 0, 94, 70, -61, 301),
        (351, 0, 90, 65, -55, 351), (392, 0, 89, 66, -54, 392),
        (436, 0, 94, 68, -57, 436), (481, 0, 100, 72, -73, 481),
        (502, 0, 103, 76, -80, 502), (526, 0, 104, 77, -81, 523),
        (536, 0, 103, 76, -80, 527),
    ], outfit, shirt_uv, folds, sides=80, steps=3)


def build_arm(torso, sign, side):
    arm = joint("Arm_" + side, torso, sign*96, 241, 0)

    def sleeve_uv(row, u, v):
        y, x, r = row[:3]
        return ((288+x+u*r*0.6, max(y, 248)), (288-x-u*r*0.6, max(y, 248)))

    loft("Rolled sleeve", arm, [
        (217, sign*97, 5, 8, -8), (228, sign*100, 21, 28, -29),
        (249, sign*101, 28, 36, -37), (282, sign*106, 26, 33, -32),
        (334, sign*111, 24, 29, -29), (360, sign*113, 24, 27, -28),
        (371, sign*113, 22, 25, -26), (378, sign*113, 24, 26, -26),
        (386, sign*113, 23, 25, -24), (398, sign*113, 18, 20, -19),
        (405, sign*113, 8, 10, -9),
    ], outfit, sleeve_uv)
    arm = joint("Elbow_" + side, arm, sign*113, 390, 0)
    loft("Cuff", arm, [(368, sign*113, 13, 14, -14), (377, sign*113, 23, 26, -26),
                       (382, sign*113, 25, 27, -28), (400, sign*113, 25, 29, -26),
                       (405, sign*113, 24, 29, -25)], outfit, sleeve_uv)
    loft("Forearm", arm, [(397, sign*113, 19, 24, -19), (414, sign*113, 21, 27, -18),
                          (441, sign*114, 18, 30, -11), (476, sign*113, 14, 34, 1),
                          (504, sign*112, 12, 40, 11), (523, sign*112, 12, 42, 13)], [skin])
    if side == "L":
        loft("Watch band", arm, [(495, 112, 14, 40, 8), (496, 112, 15, 41, 7),
                                (505, 112, 15, 43, 9), (506, 112, 14, 42, 10)], [rubber])
        oval("Watch case", arm, steel, (126, 501, 27), (4, 11, 11))
        oval("Watch glass", arm, rubber, (128, 501, 27), (3, 10, 10))
    loft("Palm", arm, [(503, sign*112, 11, 38, 11), (519, sign*113, 13, 46, 11),
                       (539, sign*114, 13, 50, 8), (552, sign*113, 11, 48, 9),
                       (556, sign*113, 6, 45, 12)], [skin])
    for i, length in enumerate((24, 30, 28, 23)):
        depth = 15 + i*9
        base = (115*sign, 549, depth)
        mid = (113*sign, 550+length*0.59, depth+1)
        tip = (105*sign, 550+length, depth+2)
        line("Finger", arm, skin, base, mid, 4.8)
        line("Fingertip", arm, skin, mid, tip, 4.3)
    line("Thumb", arm, skin, (105*sign, 531, 42), (99*sign, 554, 51), 6)
    line("Thumb tip", arm, skin, (99*sign, 554, 51), (97*sign, 564, 48), 5)


def build_leg(root, sign, side):
    thigh = joint("Leg_" + side, root, 46*sign, 513, 0)
    shin = joint("Shin_" + side, thigh, 58*sign, 713, 4)

    def denim_uv(row, u, v):
        y, x, r = row[:3]
        # Keep the photographed fingertips off the jeans when arms lift.
        span = min(r*0.86, 75-abs(x)) if y < 590 else r*0.86
        return ((286+x+u*span, max(541, y)), (287-x-u*r*0.88, max(534, y+5)))

    loft("Jeans", thigh, [
        (476, sign*44, 38, 50, -50), (508, sign*46, 48, 60, -64),
        (545, sign*48, 49, 59, -65), (574, sign*50, 46, 58, -54),
        (629, sign*54, 40, 50, -41), (683, sign*57, 34, 42, -33),
        (711, sign*58, 32, 40, -32), (724, sign*58, 30, 36, -28),
        (736, sign*58, 24, 30, -22), (744, sign*58, 12, 17, -10),
    ], outfit, denim_uv)
    loft("Denim cuff", shin, [
        (682, sign*58, 13, 20, -10), (696, sign*58, 29, 36, -27),
        (718, sign*58, 32, 39, -33), (734, sign*59, 31, 35, -34),
        (762, sign*60, 33, 32, -40), (823, sign*60, 32, 30, -36),
        (865, sign*60, 31, 28, -29), (883, sign*60, 32, 30, -29),
        (891, sign*60, 29, 28, -26), (899, sign*60, 28, 30, -26),
        (905, sign*60, 27, 29, -24),
    ], outfit, denim_uv)
    # Low tops: rounded toe box, overhanging sole, tongue and cross lacing.
    loft("Sneaker", shin, [(889, sign*60, 19, 19, -17), (907, sign*60, 24, 30, -23),
                          (922, sign*62, 27, 51, -34), (940, sign*65, 29, 75, -35),
                          (948, sign*67, 30, 97, -35), (958, sign*68, 31, 109, -35),
                          (965, sign*68, 31, 110, -35)], [ivory])
    loft("Sole", shin, [(962, sign*68, 31, 110, -35), (965, sign*68, 32, 112, -37),
                       (976, sign*68, 32, 112, -37), (978, sign*68, 31, 110, -35)], [sole])
    for i in range(5):
        x, y, depth = sign*(61+i*1.5), 910+i*7, 36+i*9
        line("Lace", shin, sole, (x-12, y, depth), (x+12, y+4, depth+4), 1.5)


def build_mug():
    # Pivot the cup around the handle, at the centre of the right palm.
    mug = joint("Mug", bpy.data.objects["Elbow_R"], -113, 539, 29)
    glaze = geo.make_mat("Teal glaze", "#14606D", roughness=0.24)
    coffee = geo.make_mat("Espresso", "#401B0D", roughness=0.25)
    loft("Ceramic", mug, [(515, -77, 23, 52, 6), (519, -77, 23, 52, 6),
                          (559, -77, 20, 49, 9), (564, -77, 17, 46, 12)], [glaze], steps=1)
    geo.add_torus("Lip", 22*UNIT, 1.7*UNIT, ivory, collection, mug, (36*UNIT, 0, 24*UNIT))
    geo.add_cylinder("Coffee surface", 20*UNIT, 20*UNIT, UNIT, coffee, collection, mug,
                     (36*UNIT, 0, 24*UNIT), segs=32)
    geo.add_torus("Handle", 14*UNIT, 3*UNIT, glaze, collection, mug,
                  (10*UNIT, 0, 0), (math.pi/2, 0, 0))
    mug.scale = (0.001,) * 3
    return mug


def animate(mug):
    """Export matching NLA track names as two reusable glTF clips."""
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_end = 100
    parts = bpy.data.objects
    head = parts["Head"]
    for clip in ("Wake", "Coffee"):
        actors = [torso, head, parts["Arm_R"], parts["Elbow_R"]]
        actors += [parts["Arm_L"], parts["Elbow_L"]] if clip == "Wake" else [mug]
        for obj in actors:
            obj.rotation_mode = "QUATERNION"
        if clip == "Wake":
            # Sleepy nod, raise both arms, reach up and lean to each side.
            for frame, nod, reach, lean in [
                (1, 0, 0, 0), (14, 0.48, 0.05, 0), (25, 0.31, 0.32, 0),
                (43, -0.32, 0.98, -0.08), (53, -0.3, 1, -0.12),
                (68, -0.21, 0.97, 0.1), (85, 0.14, 0.36, 0), (100, 0, 0, 0),
            ]:
                head.rotation_quaternion = Euler((nod, -lean, 0)).to_quaternion()
                torso.rotation_quaternion = Euler((nod*0.27, lean, 0)).to_quaternion()
                for side, sign in [("L", 1), ("R", -1)]:
                    parts["Arm_"+side].rotation_quaternion = Euler(
                        (-0.22*reach, -sign*2.58*reach, 0)).to_quaternion()
                    parts["Elbow_"+side].rotation_quaternion = Euler(
                        (-0.3*reach, -sign*0.79*reach, 0)).to_quaternion()
                for obj in actors:
                    obj.keyframe_insert("rotation_quaternion", frame=frame)
        else:
            # Specify the forearm pitch in torso space, then compensate at
            # the elbow and handle so the mug stays level until the sip.
            for frame, lift, yaw, bend, inward, tilt, nod, size in [
                (1, 0, 0, 0, 0, 0, 0, 0.001), (10, 0.24, -0.14, 0.67, 0, 0, 0.16, 0.001),
                (17, 0.28, -0.14, 1.12, 0, 0, 0.21, 1),
                (30, 0.38, 0.03, 2.15, 0.14, 0, 0.22, 1),
                (46, 1.08, 0.19, 3.13, 0.35, 0.16, 0.04, 1),
                (56, 1.09, 0.19, 3.16, 0.35, 0.46, -0.11, 1),
                (63, 1.08, 0.19, 3.15, 0.35, 0.4, -0.08, 1),
                (76, 0.45, 0.05, 2.34, 0.15, 0, 0.12, 1),
                (88, 0.25, -0.12, 1.1, 0, 0, 0.1, 1),
                (95, 0.15, -0.08, 0.53, 0, 0, 0.04, 0.001), (100, 0, 0, 0, 0, 0, 0, 0.001),
            ]:
                upper = Euler((-lift, 0, yaw)).to_quaternion()
                forearm = Euler((-bend, inward, 0)).to_quaternion()
                parts["Arm_R"].rotation_quaternion = upper
                parts["Elbow_R"].rotation_quaternion = upper.inverted() @ forearm
                mug.rotation_quaternion = forearm.inverted() @ Euler((tilt, 0, 0)).to_quaternion()
                mug.scale = (size,) * 3
                mug.keyframe_insert("scale", frame=frame)
                head.rotation_quaternion = Euler((nod, 0, -nod*0.7)).to_quaternion()
                torso.rotation_quaternion = Euler((nod*0.16, 0, 0)).to_quaternion()
                for obj in actors:
                    obj.keyframe_insert("rotation_quaternion", frame=frame)
        for obj in actors:
            data = obj.animation_data
            action = data.action
            data.action = None
            track = data.nla_tracks.new()
            track.name = clip
            track.strips.new(clip, 1, action)
            track.mute = True
    scene.frame_set(1)


if __name__ == "__main__":
    geo.clear_scene()
    collection = geo.make_collection("HR Lead")
    root = geo.make_empty("HR_Lead", collection)
    origins = {root: Vector()}
    portrait = texture("hr_portrait")
    rear_view = texture("casual_back")
    outfit = [texture("casual_full_body"), rear_view]
    skin = geo.make_mat("Skin", "#B97C5C", roughness=0.64)
    ivory = geo.make_mat("White cotton", "#EAEAE9", roughness=0.67)
    sole = geo.make_mat("Outsole", "#CCCAC6", roughness=0.81)
    rubber = geo.make_mat("Graphite", "#262631", roughness=0.41)
    steel = geo.make_mat("Steel", "#B1B4B8", metallic=0.78)
    gold = geo.make_mat("Gold", "#E4B66D", metallic=0.72)
    torso = joint("Torso", root, 0, 492, 0)
    build_shirt(torso)
    build_head(torso)
    for sign, side in [(1, "L"), (-1, "R")]:
        build_arm(torso, sign, side)
        build_leg(root, sign, side)
    animate(build_mug())
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "blender/blend/hr_lead.blend"), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(ROOT / "assets/models/hr_lead.glb"),
                              export_format="GLB", export_yup=True,
                              export_animation_mode="NLA_TRACKS")
