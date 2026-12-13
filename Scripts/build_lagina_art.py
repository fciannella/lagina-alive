"""Reproducible carved architecture. Run with Blender --background --python this_file.

Metres, Z up. Photo-inspired restorations, not photogrammetric replicas.
Exports FBX assets for Unreal and a source .blend into ArtSource/Lagina.
"""

import math
import os
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "ArtSource/Lagina"
OUT.mkdir(parents=True, exist_ok=True)
ONLY = os.environ.get("LAGINA_ART_ONLY", "").split(",")
PI = math.pi
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.context.scene.unit_settings.system = "METRIC"
bpy.context.scene.unit_settings.scale_length = 1

stone = bpy.data.materials.new("Lagina_Marble")
stone.diffuse_color = (0.71, 0.68, 0.60, 1)
stone.use_nodes = True
stone.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (
    0.71,
    0.68,
    0.60,
    1,
)
stone.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value = 0.72


class Mesh:
    def __init__(self):
        self.v, self.f, self.smooth = [], [], []

    def add(self, verts, faces, smooth=True):
        start = len(self.v)
        self.v.extend(verts)
        self.f.extend(tuple(start + i for i in face) for face in faces)
        self.smooth.extend([smooth] * len(faces))

    def box(self, c, size):
        x, y, z = c
        a, b, d = (v / 2 for v in size)
        self.add(
            [
                (x + sx * a, y + sy * b, z + sz * d)
                for sz in (-1, 1)
                for sy in (-1, 1)
                for sx in (-1, 1)
            ],
            [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)],
            False,
        )

    def ellipsoid(self, c, size, segments=16, rings=10):
        verts = []
        faces = []
        for j in range(rings + 1):
            a = PI * j / rings
            for i in range(segments):
                b = 2 * PI * i / segments
                verts.append(
                    tuple(
                        c[k] + size[k] * v
                        for k, v in enumerate(
                            (math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a))
                        )
                    )
                )
        for j in range(rings):
            for i in range(segments):
                a = j * segments + i
                b = j * segments + (i + 1) % segments
                faces.append((a, b, b + segments, a + segments))
        self.add(verts, faces)

    def tube(self, points, radius=0.015, sides=8, taper=False):
        points = [Vector(p) for p in points]
        verts = []
        faces = []
        for i, p in enumerate(points):
            tangent = (points[min(i + 1, len(points) - 1)] - points[max(0, i - 1)]).normalized()
            ref = Vector((0, 0, 1)) if abs(tangent.z) < 0.92 else Vector((0, 1, 0))
            u = tangent.cross(ref).normalized()
            v = tangent.cross(u).normalized()
            r = radius * (1 - 0.7 * i / max(1, len(points) - 1)) if taper else radius
            for k in range(sides):
                a = 2 * PI * k / sides
                verts.append(tuple(p + r * (math.cos(a) * u + math.sin(a) * v)))
        for j in range(len(points) - 1):
            for i in range(sides):
                a = j * sides + i
                b = j * sides + (i + 1) % sides
                faces.append((a, b, b + sides, a + sides))
        faces.extend(
            [
                tuple(reversed(range(sides))),
                tuple((len(points) - 1) * sides + i for i in range(sides)),
            ]
        )
        self.add(verts, faces)

    def lathe(self, profile, sides=96, flutes=0, depth=0.025, entasis=False, flute_start=0):
        verts = []
        faces = []
        lo, hi = profile[0][1], profile[-1][1]
        for r, z in profile:
            t = (z - lo) / max(hi - lo, 0.001)
            fade = max(0, min(1, (t - flute_start) * 40, (1 - t) * 20))
            for i in range(sides):
                a = 2 * PI * i / sides
                rr = r - depth * (0.5 + 0.5 * math.cos(flutes * a)) * fade if flutes else r
                verts.append((rr * math.cos(a), rr * math.sin(a), z))
        for j in range(len(profile) - 1):
            for i in range(sides):
                a = j * sides + i
                b = j * sides + (i + 1) % sides
                faces.append((a, b, b + sides, a + sides))
        faces.extend(
            [
                tuple(reversed(range(sides))),
                tuple((len(profile) - 1) * sides + i for i in range(sides)),
            ]
        )
        self.add(verts, faces)

    def transformed(self, other, fn):
        self.add([fn(v) for v in other.v], other.f)
        self.smooth[-len(other.f) :] = other.smooth

    def finish(self, name, bevel=0):
        data = bpy.data.meshes.new(name)
        data.from_pydata(self.v, [], self.f)
        data.update()
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        data.materials.append(stone)
        for p, s in zip(data.polygons, self.smooth):
            p.use_smooth = s
        # Closed ornaments get consistent exterior normals, including the flute end caps.
        bm = bmesh.new()
        bm.from_mesh(data)
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.00001)
        bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=0.00001)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(data)
        bm.free()
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        if bevel:
            mod = obj.modifiers.new("Dressed stone arrises", "BEVEL")
            mod.width = bevel
            mod.segments = 2
            mod.limit_method = "ANGLE"
            mod.angle_limit = 0.7
            bpy.ops.object.modifier_apply(modifier=mod.name)
        triangulate = obj.modifiers.new("Triangulated export", "TRIANGULATE")
        bpy.ops.object.modifier_apply(modifier=triangulate.name)
        if name.startswith("SM_FriezeRestored_"):
            # Resolve the carving on a finer grid, then spend triangles where
            # the surface bends. Flat marble backing needs very few vertices.
            # This keeps the refined meshes below the first pass's triangle
            # count rather than doubling the Mac's geometry workload.
            reduce = obj.modifiers.new("Adaptive relief surface", "DECIMATE")
            reduce.ratio = .42
            reduce.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=reduce.name)
        # Face-projected UVs supply well-conditioned tangent bases. The stone
        # shader itself uses world coordinates, avoiding visible texture seams.
        data = obj.data
        bm = bmesh.new()
        bm.from_mesh(data)
        tiny = [f for f in bm.faces if f.calc_area() < 1e-8]
        if tiny:
            bmesh.ops.delete(bm, geom=tiny, context="FACES")
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(data)
        bm.free()
        data.update()
        uv = data.uv_layers.new(name="StoneCoordinates")
        for face in data.polygons:
            dominant = max(range(3), key=lambda i: abs(face.normal[i]))
            axes = [i for i in range(3) if i != dominant]
            for loop in face.loop_indices:
                p = data.vertices[data.loops[loop].vertex_index].co
                uv.data[loop].uv = (p[axes[0]], p[axes[1]])
        if ONLY != [""] and name not in ONLY:
            return obj
        bpy.ops.export_scene.fbx(
            filepath=str(OUT / (name + ".fbx")),
            use_selection=True,
            object_types={"MESH"},
            apply_unit_scale=True,
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_mesh_modifiers=True,
            add_leaf_bones=False,
            bake_anim=False,
        )
        print(
            f"LAGINA ASSET {name}: {len(obj.data.vertices)} vertices, {len(obj.data.polygons)} triangles"
        )
        return obj


