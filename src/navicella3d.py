"""Modello 3D della navicella del viaggio lo-fi (disegno nostro), reso con Blender: 7 inclinazioni per 5 passate
(E = luci accese, S/D/A = luce da sinistra, destra, davanti, V = vetro della cupola) che viaggio_motore.Nave mescola.
Serve solo se si cambia il modello: pip install bpy, poi  python src/navicella3d.py E  e  python src/navicella3d.py S,D,A,V
(la passata E va da sola: le lampadine si accendono solo li'). Scrive assets/navicella3d/*.webp."""
import math, os, sys, tempfile
import bpy
from mathutils import Vector
from PIL import Image
FINALE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "navicella3d")
OUT = tempfile.mkdtemp(); ROLLI = (-12, -8, -4, 0, 4, 8, 12); PASS = sys.argv[1].split(","); SAMP = 48
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.render.engine = "CYCLES"; S.cycles.device = "CPU"; S.cycles.samples = SAMP; S.cycles.use_denoising = True; S.cycles.transparent_max_bounces = 16; S.cycles.sample_clamp_indirect = 3
S.cycles.max_bounces = 6; S.render.film_transparent = True; S.view_settings.view_transform = "Standard"
S.render.resolution_x, S.render.resolution_y = 960, 640
S.render.image_settings.file_format = "PNG"; S.render.image_settings.color_mode = "RGBA"

def mat(nome, col, metal=0.0, rough=0.4, emis=0.0, trasp=0.0, alpha=1.0, coat=0.0):
    m = bpy.data.materials.new(nome); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"].inputs
    b["Base Color"].default_value = (*col, 1); b["Metallic"].default_value = metal; b["Roughness"].default_value = rough
    b["Emission Color"].default_value = (*col, 1); b["Emission Strength"].default_value = emis if "E" in PASS_ORA else 0
    b["Transmission Weight"].default_value = trasp; b["Alpha"].default_value = alpha; b["Coat Weight"].default_value = coat
    return m

padre = None
def ogg(o, m, liscio=True, bev=0):
    o.data.materials.clear(); o.data.materials.append(m); o.parent = padre
    if liscio:
        for p in o.data.polygons: p.use_smooth = True
    if bev:
        b = o.modifiers.new("b", "BEVEL"); b.width = bev; b.segments = 4
    return o
def sfera(loc, sc, m, seg=64):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, location=loc); o = bpy.context.object; o.scale = sc; return ogg(o, m)
def cil(loc, r, h, m, rot=(0, 0, 0), bev=0.02, v=64):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=h, location=loc, rotation=rot); o = bpy.context.object
    ogg(o, m, True, bev); return o
def toro(loc, R, r, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=128, minor_segments=20, location=loc, rotation=rot); return ogg(bpy.context.object, m)
def giro(profilo, m, n=160):
    """solido di rotazione attorno a z dal profilo [(r, z)]"""
    v, f = [], []
    for r, z in profilo:
        for k in range(n): a = 2 * math.pi * k / n; v.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(len(profilo) - 1):
        for k in range(n): f.append((i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k))
    me = bpy.data.meshes.new("giro"); me.from_pydata(v, [], f); me.update()
    o = bpy.data.objects.new("giro", me); S.collection.objects.link(o); return ogg(o, m)

