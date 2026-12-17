"""V4.4 original demonstrator correction and sampled world-space surface intersection audit.
No publication. This is not a production engine design or comprehensive solid collision test."""
import bpy, math, json, hashlib
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from itertools import product
from math import pi,sin,cos
out=Path("geometry-output");out.mkdir(exist_ok=True)
scene=bpy.context.scene
source=Path(bpy.data.filepath)
source_sha=hashlib.sha256(source.read_bytes()).hexdigest()
D=bpy.data.objects
def tree(o,deps):
    ev=o.evaluated_get(deps);m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        v=[ev.matrix_world@p.co for p in m.vertices]
        f=[tuple(p.vertices) for p in m.loop_triangles]
        return BVHTree.FromPolygons(v,f,all_triangles=True,epsilon=0.0)
    finally:ev.to_mesh_clear()
# Positive and negative synthetic controls on the same BVH algorithm.
a=BVHTree.FromPolygons([(0,0,0),(2,0,0),(0,2,0)],[(0,1,2)],all_triangles=True)
b=BVHTree.FromPolygons([(.5,.5,-1),(.5,.5,1),(1,.5,0)],[(0,1,2)],all_triangles=True)
c=BVHTree.FromPolygons([(10,0,0),(12,0,0),(10,2,0)],[(0,1,2)],all_triangles=True)
assert a.overlap(b) and not a.overlap(c)
def groups():
    def prefix(p):return sorted(o.name for o in D if o.type=="MESH" and o.name.startswith(p))
    return {"shaft":prefix("Crankshaft main journal"),"pin":["Crank pin"],"big":["Big end"],"small":["Small end"],"rod":["Connecting rod"],"wrist":["Wrist pin"],"piston":["Piston skirt"]+prefix("Piston ring"),"shell":["Cylinder wall cutaway"]+prefix("Machined flange"),"web":prefix("Crank web"),"base":["Grounded mounting base"],"stand":prefix("Fixed bearing stand"),"bearing":prefix("Main journal support"),"rear":prefix("Cylinder rear support")}
# Interfaces intended to be joined (webs to shaft/pin, shank to end housing,
# piston to wrist pin, stand to bearing/base) intentionally excluded.
pairs=[("shaft","rod"),("shaft","big"),("shaft","pin"),("pin","big"),("wrist","small"),("rod","pin"),("rod","wrist"),("piston","shell"),("rod","shell"),("small","shell"),("wrist","shell"),("big","web"),("rod","web"),("pin","base"),("big","base"),("web","base"),("pin","stand"),("web","stand"),("shaft","bearing"),("pin","rear"),("web","rear"),("piston","rear"),("rod","rear")]
def audit():
    g=groups(); found={};tested=0; skipped=[];frames=[]
    for key in g:
        if not g[key] and key!="rear":raise RuntimeError("missing group "+key)
    for f in range(1,73):
        scene.frame_set(f);deps=bpy.context.evaluated_depsgraph_get()
        objects={n for v in g.values() for n in v};trees={n:tree(D[n],deps) for n in objects}
        hits=0
        for ga,gb in pairs:
            for na,nb in product(g[ga],g[gb]):
                tested+=1
                overlap=trees[na].overlap(trees[nb])
                if overlap:
                    hits+=1;k=na+" / "+nb
                    row=found.setdefault(k,{"frames":[],"max_triangle_pairs":0})
                    row["frames"].append(f);row["max_triangle_pairs"]=max(row["max_triangle_pairs"],len(overlap))
        frames.append({"frame":f,"intersecting_pairs":hits})
    return {"tested_object_pairs":tested,"sampled_frames":72,"group_pairs":pairs,"groups":g,"intersection_pairs":found,"frames":frames,"positive_control":True,"negative_control":True,"limitations":"Surface triangle intersection only, at integer frames. Contained volumes, subframe motion, contact tolerances, unlisted pairs, material and stress not established."}