# These recipes are also used by the small gateway, with separate measured proportions.
sys.path.insert(0, str(ROOT / "Scripts"))
from lagina_sculpture import acanthus as leaf, south_column


def rosette(mesh, c, radius=0.24, petals=8, depth=0.055, rotation=0):
    for k in range(petals):
        a = k * 2 * PI / petals + rotation
        verts = []
        faces = []
        U, V = 10, 14
        for j in range(V + 1):
            t = j / V
            for i in range(U + 1):
                u = -1 + 2 * i / U
                along = radius * (0.09 + 0.91 * t)
                across = radius * 0.22 * math.sin(PI * t) ** 0.7 * u
                z = (
                    c[2]
                    + math.sin(PI * t)
                    * (depth * (1 - 0.6 * u * u) + 0.004 * math.cos(u * PI * 2))
                )
                verts.append(
                    (
                        c[0] + along * math.cos(a) - across * math.sin(a),
                        c[1] + along * math.sin(a) + across * math.cos(a),
                        z,
                    )
                )
        for j in range(V):
            for i in range(U):
                n = j * (U + 1) + i
                faces.append((n, n + 1, n + U + 2, n + U + 1))
        # A closed petal preserves outward normals through FBX import and LOD reduction.
        count = len(verts)
        closed_faces = list(faces) + [tuple(count + i for i in reversed(f)) for f in faces]
        perimeter = (
            list(range(U + 1))
            + [j * (U + 1) + U for j in range(1, V + 1)]
            + [V * (U + 1) + i for i in range(U - 1, -1, -1)]
            + [j * (U + 1) for j in range(V - 1, 0, -1)]
        )
        for i, a in enumerate(perimeter):
            b = perimeter[(i + 1) % len(perimeter)]
            closed_faces.append((a, a + count, b + count, b))
        mesh.add(verts + [(x, y, z - 0.012) for x, y, z in verts], closed_faces)
    mesh.ellipsoid((c[0], c[1], c[2] + 0.026), (radius * 0.16, radius * 0.16, depth * 0.7), 16, 8)