PASS_ORA = "E" if PASS == ["E"] else "L"
def costruisci():
    global padre
    padre = bpy.data.objects.new("nave", None); S.collection.objects.link(padre)
    scafo = mat("scafo", (0.42, 0.47, 0.53), 0.55, 0.34, coat=0.4); scuro = mat("scuro", (0.07, 0.08, 0.10), 0.6, 0.42)
    chiaro = mat("chiaro", (0.70, 0.73, 0.76), 0.35, 0.3, coat=0.5)
    giallo = mat("giallo", (1.0, 0.62, 0.02), 0, 0.35, 0.25); turch = mat("turch", (0.02, 0.62, 0.62), 0, 0.35, 0.25)
    aranc = mat("aranc", (1.0, 0.22, 0.03), 0, 0.35, 0.25)
    lucecalda = mat("luce", (1.0, 0.60, 0.20), 0, 0.4, 1.6); fuoco = mat("fuoco", (0.25, 0.7, 1.0), 0, 0.4, 3.5)
    # disco: y+ = avanti (lontano dalla camera)
    giro([(0.001, 0.36), (0.8, 0.36), (1.02, 0.33), (1.45, 0.22), (1.85, 0.09), (2.0, 0.02)], scafo)
    giro([(2.0, 0.02), (2.05, -0.02), (2.05, -0.08), (2.0, -0.12)], chiaro)
    giro([(2.0, -0.12), (1.7, -0.25), (1.1, -0.42), (0.6, -0.48), (0.001, -0.48)], scuro)
    giro([(1.24, 0.285), (1.24, 0.30), (1.29, 0.29), (1.29, 0.262)], scuro)
    for k in range(24):   # pannelli: fughe radiali
        a = 2 * math.pi * (k + .5) / 24; r = 1.6
        bpy.ops.mesh.primitive_cube_add(size=1, location=(r * math.cos(a), r * math.sin(a), 0.172)); o = bpy.context.object
        o.scale = (0.56, 0.012, 0.012); o.rotation_euler = (0, 0.29, a); ogg(o, scuro, False)
    for k in range(28):   # lucine sul bordo
        a = 2 * math.pi * k / 28; sfera((2.055 * math.cos(a), 2.055 * math.sin(a), -0.05), (0.034,) * 3, lucecalda, 16)
    # strisce coi tre colori del marchio, ai due lati dietro
    for s in (-1, 1):
        for i, m in enumerate((giallo, turch, aranc)):
            a = math.radians(-90 + s * (38 + i * 7)); r = 1.6
            bpy.ops.mesh.primitive_cube_add(size=1, location=(r * math.cos(a), r * math.sin(a), 0.186)); o = bpy.context.object
            o.scale = (0.44, 0.12, 0.018); o.rotation_euler = (0, 0.29, a); ogg(o, m, False, 0.006)
    # cupola, ghiera, pilota con le cuffie
    toro((0, 0.12, 0.38), 0.80, 0.075, chiaro); toro((0, 0.12, 0.44), 0.76, 0.025, lucecalda)
    global vetro_o
    vm = bpy.data.materials.new("vetro"); vm.use_nodes = True; nt = vm.node_tree; nt.nodes.clear()
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.32
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.45, 0.9, 1.0, 1)
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 2.2
    gl = nt.nodes.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.08; gl.inputs["Color"].default_value = (0.2, 0.2, 0.2, 1)
    ad = nt.nodes.new("ShaderNodeAddShader"); us = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(lw.outputs["Facing"], pw.inputs[0]); nt.links.new(pw.outputs[0], em.inputs["Strength"])
    nt.links.new(em.outputs[0], ad.inputs[0]); nt.links.new(gl.outputs[0], ad.inputs[1]); nt.links.new(ad.outputs[0], us.inputs["Surface"])
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=64, location=(0, 0.12, 0.42)); o = bpy.context.object
    o.scale = (0.76, 0.76, 0.80); ogg(o, vm); vetro_o = o
    import bmesh; bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.02], context='VERTS'); bm.to_mesh(o.data); bm.free()
    casco = mat("casco", (0.88, 0.88, 0.86), 0, 0.3, 0.03, coat=0.6); sedile = mat("sedile", (0.22, 0.10, 0.07), 0, 0.6, 0.03)
    sfera((0, 0.16, 0.78), (0.27, 0.27, 0.27), casco); sfera((0, 0.16, 0.42), (0.34, 0.24, 0.24), casco)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.10, 0.52)); o = bpy.context.object; o.scale = (0.44, 0.10, 0.30); ogg(o, sedile, True, 0.06)
    toro((0, 0.16, 0.80), 0.295, 0.035, scuro, (math.pi / 2, 0, 0))
    for s in (-1, 1):
        cil((s * 0.30, 0.16, 0.77), 0.125, 0.11, aranc, (0, math.pi / 2, 0), 0.03); cil((s * 0.255, 0.16, 0.77), 0.14, 0.05, scuro, (0, math.pi / 2, 0), 0.01)
    # cruscotto acceso davanti al pilota
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.60, 0.50)); o = bpy.context.object; o.scale = (0.66, 0.05, 0.13); o.rotation_euler = (-0.5, 0, 0); ogg(o, mat("schermo", (0.1, 0.8, 0.75), 0, 0.4, 2.2), True, 0.02)
    # tre motori dietro
    for x, r in ((0, 0.30), (-0.78, 0.20), (0.78, 0.20)):
        y = -1.92 if x == 0 else -1.74
        cil((x, y + 0.2, -0.02), r, 0.62, scafo, (math.pi / 2, 0, 0), 0.03); cil((x, y - 0.13, -0.02), r * 1.12, 0.10, chiaro, (math.pi / 2, 0, 0), 0.02)
        cil((x, y - 0.175, -0.02), r * 0.92, 0.05, scuro, (math.pi / 2, 0, 0), 0.005); cil((x, y - 0.19, -0.02), r * 0.74, 0.05, fuoco, (math.pi / 2, 0, 0), 0.005)
        toro((x, y - 0.0, -0.02), r * 1.02, 0.018, giallo, (math.pi / 2, 0, 0))
    # alette
    for s in (-1, 1):
        me = bpy.data.meshes.new("ala")
        p = [(1.15, -1.0, .16), (1.32, -1.72, .10), (1.46, -2.02, .78), (1.40, -1.62, .74)]; q = [(x + .07, y, z) for x, y, z in p]
        me.from_pydata([(s * x, y, z) for x, y, z in p + q], [], [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]); me.update()
        import bmesh; bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new("ala", me); S.collection.objects.link(o); ogg(o, mat("pinna", (0.35, 0.40, 0.46), 0.1, 0.4), False, 0.015)
        sfera((s * 1.485, -2.0, .80), (.045,) * 3, mat("punta", (1.0, .12, .05) if s < 0 else (.1, 1.0, .4), 0, .4, 1.6), 24)
    # antenna
    cil((0.62, 0.95, 0.52), 0.012, 0.5, chiaro, bev=0); sfera((0.62, 0.95, 0.79), (.04,) * 3, lucecalda, 24)
    return padre
