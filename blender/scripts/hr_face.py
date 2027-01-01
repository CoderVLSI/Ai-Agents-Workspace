"""Parametric head and facial expressions for the HR lead.

All dimensions are in the same authoring units as build_hr_lead. The portrait
is a proportions reference only. The skin, beard and eyes use vertex pigment,
so the office lights, rather than the photograph, define the shadows.
"""
from functools import lru_cache
from math import cos, exp, pi, sin, sqrt, tau
from random import Random

import bpy
import build_agents as geo


def clamp(value):
    return min(max(value, 0), 1)


def mix(a, b, amount):
    t = clamp(amount)
    return tuple(x + (y-x)*t for x, y in zip(a, b))


def bell(x, width):
    return exp(-(x/width)**2)


SKIN = (187, 125, 93)
LID = (163, 99, 77)
HAIR = (24, 21, 25)
STUBBLE = (55, 43, 39)

# y, half width, front, back. Widen the jaw at the hinge, then roll it
# underneath the chin rather than bringing the whole head to a point.
PROFILE = [
    (40, 1, 2, 0), (44, 20, 26, -22), (53, 33, 43, -37),
    (65, 40, 52, -47), (77, 43, 56, -52), (88, 43, 58, -54),
    (98, 42, 58, -53), (107, 41, 56, -50), (116, 41, 57, -46),
    (126, 39, 57, -37), (137, 36, 58, -24), (146, 33, 57, -9),
    (153, 29, 55, 8), (160, 23, 55, 23), (166, 16, 54, 34),
    (170, 9, 52, 40), (171.5, 0.5, 47, 46),
]


@lru_cache(maxsize=4096)
def profile(y):
    for i, (end, *_) in enumerate(PROFILE[1:]):
        if y <= end:
            a, b = PROFILE[max(0, i-1)], PROFILE[i]
            c, d = PROFILE[i+1], PROFILE[min(i+2, len(PROFILE)-1)]
            t = clamp((y-b[0])/(end-b[0]))
            return tuple(q + t*(r-q + (1-t)*((q-p-r+q)*(1-t) + (r-q-s+r)*t)/2)
                         for p, q, r, s in zip(a[1:], b[1:], c[1:], d[1:]))
    return PROFILE[-1][1:]


def surface(x, y, rear=False):
    radius, front, back = profile(y)
    x = abs(x)
    edge = sqrt(max(0, 1-(x/radius)**2))
    centre = (front+back)*0.5
    if rear:
        return centre - (centre-back)*edge

    def bump(cx, cy, w, h):
        return bell(x-cx, w)*bell(y-cy, h)

    # Flatten the frontal plane at the temples. The orbital rim, malar fat
    # pads and muzzle give three distinct contours in three-quarter view.
    planes = (5.1*bump(23, 105, 17, 30) + 2.2*bump(18, 96, 15, 5)
              - 3.0*bump(19, 107, 12, 7) + 3.4*bump(25, 117, 12, 11)
              - 1.0*bump(26, 134, 8, 11) + 2.2*bump(12, 140, 11, 9)
              - 0.88*bump(0, 153, 10, 3) + 1.65*bump(0, 161, 12, 6))
    # A tapered bridge and rounded cartilage, separate nostril wings,
    # columella, philtrum and alar grooves.
    nose = (7.1*bump(0, 118, 6.8, 17) + 7.2*bump(0, 126, 6.6, 6.1)
            + 5.4*bump(8.2, 128, 3.7, 3.7) - 1.0*bump(11.5, 130, 1.5, 4)
            + 2.4*bump(0, 132, 2.0, 2.3) + 0.95*bump(2.6, 137, 1.6, 4))
    return centre + (front-centre)*edge + (planes+nose)*edge