def column(name, h, r, order):
    m = Mesh()
    base = 0.5 if h > 6 else 0.24
    cap = 1.1 if order == "corinthian" else (0.68 if order == "ionic" else 0.40)
    m.box((0, 0, 0.07), (r * 2.9, r * 2.9, 0.14))
    if order == "ionic":
        # Ephesus-type base: paired scotiae below the upper torus. The order is
        # documented at the pronaos; this profile is an interpretive restoration.
        m.lathe([(r*1.34,.14),(r*1.35,.18),(r*1.16,.20),
                 (r*1.10,.25),(r*1.18,.28),(r*1.23,.29),
                 (r*1.12,.32),(r*1.10,.36),(r*1.19,.39),
                 (r*1.30,.41),(r*1.34,.44),(r*1.27,.48),(r,base)])
    else:
        m.lathe(
            [
                (r * 1.35, 0.14),
                (r * 1.39, 0.18),
                (r * 1.31, 0.23),
                (r * 1.18, 0.25),
                (r * 1.11, 0.30),
                (r * 1.13, 0.35),
                (r * 1.27, 0.39),
                (r * 1.30, 0.43),
                (r * 1.18, 0.47),
                (r, base),
            ]
            if h > 6
            else [(r * 1.35, 0.10), (r * 1.4, 0.14), (r * 1.2, 0.2), (r, base)]
        )
    shaft_top = h - cap
    profile = []
    for j in range(65):
        t = j / 64
        rr = r * (1 - 0.16 * t + 0.028 * math.sin(PI * t))
        profile.append((rr, base + (shaft_top - base) * t))
    m.lathe(
        profile, 240 if h > 6 else 160, 24 if order != "doric" else 20,
        0.032 if h > 6 else 0.019,
        # Gider's north-stoa elevation and the excavation description show a
        # smooth lower shaft. The transition height is scaled from that drawing.
        flute_start=0.30 if order == "doric" else 0,
    )
    m.lathe(
        [
            (r * 0.85, shaft_top - 0.025),
            (r * 0.99, shaft_top),
            (r, shaft_top + 0.045),
            (r * 0.90, shaft_top + 0.075),
        ]
    )
    if order == "corinthian":
        m.lathe(
            [
                (r * 0.74, shaft_top + 0.05),
                (r * 0.80, shaft_top + 0.2),
                (r * 0.91, shaft_top + 0.5),
                (r * 1.04, h - 0.25),
            ],
            96,
        )
        for row in range(2):
            for i in range(8):
                leaf(
                    m,
                    2 * PI * i / 8 + row * PI / 8,
                    shaft_top + 0.04 + row * 0.30,
                    0.58 if row == 0 else 0.67,
                    0.20 if row == 0 else 0.23,
                    r * 0.88 + row * 0.045,
                )
        for k in range(4):
            a = k * PI / 2 + PI / 4
            for side in (-1, 1):
                pts = []
                for i in range(65):
                    t = i / 64
                    theta = side * (1.6 * PI * t - 0.5 * PI)
                    rr = 0.17 * (1 - t) + 0.018
                    tang = side * 0.23 + rr * math.cos(theta)
                    rad = 0.47 + 0.10 * t
                    pts.append(
                        (
                            rad * math.cos(a) - tang * math.sin(a),
                            rad * math.sin(a) + tang * math.cos(a),
                            h - 0.29 + rr * math.sin(theta),
                        )
                    )
                m.tube(pts, 0.027, 14)
                # Fluted cauliculus grows out of the upper acanthus row into
                # the corner volute; its two calyx leaves support the scroll.
                stem=[]
                for j in range(25):
                    t=j/24;rad=.44+.11*t;tan=side*(.07+.16*t)
                    stem.append((rad*math.cos(a)-tan*math.sin(a),rad*math.sin(a)+tan*math.cos(a),shaft_top+.47+.34*t))
                m.tube(stem,.025,12)
                leaf(m,a+side*.14,shaft_top+.44,.30,.085,.44)
        # Curved abacus: concave sides and projecting corners, not a square slab.
        outline = []
        for side in range(4):
            a = side * PI / 2
            for i in range(13):
                y = -0.67 + 1.34 * i / 13
                x = 0.67 - 0.14 * (1 - (y / 0.67) ** 2)
                outline.append(
                    (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))
                )
        n = len(outline)
        verts = [(x, y, z) for z in (h - 0.15, h) for x, y in outline]
        faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [
            (i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)
        ]
        m.add(verts, faces, False)
        for k in range(4):
            flower = Mesh()
            rosette(flower, (0, 0, 0), 0.10, 6, 0.027)
            a = k * PI / 2
            m.transformed(
                flower,
                lambda p, a=a: (
                    (0.57 + p[2]) * math.cos(a) - p[0] * math.sin(a),
                    (0.57 + p[2]) * math.sin(a) + p[0] * math.cos(a),
                    h - 0.07 + p[1],
                ),
            )
    elif order == "ionic":
        m.lathe(
            [
                (r * 0.9, shaft_top + 0.05),
                (r * 1.2, shaft_top + 0.13),
                (r * 1.3, shaft_top + 0.25),
                (r * 1.1, shaft_top + 0.33),
            ]
        )
        for side in (-1, 1):
            for front in (-1, 1):
                pts = []
                for i in range(97):
                    t = i / 96
                    a = 2.4 * PI * t
                    rr = 0.24 * (1 - t) + 0.012
                    pts.append(
                        (
                            side * (0.39 + rr * math.cos(a)),
                            front * 0.28,
                            h - 0.31 + rr * math.sin(a),
                        )
                    )
                m.tube(pts, 0.032, 10)
        for i in range(24):
            a = 2 * PI * i / 24
            m.ellipsoid(
                (r * 1.13 * math.cos(a), r * 1.13 * math.sin(a), shaft_top + 0.20),
                (0.035, 0.035, 0.07),
                12,
                8,
            )
        m.box((0, 0, h - 0.055), (r * 3.5, r * 2.3, 0.11))
    else:
        m.lathe(
            [
                (r * 0.84, shaft_top),
                (r * 0.87, shaft_top + 0.08),
                (r * 1.08, shaft_top + 0.18),
                (r * 1.24, h - 0.12),
            ],
            80,
        )
        m.box((0, 0, h - 0.06), (r * 2.8, r * 2.8, 0.12))
    return m.finish(name, 0.004)