nave = costruisci()
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); S.collection.objects.link(cam); S.camera = cam
cam.data.lens = 60; cam.location = (0, -9.2, 3.0); cam.rotation_euler = (Vector((0, -0.15, 0.17)) - cam.location).to_track_quat("-Z", "Y").to_euler()
mondo = bpy.data.worlds.new("w"); S.world = mondo; mondo.use_nodes = True; sf = mondo.node_tree.nodes["Background"].inputs
def luce(tipo, pos, en, lato=3):
    l = bpy.data.lights.new("l", "AREA"); l.energy = en; l.size = lato; o = bpy.data.objects.new("l", l); S.collection.objects.link(o)
    o.location = pos; o.rotation_euler = (-Vector(pos)).to_track_quat("-Z", "Y").to_euler(); return o
for ps in PASS:
    for o in S.objects:   # V = solo il vetro (si somma), le altre passate senza vetro
        if o.type == "MESH": o.hide_render = (o is not vetro_o) if ps == "V" else (o is vetro_o)
    luci = []
    sf["Strength"].default_value = 0
    if ps == "E": sf["Color"].default_value = (0.35, 0.45, 0.75, 1); sf["Strength"].default_value = 0.055
    if ps == "S": luci = [luce("A", (-7, -1.5, 3.2), 900)]
    if ps == "D": luci = [luce("A", (7, -1.5, 3.2), 900)]
    if ps == "V": luci = [luce("A", (-5, -3, 6), 700, 2)]
    if ps == "A": luci = [luce("A", (0, 7, 4.5), 900, 5)]
    for r in ROLLI:
        nave.rotation_euler = (0, math.radians(r), 0)
        S.render.filepath = f"{OUT}/{ps}_{r:+d}.png"; bpy.ops.render.render(write_still=True)
        Image.open(S.render.filepath).save(f"{FINALE}/{ps}_{r:+d}.webp", quality=90, method=6, exact=True)
    for l in luci: bpy.data.objects.remove(l)