class HeadMesh:
    """Build continuous patches with common expression targets on one mesh."""
    def __init__(self):
        self.vertices, self.colors, self.faces = [], [], []
        self.targets = {key: [] for key in ("Blink", "Smile", "Yawn", "Sip")}

    def patch(self, width, height, sample, reverse=False, wrap=False):
        stride = width if wrap else width+1
        for j in range(height+1):
            for i in range(stride):
                pos, color, offsets = sample(i/width, j/height)
                index = len(self.vertices)
                self.vertices.append(pos)
                self.colors.append(color)
                for key, target in self.targets.items():
                    target.append(offsets.get(key, (0, 0, 0)))
                if j and (i or wrap):
                    prev = index-1 if i else index+stride-1
                    quad = (prev-stride, prev, index, index-stride)
                    self.faces.append(quad[::-1] if reverse else quad)

    def finish(self, parent, convert):
        mesh = bpy.data.meshes.new("Face")
        mesh.from_pydata([convert(*p) for p in self.vertices], [], self.faces)
        for poly in mesh.polygons:
            poly.use_smooth = True
        color = mesh.color_attributes.new("Pigment", "BYTE_COLOR", "POINT")
        color.data.foreach_set("color_srgb", [v/255 for c in self.colors for v in (*c, 255)])
        mat = geo.make_mat("Complexion", roughness=0.61)
        tree = mat.node_tree
        pigment = tree.nodes.new("ShaderNodeVertexColor")
        pigment.layer_name = color.name
        shader = tree.nodes.get("Principled BSDF")
        shader.inputs["Specular IOR Level"].default_value = 0.23
        tree.links.new(pigment.outputs["Color"], shader.inputs["Base Color"])
        mesh.materials.append(mat)
        face = bpy.data.objects.new("Face", mesh)
        parent.users_collection[0].objects.link(face)
        face.parent = parent
        face.shape_key_add(name="Basis", from_mix=False)
        for name, offsets in self.targets.items():
            key = face.shape_key_add(name=name, from_mix=False)
            for idx, ((x, y, z), (dx, dy, dz)) in enumerate(zip(self.vertices, offsets)):
                if dx or dy or dz:
                    key.data[idx].co = convert(x+dx, y+dy, z+dz)
        return face


def expression(x, y):
    """Soft falloff from lip corners to cheek and from jaw to ear."""
    side = 1 if x > 0 else -1
    corner = bell(abs(x)-14, 8)*bell(y-144, 9)
    cheek = bell(abs(x)-22, 12)*bell(y-122, 10)
    jaw = clamp((y-141)/13)*bell(x, 31)
    purse = bell(x, 16)*bell(y-145, 8)
    return {"Smile": (side*1.6*corner, -3*corner-1.4*cheek, 1.3*cheek-corner),
            "Yawn": (-0.22*x*corner, 8.2*jaw, -3.6*jaw),
            "Sip": (-0.29*x*purse, 0.9*corner, 3.1*purse)}


def complexion(x, y, depth):
    x = abs(x)
    color = mix(SKIN, (194, 119, 91), bell(x-24, 12)*bell(y-121, 10))
    color = mix(color, LID, 0.85*bell(x-18, 14)*bell(y-106, 8))
    color = mix(color, (114, 63, 46), 0.7*bell(x-6, 5)*bell(y-131, 2))
    # Beard density follows the jaw and sideburns, not the lighting.
    jaw = clamp((y-158+0.028*x*x)/12)*clamp((y-115)/19)
    chin = bell(x, 10)*bell(y-154, 2.4)
    fade = clamp((37-depth)/14)*clamp((y-112)/18)
    return mix(color, STUBBLE, max(jaw*0.84, chin*0.52, fade*0.59))


def hairline(a):
    return (70 + 31*(1-cos(a)) + 10*bell(cos(a)-0.2, 0.17)
            + 6*bell(sin(a)+0.53, 0.18) - 4*sin(a) + 0.65*sin(16*a))


def build_skin(mesh, rng):
    def skin(u, v):
        angle, y = tau*u, 40 + 131.5*v
        x = profile(y)[0]*sin(angle)
        z = surface(x, y, cos(angle) < 0)
        color = mix(complexion(x, y, z), HAIR, (hairline(angle)-y+1)/4)
        noise = rng.uniform(-2.3, 2.3) if y < 124 else rng.uniform(-5, 5)
        return (x, y, z), tuple(c+noise for c in color), expression(x, y) if z > 12 else {}

    mesh.patch(128, 120, skin, wrap=True)
    for side in (-1, 1):
        def nostril(u, v):
            a = u*tau
            x = side*(6.4 + 2.4*v*cos(a))
            y = 131.2 + 0.87*v*sin(a) - 0.5*v*cos(a)
            return (x, y, surface(x, y)+0.24), mix((45, 19, 15), LID, v**5), {}

        mesh.patch(16, 4, nostril, reverse=side > 0, wrap=True)
        # Individual short hairs break up the stubble edge around the jaw.
        for _ in range(1040):
            y = rng.uniform(118, 170)
            x = rng.uniform(0, 0.94*profile(y)[0])
            if y < 154-0.028*x*x + rng.uniform(-1, 10):
                continue
            x *= side
            length = rng.uniform(0.4, 1.05)

            def hair(u, v):
                px, py = x+0.13*u-side*0.4*v, y+length*v
                return (px, py, surface(px, py)+0.2), STUBBLE, expression(px, py)

            mesh.patch(1, 1, hair)