column("SM_Corinthian", 8.4, 0.45, "corinthian")
column("SM_Ionic", 8.4, 0.40, "ionic")
column("SM_StoaColumn", 4.8, 0.30, "doric")
south_column(Mesh)


def frame(m, size, z, width, depth):
    for side in (-1, 1):
        m.box((0, side * (size - width) / 2, z), (size, width, depth))
        m.box((side * (size - width) / 2, 0, z), (width, size - 2 * width, depth))


for variant in range(8):
    m = Mesh()
    m.box((0, 0, -0.045), (1.18, 1.18, 0.07))
    for size, z, width, depth in [
        (1.18, 0.055, 0.07, 0.13),
        (1.04, 0.025, 0.045, 0.07),
        (0.93, 0.012, 0.035, 0.045),
        (0.84, 0.002, 0.025, 0.025),
    ]:
        frame(m, size, z, width, depth)
    for side in (-1, 1):
        for j in range(15):
            x = -0.43 + j * 0.0614
            m.ellipsoid((x, side * 0.455, 0.037), (0.017, 0.014, 0.014), 8, 6)
            m.ellipsoid((side * 0.455, x, 0.037), (0.014, 0.017, 0.014), 8, 6)
    if variant in (0, 1):
        rosette(m, (0, 0, 0.0), 0.33, 8 if variant == 0 else 12, 0.085)
        if variant == 1:
            rosette(m, (0, 0, 0.045), 0.17, 8, 0.05, PI / 8)
    elif variant == 2:  # Lyre / kithara, from IMG_2799.
        m.ellipsoid((0, -0.17, 0.025), (0.18, 0.115, 0.045), 24, 12)
        for s in (-1, 1):
            m.tube(
                [
                    (s * (0.12 + 0.07 * math.sin(PI * t)), -0.17 + 0.44 * t, 0.05)
                    for t in [i / 30 for i in range(31)]
                ],
                0.027,
                10,
            )
        m.tube([(-0.18, 0.23, 0.05), (0.18, 0.23, 0.05)], 0.027, 10)
        for i in range(7):
            x = -0.10 + i * 0.0333
            m.tube([(x, -0.16, 0.065), (x, 0.23, 0.065)], 0.007, 6)
    elif variant == 3:  # Stemmed ritual cup, from IMG_2799.
        for i in range(25):
            y = -0.06 + i * 0.012
            w = 0.04 + 0.17 * math.sqrt(i / 24)
            m.tube([(-w, y, 0.025), (0, y, 0.07), (w, y, 0.025)], 0.009, 6)
        m.tube([(0, -0.27, 0.04), (0, -0.04, 0.04)], 0.025, 12)
        m.tube([(-0.13, -0.27, 0.04), (0.13, -0.27, 0.04)], 0.025, 12)
        for s in (-1, 1):
            m.tube(
                [
                    (s * (0.18 + 0.07 * math.sin(PI * t)), 0.17 - 0.23 * t, 0.035)
                    for t in [i / 30 for i in range(31)]
                ],
                0.017,
                8,
            )
    elif variant == 4:  # Three-armed spiral rosette, IMG_2800.
        for k in range(3):
            pts = []
            for i in range(81):
                t = i / 80
                a = k * 2 * PI / 3 + 2.2 * PI * t
                r = 0.31 * (1 - t) + 0.02
                pts.append((r * math.cos(a), r * math.sin(a), 0.035 + 0.015 * math.sin(PI * t)))
            m.tube(pts, 0.025, 8, True)
    elif variant == 5:  # A shallow mask relief; not a scan of the original.
        m.ellipsoid((0, 0, 0.008), (0.16, 0.23, 0.057), 32, 20)
        m.ellipsoid((0, -0.015, 0.065), (0.029, 0.075, 0.04), 20, 12)
        for s in (-1, 1):
            m.ellipsoid((s * 0.083, -0.06, 0.053), (0.048, 0.07, 0.017), 16, 10)
            m.tube(
                [
                    (s * (0.03 + 0.10 * t), 0.061 + 0.016 * math.sin(PI * t), 0.061)
                    for t in [i / 12 for i in range(13)]
                ],
                0.012,
                8,
            )
            m.tube(
                [
                    (s * (0.03 + 0.10 * t), 0.037 - 0.012 * math.sin(PI * t), 0.061)
                    for t in [i / 12 for i in range(13)]
                ],
                0.009,
                8,
            )
        m.tube([(-0.05, -0.12, 0.055), (0, -0.13, 0.07), (0.05, -0.12, 0.055)], 0.009, 8)
        for i in range(13):
            a = 0.10 + PI * i / 12
            m.tube(
                [
                    (0.17 * math.cos(a), 0.12 + 0.11 * math.sin(a), 0.04),
                    (0.15 * math.cos(a), 0.09 + 0.09 * math.sin(a), 0.075),
                ],
                0.024,
                8,
            )
    elif variant == 6:  # Circular shield / phiale and radial ribs.
        for r in (0.10, 0.23, 0.27):
            m.tube(
                [
                    (r * math.cos(a * 2 * PI / 64), r * math.sin(a * 2 * PI / 64), 0.025)
                    for a in range(65)
                ],
                0.012,
                8,
            )
        m.ellipsoid((0, 0, 0.025), (0.09, 0.09, 0.05), 24, 14)
        for k in range(24):
            a = k * 2 * PI / 24
            m.tube(
                [
                    (0.12 * math.cos(a), 0.12 * math.sin(a), 0.027),
                    (0.22 * math.cos(a), 0.22 * math.sin(a), 0.027),
                ],
                0.006,
                5,
            )
    else:
        for k in range(5):
            a = k * 2 * PI / 5
            rosette(m, (0.19 * math.cos(a), 0.19 * math.sin(a), 0.006), 0.12, 6, 0.035)
        rosette(m, (0, 0, 0.025), 0.105, 8, 0.035)
    m.finish(f"SM_Coffer_{variant}", 0.003)

