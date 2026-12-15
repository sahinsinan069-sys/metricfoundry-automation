import unittest
from preview_guard import geometry_audit,media_audit
def geom():return {"frames":[{"frame":i,"endpoint_error":0.000001,"ring_radial_clearance":.032,"floor_clearance":.25} for i in range(1,73)]}
def media():return {"streams":[{"codec_type":"video","width":360,"height":640,"codec_name":"h264","pix_fmt":"yuv420p","avg_frame_rate":"12/1","nb_read_frames":"72","duration":"6.0"}]}
class PreviewTests(unittest.TestCase):
 def test_geometry(self):self.assertEqual(geometry_audit(geom()),[])
 def test_missing(self):self.assertTrue(geometry_audit({}))
 def test_duplicate_frame(self):
  d=geom();d["frames"][2]["frame"]=2;self.assertTrue(geometry_audit(d))
 def test_nonfinite(self):
  d=geom();d["frames"][4]["endpoint_error"]=float("nan");self.assertTrue(geometry_audit(d))
 def test_endpoint(self):
  d=geom();d["frames"][5]["endpoint_error"]=.002;self.assertTrue(geometry_audit(d))
 def test_floor(self):
  d=geom();d["frames"][5]["floor_clearance"]=0;self.assertTrue(geometry_audit(d))
 def test_media(self):self.assertEqual(media_audit(media()),[])
 def test_incomplete(self):
  d=media();d["streams"][0]["nb_read_frames"]="71";self.assertTrue(media_audit(d))
 def test_dimensions(self):
  d=media();d["streams"][0]["width"]=720;self.assertTrue(media_audit(d))
 def test_audio(self):
  d=media();d["streams"].append({"codec_type":"audio"});self.assertTrue(media_audit(d))
 def test_duration(self):
  d=media();d["streams"][0]["duration"]="nan";self.assertTrue(media_audit(d))
if __name__=="__main__":unittest.main()
