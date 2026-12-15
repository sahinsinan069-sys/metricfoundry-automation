"""Original cutaway crank-slider demo. Conceptual geometry, not a full combustion simulation.
Render-only pilot; no credentials, publish code, external models or stock footage.
"""
import bpy, math, json, os
from mathutils import Vector
from pathlib import Path
from math import sin,cos,pi,sqrt
bpy.ops.wm.read_factory_settings(use_empty=True)
out=Path("realism-output");out.mkdir(exist_ok=True)
def material(name,color,metal=0,rough=.32):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*color,1);p.inputs["Metallic"].default_value=metal;p.inputs["Roughness"].default_value=rough
    return m
steel=material("Satin steel",(.36,.42,.48),.86,.24)
alloy=material("Machined aluminum",(.52,.56,.6),.75,.29)
dark=material("Honed cylinder interior",(.13,.17,.2),.7,.26)
bronze=material("Bearing bronze",(.59,.28,.075),.77,.29)
black=material("Ring coating",(.055,.065,.075),.6,.33)
floor=material("Studio charcoal",(.045,.055,.075),.1,.44)
def finish(o,name,m,bevel=.025,smooth=True):
    o.name=name;o.data.materials.append(m)
    if smooth:
        for p in o.data.polygons:p.use_smooth=True
    if bevel:
        mod=o.modifiers.new("Machined edge highlights","BEVEL");mod.width=bevel;mod.segments=3
        if hasattr(o.data,"use_auto_smooth"):o.data.use_auto_smooth=True
        mod=o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    return o
def cyl(name,r,d,loc,m,axis="z",bevel=.025):
    rot=(pi/2,0,0) if axis=="y" else (0,0,0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=r,depth=d,location=loc,rotation=rot)
    return finish(bpy.context.object,name,m,bevel)
def box(name,loc,dim,m):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);return finish(o,name,m,.035,False)
def arc_shell(name,ri,ro,z0,z1,m):
    # Only rear section retained so moving piston remains visible.
    N=64;angles=[math.radians(10)+math.radians(160)*i/N for i in range(N+1)]
    v=[]
    for z in (z0,z1):
        for r in (ri,ro):
            v.extend([(r*cos(a),r*sin(a),z) for a in angles])
    n=N+1;faces=[]
    for k in range(N):
        faces += [(k,k+1,2*n+k+1,2*n+k),(n+k,3*n+k,3*n+k+1,n+k+1),(k,n+k,n+k+1,k+1),(2*n+k,2*n+k+1,3*n+k+1,3*n+k)]
    faces += [(0,2*n,3*n,n),(N,n+N,3*n+N,2*n+N)]
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(v,[],faces);mesh.update();o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o);return finish(o,name,m,.022)
R=.62; L=2.25
# Fixed crankshaft center and cylinder axis.
arc_shell("Cylinder wall cutaway",.89,1.05,1.2,4.05,alloy)
for z in (1.25,3.95):arc_shell("Machined flange",.89,1.18,z,z+.13,steel)
shaft=cyl("Crankshaft main journal",.29,2.0,(0,0,0),steel,"y")
for y in (-.63,.63):cyl("Main journal support",.43,.13,(0,y,0),bronze,"y")
# Moving elements. Twin crank webs centered midway along throw.
webs=[box("Crank web", (0,y,0),(.51,.18,1.12),steel) for y in (-.42,.42)]
pin=cyl("Crank pin",.185,.98,(0,0,R),steel,"y")
rod=box("Connecting rod", (0,0,1.6),(.27,.23,L),steel)
big=cyl("Big end",.34,.29,(0,0,R),bronze,"y")
small=cyl("Small end",.25,.29,(0,0,R+L),bronze,"y")
piston=cyl("Piston skirt",.84,.66,(0,0,R+L+.34),alloy)
rings=[cyl("Piston ring",.858,.045,(0,0,0),black,bevel=.006) for _ in range(3)]
wrist=cyl("Wrist pin",.14,1.55,(0,0,0),steel,"y")
# Moving transforms generated from exact slider-crank geometry; not rigid-body physics.
checks=[]
for f in range(1,73):
    theta=2*pi*(f-1)/36
    x=R*sin(theta);z=R*cos(theta)
    top=z+sqrt(L*L-x*x)
    angle=math.atan2(-x,top-z)
    for w,y in zip(webs,(-.42,.42)):
        w.location=(x/2,y,z/2);w.rotation_euler=(0,theta,0);w.keyframe_insert("location",frame=f);w.keyframe_insert("rotation_euler",frame=f)
    for o,loc in [(pin,(x,0,z)),(big,(x,0,z)),(small,(0,0,top)),(rod,(x/2,0,(z+top)/2)),(piston,(0,0,top+.34)),(wrist,(0,0,top))]+[(o,(0,0,top+.45+j*.075)) for j,o in enumerate(rings)]:
        o.location=loc;o.keyframe_insert("location",frame=f)
    rod.rotation_euler=(0,angle,0);rod.keyframe_insert("rotation_euler",frame=f)
    checks.append({"frame":f,"rod_length":math.hypot(x,top-z),"piston_x":0,"piston_pin_z":top})