# Continuous anthemion band informed by the preserved palmettes of IMG_2807.
m = Mesh()
m.box((0, 0, -0.035), (1.2, 0.75, 0.07))
for s in (-1, 1):
    for k in range(7):
        a = -PI * 0.4 + k * PI * 0.8 / 6
        points = []
        for i in range(25):
            t = i / 24
            points.append(
                (
                    s * 0.30 + math.sin(a) * 0.21 * t,
                    -0.19 + math.cos(a) * 0.43 * t,
                    0.025 + 0.03 * math.sin(PI * t),
                )
            )
        m.tube(points, 0.024, 9, True)
    for k in (-1, 1):
        m.tube(
            [
                (
                    s * 0.30 + k * (0.21 * (1 - t) * math.cos(t * PI * 2)),
                    -0.13 + 0.17 * (1 - t) * math.sin(t * PI * 2),
                    0.024,
                )
                for t in [i / 64 for i in range(65)]
            ],
            0.014,
            8,
        )
for y in (-0.34, 0.34):
    m.tube([(-0.60, y, 0.02), (0.60, y, 0.02)], 0.018, 8)
m.finish("SM_Anthemion", 0.003)

# Egg-and-dart moulding, a repeated 1.2-m architectural strip.
m = Mesh()
m.box((0, 0, -0.02), (1.2, 0.14, 0.04))
for i in range(8):
    x = -0.525 + i * 0.15
    m.ellipsoid((x, 0, 0.025), (0.038, 0.053, 0.027), 16, 10)
    m.tube(
        [(x + 0.065, -0.055, 0.02), (x + 0.075, 0.055, 0.02), (x + 0.085, -0.055, 0.02)], 0.009, 6
    )
