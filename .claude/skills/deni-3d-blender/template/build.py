"""DENI 3D Blender: the whole film as ONE reproducible Python script. Blender runs headless, nobody touches the UI.

  blender -b -P build.py -- --stills 1,60,119 --scale 50      # test stills at half resolution -> out/stills/
  blender -b -P build.py -- --render                          # full PNG sequence -> out/frames/
  blender -b -P build.py -- --save out/scene.blend            # save the scene to open it in Blender and look around

Everything is driven by timeline.json (shots, camera keys, light per shot, word times). Change the story there and in
build_world(); the render settings, camera grammar and checks stay. Demo (4 s): a yurt on the steppe, the sun drops from
day to golden hour while the camera makes one continuous push-in from wide to the door.
"""
import bpy, json, math, os, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
arg = lambda k, d=None: argv[argv.index(k) + 1] if k in argv and argv.index(k) + 1 < len(argv) else d
TL = json.load(open(os.path.join(HERE, "timeline.json"), encoding="utf-8"))
FPS, TOTAL = TL["fps"], TL["frames"]


# ---------------------------------------------------------------- helpers
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.fps = FPS; s.frame_start = 1; s.frame_end = TOTAL
    s.render.resolution_x, s.render.resolution_y = TL["width"], TL["height"]
    engines = [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    s.render.engine = next(e for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES") if e in engines) \
        if TL.get("engine", "eevee") == "eevee" else "CYCLES"
    vt = [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items]
    s.view_settings.view_transform = "AgX" if "AgX" in vt else "Filmic"
    return s


def material(name, color, rough=0.6, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")   # by type: names are localised
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def bevel(o, w=0.03, seg=3):
    mod = o.modifiers.new("Bevel", "BEVEL"); mod.width = w; mod.segments = seg; mod.limit_method = "ANGLE"
    return o


def add(op, mat=None, **kw):
    op(**kw); o = bpy.context.active_object
    if mat: o.data.materials.append(mat)
    return o


def srgb(h):  # "#rrggbb" -> linear RGB for Blender colour inputs
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def smooth(u):
    u = max(0.0, min(1.0, u)); return u * u * u * (u * (u * 6 - 15) + 10)


# ---------------------------------------------------------------- world (replace with your story)
def build_world():
    felt, wood, door = material("felt", srgb("#e9dcc3"), 0.9), material("wood", srgb("#8a5a32"), 0.7), material("door", srgb("#b23a2a"), 0.5)
    ground = add(bpy.ops.mesh.primitive_plane_add, material("steppe", srgb("#b59a5c"), 0.95), size=6000)
    # yurt: lattice wall (cylinder), dome (cone), crown ring, door: real modelled forms with bevels, not a flat card
    wall = bevel(add(bpy.ops.mesh.primitive_cylinder_add, felt, radius=3, depth=2, vertices=48, location=(0, 0, 1)), 0.05)
    roof = bevel(add(bpy.ops.mesh.primitive_cone_add, felt, radius1=3.15, radius2=0.6, depth=1.6, vertices=48, location=(0, 0, 2.8)), 0.04)
    crown = add(bpy.ops.mesh.primitive_torus_add, wood, major_radius=0.62, minor_radius=0.08, location=(0, 0, 3.6))
    dr = bevel(add(bpy.ops.mesh.primitive_cube_add, door, size=1, location=(0, -3.02, 0.8)), 0.02)
    dr.scale = (0.9, 0.08, 1.6)
    for o in (wall, roof, crown, dr):
        bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.object.shade_smooth() if o is not dr else None
    # far hills give depth and a horizon line
    for i, (x, y, r) in enumerate([(-60, 120, 30), (40, 150, 45), (110, 90, 25)]):
        h = add(bpy.ops.mesh.primitive_uv_sphere_add, material(f"hill{i}", srgb("#8f7a52"), 1.0), radius=r, location=(x, y, -r * 0.12))
        h.scale.z = 0.35
    return {"door": dr.location.copy(), "yurt": Vector((0, 0, 1.5))}


def build_light(scene):
    w = bpy.data.worlds.new("sky"); scene.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); scene.collection.objects.link(sun)
    sun.data.angle = math.radians(2.0)   # soft but defined shadow edge
    for i, sh in enumerate(TL["shots"]):  # light keys: each shot's light lands at its END (the first also at its start),
        L = TL["lights"][sh["light"]]     # so light changes glide across a continuous camera move instead of snapping
        for f in ([sh["a"]] if i == 0 else []) + [sh["b"]]:
            sun.rotation_euler = (math.radians(90 - L["el"]), 0, math.radians(L["az"])); sun.keyframe_insert("rotation_euler", frame=f)
            sun.data.energy = L["energy"]; sun.data.keyframe_insert("energy", frame=f)
            sun.data.color = srgb(L["color"]); sun.data.keyframe_insert("color", frame=f)
            bg.inputs["Color"].default_value = (*srgb(L["sky"]), 1); bg.inputs["Color"].keyframe_insert("default_value", frame=f)
            bg.inputs["Strength"].default_value = L["sky_strength"]; bg.inputs["Strength"].keyframe_insert("default_value", frame=f)
    return sun


def build_camera(scene, anchors):
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scene.collection.objects.link(cam); scene.camera = cam
    tgt = bpy.data.objects.new("cam_target", None); scene.collection.objects.link(tgt)
    tr = cam.constraints.new("TRACK_TO"); tr.target = tgt; tr.track_axis = "TRACK_NEGATIVE_Z"; tr.up_axis = "UP_Y"
    cam.data.sensor_fit = "VERTICAL"
    for sh in TL["shots"]:   # one main move per shot: smootherstep between two keys, baked on every frame
        k0, k1 = sh["cam"]
        for f in range(sh["a"], sh["b"] + 1):
            u = smooth((f - sh["a"]) / max(1, sh["b"] - sh["a"]))
            cam.location = Vector(k0["pos"]).lerp(Vector(k1["pos"]), u); cam.keyframe_insert("location", frame=f)
            look = k0["look"] if isinstance(k0["look"], list) else anchors[k0["look"]]
            look1 = k1["look"] if isinstance(k1["look"], list) else anchors[k1["look"]]
            tgt.location = Vector(look).lerp(Vector(look1), u); tgt.keyframe_insert("location", frame=f)
            cam.data.lens = k0["mm"] + (k1["mm"] - k0["mm"]) * u; cam.data.keyframe_insert("lens", frame=f)
            if sh.get("dof"):
                cam.data.dof.use_dof = True; cam.data.dof.focus_object = tgt; cam.data.dof.aperture_fstop = sh["dof"]
    return cam


# ---------------------------------------------------------------- main
scene = reset()
anchors = build_world()
build_light(scene)
build_camera(scene, anchors)

scale = int(arg("--scale", "100")); scene.render.resolution_percentage = scale
scene.render.image_settings.file_format = "PNG"
if arg("--save"):
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, arg("--save")))
if arg("--stills"):
    os.makedirs(os.path.join(HERE, "out", "stills"), exist_ok=True)
    for f in map(int, arg("--stills").split(",")):
        scene.frame_set(f); scene.render.filepath = os.path.join(HERE, "out", "stills", f"s_{f:04d}.png")
        bpy.ops.render.render(write_still=True); print("still", f)
if "--render" in argv:
    scene.render.filepath = os.path.join(HERE, "out", "frames", "f_")
    bpy.ops.render.render(animation=True)
