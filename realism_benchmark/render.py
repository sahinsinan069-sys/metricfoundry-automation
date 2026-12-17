"""Measure actual render tradeoffs on exactly the V4.3 working shot.
No publishing, no large/paid runner, no full animation."""
import bpy,json,time,hashlib
from pathlib import Path
from mathutils import Vector
out=Path("benchmark-output");out.mkdir(exist_ok=True)
s=bpy.context.scene;s.frame_set(10)
c=s.camera;c.location=(5.,-10.5,3.7);c.rotation_euler=(Vector((0,0,1.6))-c.location).to_track_quat("-Z","Y").to_euler();c.data.ortho_scale=6.5
s.cycles.use_denoising=False;s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.035
s.render.resolution_percentage=100;s.render.image_settings.file_format="PNG"
profiles=[("native1080_s24",1080,1920,24),("native720_s32",720,1280,32),("native540_s48",540,960,48)]
rows=[]
for ident,w,h,n in profiles:
    s.render.resolution_x=w;s.render.resolution_y=h;s.cycles.samples=n
    file=out/(ident+".png");s.render.filepath=str(file.resolve())
    start=time.perf_counter();bpy.ops.render.render(write_still=True);elapsed=time.perf_counter()-start
    rows.append({"id":ident,"native_width":w,"native_height":h,"samples":n,"seconds":elapsed,"image_sha256":hashlib.sha256(file.read_bytes()).hexdigest()})
    (out/"render-times.json").write_text(json.dumps({"blender_version":bpy.app.version_string,"reference":"actual V4.3 working.png, 96 samples; same model/frame/camera","profiles":rows},indent=2))