m.finish("SM_EggDart", 0.002)

# An olive silhouette made of branches and individual bent leaves, not spheres.
rng = random.Random(271026)
wood = Mesh()
foliage = Mesh()
wood.tube(
    [(0.12 * math.sin(i * 0.45), 0.09 * math.sin(i * 0.7), i * 0.25) for i in range(15)],
    0.19,
    12,
    True,
)
tips = []
for k in range(9):
    a = k * 2 * PI / 9
    z = 1.9 + (k % 3) * 0.45
    end = Vector((1.85 * math.cos(a), 1.85 * math.sin(a), 4.3 + (k % 3) * 0.35))
    start = Vector((0, 0, z))
    pts = []
    for i in range(21):
        t = i / 20
        p = start.lerp(end, t)
        p.z += 0.35 * math.sin(PI * t)
        pts.append(tuple(p))
    wood.tube(pts, 0.085, 9, True)
    for side in (-1, 1):
        tip = end + Vector((side * 0.60 * math.cos(a + 0.8), side * 0.60 * math.sin(a + 0.8), 0.30))
        wood.tube([tuple(Vector(pts[13]).lerp(tip, i / 12)) for i in range(13)], 0.035, 7, True)
        tips.append(tip)
for tip in tips:
    for i in range(300):
        c = tip + Vector((rng.gauss(0, 0.47), rng.gauss(0, 0.47), rng.gauss(0, 0.36)))
        a = rng.random() * 2 * PI
        b = rng.uniform(-0.7, 0.7)
        along = Vector((math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), math.sin(b)))
        across = Vector((-math.sin(a), math.cos(a), 0))
        normal = along.cross(across)
        length = rng.uniform(0.09, 0.17)
        width = length * 0.15
        pts = [
            tuple(c + along * x + across * y + normal * z)
            for x, y, z in [
                (-length / 2, 0, 0),
                (-length * 0.15, -width, 0),
                (-length * 0.15, 0, 0.012),
                (-length * 0.15, width, 0),
                (length / 2, 0, -0.008),
            ]
        ]
        foliage.add(
            pts + [tuple(Vector(p) - normal * 0.0015) for p in pts],
            [
                (0, 1, 2),
                (0, 2, 3),
                (1, 4, 2),
                (2, 4, 3),
                (7, 6, 5),
                (8, 7, 5),
                (7, 9, 6),
                (8, 9, 7),
                (0, 5, 6, 1),
                (1, 6, 9, 4),
                (4, 9, 8, 3),
                (3, 8, 5, 0),
            ],
            False,
        )
wood.finish("SM_OliveWood")
foliage.finish("SM_OliveLeaves")

sys.path.insert(0, str(ROOT / "Scripts"))
from lagina_reliefs import build as build_reliefs
build_reliefs(Mesh, rosette)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "LaginaArchitecture.blend"), compress=True)
print("LAGINA ART EXPORT COMPLETE")
