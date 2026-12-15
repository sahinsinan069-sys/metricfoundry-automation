"""V4.3 close-up stills from a pinned genuine V4.2.1 model.
Original procedural modifications; no stock assets or publishing.
"""
import bpy, math, json
from pathlib import Path
from mathutils import Vector
out=Path("detail-output");out.mkdir(exist_ok=True)
scene=bpy.context.scene
rod=bpy.data.objects["Connecting rod"];L=2.25
# Preserve animated object transform and replace only its local mesh.
# I-section shank, swept between two end bosses; conceptual, not a forged CAD part.
def section(w,d):
    f=d*.32;k=w*.30
    return [(-w,-d),(w,-d),(w,-d+f),(k,-d+f),(k,d-f),(w,d-f),(w,d),(-w,d),(-w,d-f),(-k,d-f),(-k,-d+f),(-w,-d+f)]
verts=[]
levels=[(-L/2,.14,.11),(-L/2+.34,.16,.13),(-.5,.105,.115),(.5,.105,.115),(L/2-.26,.13,.11),(L/2,.11,.10)]
for z,w,d in levels:verts.extend((x,y,z) for x,y in section(w,d))
n=12;faces=[tuple(reversed(range(n))),tuple(range((len(levels)-1)*n,len(levels)*n))]
for a in range(len(levels)-1):
    for j in range(n):
        k=(j+1)%n;faces.append((a*n+j,a*n+k,(a+1)*n+k,(a+1)*n+j))
m=bpy.data.meshes.new("I-section shank mesh");m.from_pydata(verts,[],faces);m.update()
old=rod.data.materials[0];rod.data=m;rod.data.materials.append(old)
if hasattr(m,"use_auto_smooth"):m.use_auto_smooth=True
for o in (rod,):
    for mod in o.modifiers:
        if mod.type=="BEVEL":mod.width=.012
# Fixed supports outside the moving crank pin axial envelope, connect to grounded base.
steel=bpy.data.materials["Satin steel"]
floor=bpy.data.materials["Studio charcoal"]
def block(name,loc,dim,mat):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(mat)
    mod=o.modifiers.new("Rounded machined edges","BEVEL");mod.width=.035;mod.segments=3
    return o
# Main bearings moved outward on the fixed shaft (pin axial envelope +/- .49).
for i,y in enumerate((-.85,.85)):
    o=bpy.data.objects["Main journal support"+(".001" if i else "")];o.location.y=y
    block("Fixed bearing stand",(0,y,-.69),(.48,.14,.84),steel)
block("Grounded mounting base",(0,0,-1.15),(1.45,2.2,.2),floor)
# Brush-like microdetail from original procedural texture, deliberately subtle.
for name in ("Satin steel","Machined aluminum"):
    mat=bpy.data.materials[name];nodes=mat.node_tree.nodes;links=mat.node_tree.links;p=nodes.get("Principled BSDF")
    tex=nodes.new("ShaderNodeTexNoise");tex.inputs["Scale"].default_value=115;tex.inputs["Detail"].default_value=2
    bump=nodes.new("ShaderNodeBump");bump.inputs["Strength"].default_value=.10;bump.inputs["Distance"].default_value=.006
    links.new(tex.outputs["Fac"],bump.inputs["Height"]);links.new(bump.outputs["Normal"],p.inputs["Normal"])
    if "Anisotropic IOR Level" in p.inputs:p.inputs["Anisotropic IOR Level"].default_value=.18
scene.render.resolution_x=1080;scene.render.resolution_y=1920;scene.render.resolution_percentage=100
scene.cycles.samples=96;scene.cycles.use_denoising=False;scene.cycles.use_adaptive_sampling=True;scene.cycles.adaptive_threshold=.035
scene.render.image_settings.file_format="PNG"
scene.view_settings.view_transform="AgX"
cam=scene.camera
def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat("-Z","Y").to_euler()
checks=[]
for f in range(1,73):
    scene.frame_set(f);pin=bpy.data.objects["Crank pin"];wrist=bpy.data.objects["Wrist pin"]
    lower=rod.matrix_world@Vector((0,0,-L/2));upper=rod.matrix_world@Vector((0,0,L/2))
    e=max((lower-pin.location).length,(upper-wrist.location).length)
    checks.append({"frame":f,"endpoint_error":e})
assert max(x["endpoint_error"] for x in checks)<1e-5
# Wide, working-angle and detail frames, not a finished animation.
shots=[("wide",1,(5.9,-10.5,4.5),(0,0,1.6),6.7),("working",10,(5.0,-10.5,3.7),(0,0,1.6),6.5),("detail",19,(3.8,-10,2.8),(0,0,.65),4.2)]
(out/"detail-report.json").write_text(json.dumps({"scope":"three original 1080p stills; endpoint check, not full collision or stress simulation","blender_version":bpy.app.version_string,"samples":96,"denoise":False,"max_endpoint_error":max(x["endpoint_error"] for x in checks),"shots":[{"name":n,"frame":f,"camera":c,"target":a,"scale":s} for n,f,c,a,s in shots]},indent=2))
scene.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str((out/"crank-slider-v43.blend").resolve()))
for n,f,c,a,s in shots:
    scene.frame_set(f);cam.location=c;aim(cam,a);cam.data.ortho_scale=s
    scene.render.filepath=str((out/(n+".png")).resolve());bpy.ops.render.render(write_still=True)
