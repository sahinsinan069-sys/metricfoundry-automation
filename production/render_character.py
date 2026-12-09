import bpy, math, json, random
from pathlib import Path
from mathutils import Vector
root=Path.cwd()
characters=json.loads((root/"production/characters.json").read_text())
c=characters[0]
rng=random.Random(c["seed"])
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
def material(name,color):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); return m
skin=material("skin",(.58,.32,.19))
cloth=material("navy",(.035,.12,.24))
white=material("eye",(.9,.9,.9))
dark=material("pupil",(.025,.025,.035))
def sphere(name,loc,scale,mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=16,location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale; o.data.materials.append(mat)
    for p in o.data.polygons:p.use_smooth=True
    return o
body=sphere("torso",(0,0,1.1),(.48,.27,.65),cloth)
head=sphere("head",(0,0,2.05),(.35,.30,.43),skin)
for x in [-.13,.13]:
    sphere("eye",(x,-.265,2.13),(.083,.045,.055),white)
    sphere("pupil",(x,-.303,2.13),(.035,.018,.036),dark)
sphere("nose",(0,-.30,2.01),(.065,.07,.09),skin)
mouth=sphere("mouth",(0,-.267,1.88),(.11,.025,.025),dark)
arm=sphere("gesture arm",(.56,0,1.25),(.14,.15,.45),cloth)
sphere("left arm",(-.56,0,1.15),(.14,.15,.45),cloth)
for f in range(1,49,4):
    arm.rotation_euler.y=.5+.45*math.sin(f*.15)
    arm.keyframe_insert(data_path="rotation_euler",frame=f)
    mouth.scale.z=.025+.025*abs(math.sin(f*.7))
    mouth.keyframe_insert(data_path="scale",frame=f)
def aim(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
bpy.ops.object.camera_add(location=(3,-7,2.8))
cam=bpy.context.object; aim(cam,(0,0,1.5))
cam.keyframe_insert(data_path="location",frame=1);cam.keyframe_insert(data_path="rotation_euler",frame=1)
cam.location=(2.5,-6.6,2.7);aim(cam,(0,0,1.5))
cam.keyframe_insert(data_path="location",frame=48);cam.keyframe_insert(data_path="rotation_euler",frame=48)
for loc,power,size in [((3,-4,5),700,4),((-3,-2,3),350,3),((0,3,4),500,2)]:
    bpy.ops.object.light_add(type="AREA",location=loc)
    o=bpy.context.object;o.data.energy=power;o.data.shape="DISK";o.data.size=size;aim(o,(0,0,1.5))
s=bpy.context.scene;s.camera=cam;s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=8;s.cycles.use_denoising=False
s.render.resolution_x=360;s.render.resolution_y=640;s.render.resolution_percentage=100;s.render.fps=24;s.frame_start=1;s.frame_end=48
out=root/"output";out.mkdir(exist_ok=True)
s.render.image_settings.file_format="PNG";s.render.filepath=str(out/"frame_")
bpy.ops.wm.save_as_mainfile(filepath=str(out/"character.blend"))
bpy.ops.render.render(animation=True)
