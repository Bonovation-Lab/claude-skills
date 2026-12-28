"""Render the open .blend: outlines in the exact pixel window of the drawing, plus normal views.

  blender -b model.blend --python shoot.py -- --out DIR [--ref TRACE_DIR] [--views front,side,back,q34] [--size 900]

The model faces -Y, Z up, metres. side = its right side, facing image-right. Nothing in the .blend is saved.
"""
import glob
import json
import math
import os
import sys

import bpy
from mathutils import Vector

A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(k, d=None):
    return A[A.index(k) + 1] if k in A else d


OUT, REF, SIZE = os.path.abspath(arg("--out", "render")), arg("--ref"), int(arg("--size", 900))
VIEWS = [v for v in arg("--views", "q34").split(",") if v]
# where the camera stands, as (direction, height angle)
WHERE = {"front": ((0, -1), 0), "side": ((-1, 0), 0), "back": ((0, 1), 0), "left": ((1, 0), 0), "q34": ((-0.55, -0.83), 14)}
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
objs = [o for o in sc.objects if o.type in {"MESH", "CURVE", "CURVES", "FONT", "META"} and not o.hide_render]
for o in list(sc.objects):
    if o.type in {"LIGHT", "CAMERA"}:
        bpy.data.objects.remove(o, do_unlink=True)
cam = bpy.data.objects.new("ShootCam", bpy.data.cameras.new("ShootCam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
cam.data.clip_end = 500
r = sc.render
r.image_settings.file_format, r.image_settings.color_mode, r.film_transparent = "PNG", "RGBA", True
r.resolution_percentage = 100


def bounds():
    dg = bpy.context.evaluated_depsgraph_get()
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.evaluated_get(dg).bound_box]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])


def look(view, target):
    (x, y), up = WHERE[view]
    e = math.radians(up)
    d = Vector((x, y, 0)).normalized() * math.cos(e) + Vector((0, 0, math.sin(e)))
    cam.location = Vector(target) + d * 50
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()


def shot(name, w, h):
    r.resolution_x, r.resolution_y, r.filepath = w, h, os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)
    print("SHOOT", r.filepath)


if REF:
    r.engine = "BLENDER_WORKBENCH"
    s = sc.display.shading
    s.light, s.color_type, s.single_color = "FLAT", "SINGLE", (1, 1, 1)
    s.show_object_outline = s.show_cavity = s.show_shadows = False
    sc.display.render_aa = "OFF"
    for f in sorted(glob.glob(os.path.join(REF, "*.json"))):
        c = json.load(open(f))
        if c["view"] not in WHERE:
            continue
        (x, y), _ = WHERE[c["view"]]
        w, h, m = *c["size"], c["m_per_px"]
        right = Vector((-y, x, 0))
        cam.data.ortho_scale = max(w, h) * m
        look(c["view"], right * (w / 2 - c["axis_col"]) * m + Vector((0, 0, (c["ground_row"] - h / 2) * m)))
        shot(f"sil_{c['view']}.png", w, h)

if VIEWS:
    names = [e.identifier for e in r.bl_rna.properties["engine"].enum_items]
    r.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in names else "BLENDER_EEVEE"
    sc.view_settings.view_transform = "Standard"
    if sc.world is None:
        sc.world = bpy.data.worlds.new("W")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value, bg.inputs[1].default_value = (0.75, 0.82, 0.95, 1), 0.55
    lo, hi = bounds()
    mid, size = (lo + hi) / 2, (hi - lo).length
    rig = bpy.data.objects.new("Rig", None)
    sc.collection.objects.link(rig)
    for power, rot in ((3.0, (50, 0, -35)), (0.9, (65, 0, 60)), (1.6, (-55, 0, 20))):
        l = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        l.data.energy, l.data.angle = power, 0.15
        l.rotation_euler = [math.radians(v) for v in rot]
        l.parent = rig
        sc.collection.objects.link(l)
    cam.data.ortho_scale = max(hi.z - lo.z, hi.x - lo.x, hi.y - lo.y) * 1.12
    for v in VIEWS:
        look(v, mid)
        (x, y), _ = WHERE[v]
        rig.rotation_euler[2] = math.atan2(x, -y)      # the light comes along, so every view is lit the same way
        shot(f"view_{v}.png", SIZE, SIZE)

dg = bpy.context.evaluated_depsgraph_get()
tris = sum(len(o.evaluated_get(dg).data.loop_triangles) if o.type == "MESH" else 0 for o in objs)
print("SHOOT " + json.dumps({"objects": len(objs), "triangles": tris}))