def build_eye(mesh, side):
    # The iris stays still under independently closing upper and lower lids.
    # All layers follow the same convex cornea, not a flat plane.
    def eye_point(u, dy):
        x = side*(18.8+9.1*u)
        y = 106.8 - 0.48*u + dy - 0.42*side
        z = surface(x, y) + 0.06 + 3.1*(1-u*u) - 0.044*dy*dy
        return x, y, z

    def white(u, v):
        t = 2*u-1
        return eye_point(t, (v-0.5)*6.6), mix((210, 202, 193), LID, t**4), {}

    mesh.patch(26, 8, white, reverse=side < 0)

    def iris(u, v):
        r = 3.94*v
        t = (r*cos(tau*u)-0.24)/9.1
        x, y, z = eye_point(t, r*sin(tau*u)+0.48*t-0.45)
        color = mix((24, 16, 17), (78, 45, 26), 0.52+0.46*sin(tau*u))
        if v < 0.48 or v > 0.88:
            color = (20, 14, 16)
        return (x, y, z+0.14+0.24*(1-v*v)), color, {}

    mesh.patch(32, 9, iris, reverse=side > 0, wrap=True)
    for cx, cy, size in [(-1.25, -1.45, 0.59), (0.64, -1.2, 0.25)]:
        def glint(u, v):
            x, y, z = eye_point((cx+size*v*cos(tau*u))*side/9.1, cy+size*v*sin(tau*u))
            return (x, y, z+0.48), (255, 250, 230), {}

        mesh.patch(10, 1, glint, reverse=True, wrap=True)
    for upper in (True, False):
        def lid(u, v):
            t = u*2-1
            arc = (1-t*t)**0.88
            edge = (-3.4 if upper else 2.32)*arc
            end = -8.5 if upper else 9.7
            dy = edge + (end-edge)*v
            x, y, z = eye_point(t, dy)
            z += 0.62 - 0.9*v*v - (1-arc)*v
            color = mix(LID, SKIN, v*1.8)
            if upper:
                color = mix(color, (100, 55, 43), 0.65*bell(v-0.54, 0.12))
            if v == 0:
                color = (34, 22, 22) if upper else (119, 66, 53)
            closed = (0.93*arc + (0.1 if upper else -0.1) - edge) * (1-v)
            _, _, closed_z = eye_point(t, dy+closed)
            return (x, y, z), color, {"Blink": (0, closed, closed_z-eye_point(t, dy)[2])}

        mesh.patch(32, 10, lid, reverse=upper == (side > 0))

    def brow(u, v):
        x = side*(1.7 + 33*u)
        y = 100.1-4.2*sin(0.92*pi*u)-1.35*u + (v-0.5)*6.4*sin(pi*u)**0.52 - 0.8*side
        y += 0.18*sin(u*122+v*3)
        z = surface(x, y)+0.42 + sin(pi*v)*sin(pi*u)*0.89
        color = mix(HAIR, SKIN, (2*v-1)**4+0.9*bell(u, 0.19)+0.13*sin(120*u+5*v))
        return (x, y, z), color, {"Smile": (0, -1.3*sin(pi*u), 0.13),
                                 "Blink": (0, 0.52, 0), "Yawn": (0, 1.6-2.1*u, 0)}

    mesh.patch(56, 8, brow, reverse=side < 0)