baseline=audit()
(out/"baseline.json").write_text(json.dumps(baseline,indent=2))
steel=bpy.data.materials["Satin steel"]; bronze=bpy.data.materials["Bearing bronze"]
def cyl(name,r,d,y):
    bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=r,depth=d,location=(0,y,0),rotation=(pi/2,0,0))
    o=bpy.context.object;o.name=name;o.data.materials.append(steel)
    for p in o.data.polygons:p.use_smooth=True
    mod=o.modifiers.new("Machined edges","BEVEL");mod.width=.012;mod.segments=3
    return o
bpy.data.objects.remove(D["Crankshaft main journal"],do_unlink=True)
# Distinct coaxial ends, connected to offset crank pin by the existing two webs.
cyl("Crankshaft main journal left",.29,.66,-.67)
cyl("Crankshaft main journal right",.29,.66,.67)
def annulus(o,ri,ro,depth,material):
    # Mesh local z along bearing axis, original object rotation and animated transforms preserved.
    N=96;v=[]
    for z in (-depth/2,depth/2):
        for rad in (ri,ro):v.extend((rad*cos(2*pi*j/N),rad*sin(2*pi*j/N),z) for j in range(N))
    faces=[]
    for j in range(N):
        k=(j+1)%N
        faces.extend([(j,2*N+j,2*N+k,k),(N+j,N+k,3*N+k,3*N+j),(j,k,N+k,N+j),(2*N+j,3*N+j,3*N+k,2*N+k)])
    m=bpy.data.meshes.new(o.name+" bored mesh");m.from_pydata(v,[],faces);m.update();o.data=m;m.materials.append(material)
    if hasattr(m,"use_auto_smooth"):m.use_auto_smooth=True
    for mod in o.modifiers:
        if mod.type=="BEVEL":mod.width=.003;mod.segments=2
    for p in m.polygons:p.use_smooth=True
annulus(D["Big end"],.202,.34,.29,bronze)
annulus(D["Small end"],.157,.25,.29,bronze)
for name in ("Main journal support","Main journal support.001"):annulus(D[name],.305,.43,.13,bronze)
# Shank terminates in bearing bodies, not inside their pin bores.
rod=D["Connecting rod"];L=2.25
for v in rod.data.vertices:
    v.co.z=max(-L/2+.285,min(L/2-.215,v.co.z))
rod.data.update()
# Fixed rear mount outside cylinder wall and stroke envelope, grounded in extended base.
def block(name,loc,dim):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(steel)
    mod=o.modifiers.new("Rounded edge","BEVEL");mod.width=.025;mod.segments=3
    return o
base=D["Grounded mounting base"];base.scale.y*=1.48;base.location.y=.30
block("Cylinder rear support upright",(0,1.44,.95),(.38,.38,4.1))
block("Cylinder rear support bracket",(0,1.25,2.90),(.42,.62,.35))
corrected=audit()
(out/"corrected.json").write_text(json.dumps(corrected,indent=2))
scene.frame_set(10)
bpy.ops.wm.save_as_mainfile(filepath=str((out/"crank-slider-v44.blend").resolve()))
report={"source_blend_sha256":source_sha,"baseline_intersection_pair_count":len(baseline["intersection_pairs"]),"corrected_intersection_pair_count":len(corrected["intersection_pairs"]),"baseline_tested":baseline["tested_object_pairs"],"corrected_tested":corrected["tested_object_pairs"],"frames":72,"selected_surface_check":"PASS" if not corrected["intersection_pairs"] else "BLOCK","release":"BLOCK","scope":"Original educational demonstrator; selected mesh surface intersections only, no certification of physical contacts."}
(out/"geometry-summary.json").write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
# A real 1080p verification still, not video or final release.
scene.render.resolution_x=1080;scene.render.resolution_y=1920;scene.render.resolution_percentage=100
scene.cycles.samples=64;scene.cycles.use_denoising=False;scene.cycles.adaptive_threshold=.04
scene.camera.location=(5.0,-10.5,3.7);scene.camera.rotation_euler=(Vector((0,0,1.55))-scene.camera.location).to_track_quat("-Z","Y").to_euler();scene.camera.data.ortho_scale=6.8
scene.render.filepath=str((out/"v44-working.png").resolve());bpy.ops.render.render(write_still=True)
