"""Shapes from slices, for Blender Python. No spheres needed.

    import sys; sys.path.insert(0, "SKILL/scripts"); import shapes as S
    body = S.loft([S.ring((0, 0.00, 0.10), 0.20, 0.18),      # centre, half width (X), half depth (Y)
                   S.ring((0, 0.02, 0.45), 0.34, 0.30),
                   S.ring((0, 0.01, 0.80), 0.22, 0.20)], name="Body")
    wing = S.sweep([(0.3, 0, 0.8), (0.42, 0, 0.6), (0.45, 0, 0.4)], [(0.05, 0.10), (0.04, 0.11), (0.01, 0.04)], name="Wing")
    bell = S.revolve([(0, 0.3), (0.05, 0.28), (0.12, 0.02), (0.13, 0)], name="Bell")
    flap = S.extrude([(0, 0), (0.2, 0), (0.2, 0.15), (0, 0.15)], 0.02, name="Flap")     # outline in X/Z, depth along Y
    S.paint(body, "24305A"); S.shade(body, 60)

Rings are lists of points; you can bend, dent or open them yourself before you call loft().
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector


def _object(bm, name, fix=True):
    if fix:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def ring(centre, rx, ry, n=32, square=2.0, start=0.0, end=360.0):
    """Flat ring at centre: rx = half width in X, ry = half depth in Y. square > 2 gives rounder corners of a box.
    start/end in degrees (0 = +X, 90 = +Y, 270 = the front) make an open ring, for a coat that is open in front."""
    c, pts = Vector(centre), []
    full = abs(end - start) >= 359.9
    for i in range(n):
        a = math.radians(start + (end - start) * i / (n if full else n - 1))
        x, y = math.cos(a), math.sin(a)
        e = 2.0 / square
        pts.append(c + Vector((math.copysign(abs(x) ** e, x) * rx, math.copysign(abs(y) ** e, y) * ry, 0)))
    return pts


def loft(rings, name="Loft", closed=True, cap=True, thickness=0.0):
    """Skin over rings with the same number of points. closed=False for open rings. thickness = cloth thickness in metres."""
    assert len({len(r) for r in rings}) == 1, "all rings need the same number of points"
    bm = bmesh.new()
    rows = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rows[0])
    for a, b in zip(rows, rows[1:]):
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if closed and cap and not thickness:
        bm.faces.new(list(reversed(rows[0])))
        bm.faces.new(rows[-1])
    ob = _object(bm, name)
    if thickness:
        m = ob.modifiers.new("Thickness", "SOLIDIFY")
        m.thickness, m.offset = thickness, 0
    return ob


def sweep(path, radii, n=12, name="Sweep", up=(0, 1, 0)):
    """Tube along a path. radii: one number or (side, up) per point, for flat things like wings and straps."""
    P = [Vector(p) for p in path]
    rings, side = [], None
    for i, p in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        if side is None:
            side = t.cross(Vector(up))
            side = side.normalized() if side.length > 1e-4 else t.orthogonal().normalized()
        side = (side - t * side.dot(t)).normalized()
        u = t.cross(side)
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        a, b = r if isinstance(r, (list, tuple)) else (r, r)
        rings.append([p + side * math.cos(k * math.tau / n) * a + u * math.sin(k * math.tau / n) * b for k in range(n)])
    return loft(rings, name)


def revolve(profile, n=32, name="Revolve", at=(0, 0, 0)):
    """Turn a profile [(radius, z), ...] around Z."""
    return loft([ring((at[0], at[1], at[2] + z), max(r, 1e-4), max(r, 1e-4), n) for r, z in profile], name)


def extrude(outline, depth, name="Extrude", at=(0, 0, 0), bevel=0.0):
    """Outline [(x, z), ...] in the front view, pushed along Y by depth (centred)."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((x + at[0], at[1] - depth / 2, z + at[2])) for x, z in outline])
    new = bmesh.ops.extrude_face_region(bm, geom=[f])["geom"]
    bmesh.ops.translate(bm, verts=[v for v in new if isinstance(v, bmesh.types.BMVert)], vec=(0, depth, 0))
    ob = _object(bm, name)
    if bevel:
        m = ob.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments = bevel, 2
    return ob


def mirror_x(ob, name=None):
    """A copy on the other side (x -> -x)."""
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = name or ob.name + "_mirror"
    c.data.transform(Matrix.Scale(-1, 4, (1, 0, 0)) @ ob.matrix_world)
    c.matrix_world = Matrix()
    c.data.flip_normals()
    bpy.context.scene.collection.objects.link(c)
    return c


def paint(ob, hexcolor, rough=0.8, name=None):
    """One plain material from an sRGB hex value."""
    h = hexcolor.lstrip("#")
    lin = [(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))]
    key = name or f"M_{h}_{int(rough * 100)}"
    m = bpy.data.materials.get(key) or bpy.data.materials.new(key)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*lin, 1)
    b.inputs["Roughness"].default_value = rough
    m.diffuse_color = (*lin, 1)
    ob.data.materials.clear()
    ob.data.materials.append(m)
    return m


def shade(ob, angle=60):
    """Smooth, but edges sharper than angle (degrees) stay hard."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(angle))
    bm.to_mesh(ob.data)
    bm.free()