assert max(abs(a["rod_length"]-L) for a in checks)<1e-9
box("Stage",(0,0,-1.35),(200,200,.2),floor)
def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat("-Z","Y").to_euler()
bpy.ops.object.camera_add(location=(6.3,-10.0,4.8));cam=bpy.context.object;cam.data.type="ORTHO";cam.data.ortho_scale=6.6;aim(cam,(0,0,1.7));bpy.context.scene.camera=cam
def light(name,loc,energy,color,size):
    bpy.ops.object.light_add(type="AREA",location=loc);o=bpy.context.object;o.name=name;o.data.energy=energy;o.data.color=color;o.data.shape="DISK";o.data.size=size;aim(o,(0,0,1.5))
light("Large key",(-4,-5,7),1000,(.85,.93,1),5)
light("Warm rim",(3,4,6),1300,(1,.78,.5),4)
light("Fill",(5,-3,3),650,(.62,.8,1),4)
scene=bpy.context.scene;scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=32;scene.cycles.use_denoising=False;scene.cycles.use_adaptive_sampling=True;scene.cycles.adaptive_threshold=.06;scene.render.threads_mode="FIXED";scene.render.threads=4
scene.world=bpy.data.worlds.new("Studio world");scene.world.use_nodes=True;scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.12,.15,.2,1);scene.world.node_tree.nodes["Background"].inputs[1].default_value=.35
scene.render.resolution_x=360;scene.render.resolution_y=640;scene.render.resolution_percentage=100;scene.render.fps=12
scene.frame_start=1;scene.frame_end=72
scene.render.image_settings.file_format="PNG";scene.render.filepath=str((out/"frame_").resolve())
# Evaluate real keyed transforms, not only the generating equation.
evaluated=[]
for f in range(1,73):
    scene.frame_set(f)
    lower=rod.matrix_world @ Vector((0,0,-L/2))
    upper=rod.matrix_world @ Vector((0,0,L/2))
    err=max((lower-pin.location).length,(upper-wrist.location).length)
    evaluated.append({"frame":f,"endpoint_error":err,"ring_radial_clearance":.89-.858,"floor_clearance":float(min(pin.location.z-.185,big.location.z-.34)+1.25)})
assert max(x["endpoint_error"] for x in evaluated)<1e-5
assert min(x["floor_clearance"] for x in evaluated)>0
(out/"evaluated_geometry.json").write_text(json.dumps({"blender_version":bpy.app.version_string,"render_samples":32,"denoise":False,"scope":"keyed endpoint alignment, nominal ring radial and pin/big-end floor clearance; not general collision or stress validation","frames":evaluated,"max_endpoint_error":max(x["endpoint_error"] for x in evaluated)},indent=2))
scene.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str((out/"crank-slider.blend").resolve()))
(out/"kinematics.json").write_text(json.dumps({"scope":"analytical geometry only; no combustion or stress simulation","crank_radius":R,"rod_length":L,"frames":checks,"max_rod_length_error":max(abs(a["rod_length"]-L) for a in checks)},indent=2))
# Render the complete preview; disable unsupported OIDN in distro builds.
for f in range(1,73):
    scene.frame_set(f);scene.render.filepath=str((out/f"frame_{f:04d}.png").resolve());bpy.ops.render.render(write_still=True)