def build_mouth(mesh):
    def mouth(u, v):
        t = 2*u-1
        x = 15.8*t
        arch = (1-t*t)**0.8
        y = 145.4 - 2.4*t*t - 0.24*t
        gap = 0.24*arch
        # Pin the outer contour to the cheeks. Give the upper lip a cupid's
        # bow and the lower lip more volume, framing an inset mouth opening.
        if v < 0.5:
            a = v*2.5
            y -= (1-a)*arch*(3.7+1.22*bell(abs(x)-4, 2.6)) + gap
            color = mix((137, 76, 64), (165, 93, 77), sin(a*pi))
        else:
            a = (1-v)*2.5
            y += (1-a)*arch*5.3 + gap
            color = mix((162, 90, 77), (197, 122, 106), sin(a*pi))
        inside = 0.4 < v < 0.6
        if inside:
            y = 145.4 - 2.4*t*t - 0.24*t + (v-0.5)*10*gap
            color = (54, 21, 23)
        depth = surface(x, y)+0.26+arch*(0.61 if inside else 0.9*a+1.5*sin(pi*a))
        offsets = expression(x, y)
        # Narrow the corners with the jaw. Round the opening about its
        # midpoint, keeping the lip edges in contact at both corners.
        aperture = (1-t*t)**0.55
        offsets["Yawn"] = (-0.22*x, 3.8-2.4*arch+(clamp((v-0.4)*5)-0.5)*9.5*aperture,
                           -1.4*clamp((v-0.4)*5)*arch)
        offsets["Sip"] = (-0.27*x*arch, 1.4*t*t, 3.5*arch)
        return (x, y, depth), color, offsets

    mesh.patch(44, 20, mouth)
    for side in (-1, 1):
        def moustache(u, v):
            x = side*(0.15 + 20*u)
            y = 135.3 - 1.3*sin(pi*u) + 8*u**3 + v*(2.7+2.6*sin(pi*u))+0.25*sin(120*u-6*v)
            z = surface(x, y) + 0.4 + sin(pi*v)*0.63
            color = mix((48, 33, 30), SKIN, abs(v*2-1)**3 + u**8
                        + 0.23*sin(133*u-6*v) + 0.34*bell(u, 0.09))
            return (x, y, z), color, expression(x, y)

        mesh.patch(64, 8, moustache, reverse=side < 0)


def build_hair(mesh):
    def hair(u, v):
        a = tau*u
        # Asymmetric side part, temple fade, long back taper.
        line = hairline(a)
        y = 40.1 + (line-40.1)*v
        radius = profile(y)[0]
        x = radius*sin(a)
        depth = surface(x, y, cos(a) < 0)
        wave = 55*a + 41*v + 7*sin(3*a+4*v)
        ridge = 0.28*sin(wave) + 0.64*sin(wave*0.4) + 0.35*sin(7*a+8*v)
        volume = (3.9 + ridge + 4*bell(cos(a)-1, 0.42)) * (1-v**4)
        x += sin(a)*volume - 3.4*bell(y-60, 15)*(1-v**4)
        depth += cos(a)*volume
        y -= (4+0.48*ridge)*(1-v)
        color = mix((13, 12, 15), (44, 39, 42), 0.44+0.3*ridge)
        cap = clamp(v*10)
        return (x*cap, 35+(y-35)*cap, depth*cap), mix(color, SKIN, v**20*0.84), {}

    mesh.patch(192, 32, hair, wrap=True)

    # Sweep overlapping locks across the forehead, tapering into the side
    # part. Their roots and tips sit beneath the scalp shell.
    for i in range(6):
        def lock(u, v):
            a = 0.77 - (1.74+0.08*i)*u
            t = 0.88 - i*0.095 + 0.12*v - 0.14*sin(pi*u) + 0.052*sin(3*pi*u+i*0.7)
            (x, y, z), _, _ = hair(a/tau, t)
            relief = (2.3+0.28*cos(12*pi*v+5*u))*sin(pi*v)**0.65*sin(pi*u)-0.55
            color = mix((13, 12, 16), (37, 34, 40), 0.7*sin(pi*v)+0.17*cos(12*pi*v+5*u))
            return (x+relief*sin(a), y-0.48*relief, z+relief*cos(a)), color, {}

        mesh.patch(40, 12, lock, reverse=True)


def build(parent, convert):
    mesh = HeadMesh()
    build_skin(mesh, Random(37))
    build_hair(mesh)
    for side in (-1, 1):
        build_eye(mesh, side)
    build_mouth(mesh)
    return mesh.finish(parent, convert)
