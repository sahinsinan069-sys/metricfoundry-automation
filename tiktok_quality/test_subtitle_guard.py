import unittest
from tiktok_quality.subtitle_guard import audit,PIN
class SubtitleTests(unittest.TestCase):
 def setUp(self):
  self.p={"source_sha256":"a"*64,"duration":8,"narration":["One gear.","Two gears.","Three gears.","Four gears."],"scene_ends":[2,4,6,8]}
  self.a={"source_video_sha256":"a"*64,"provenance":dict(PIN),"scenes":[{"scene":i+1,"start":2*i,"end":2*i+2,"expected":n,"actual":n} for i,n in enumerate(self.p["narration"])]}
  self.s="\n\n".join(f"{i+1}\n00:00:0{2*i},000 --> 00:00:0{2*i+2},000\n{n}" for i,n in enumerate(self.p["narration"]))
 def check(self):return audit(self.s,self.p,self.a)
 def test_valid(self):self.assertEqual(self.check()["status"],"PASS");self.assertFalse(self.check()["publish_allowed"])
 def test_altered_text(self):self.s=self.s.replace("One gear","Wrong gear");self.assertEqual(self.check()["status"],"BLOCK")
 def test_duplicate_scene(self):self.a["scenes"][1]["scene"]=1;self.assertEqual(self.check()["status"],"BLOCK")
 def test_wrong_source(self):self.a["source_video_sha256"]="b"*64;self.assertEqual(self.check()["status"],"BLOCK")
 def test_missing_model_card(self):del self.a["provenance"]["model_card_sha256"];self.assertEqual(self.check()["status"],"BLOCK")
 def test_actual_transcript(self):self.a["scenes"][0]["actual"]="Wrong gear.";self.assertEqual(self.check()["status"],"BLOCK")
 def test_overlap(self):self.s=self.s.replace("00:00:02,000 -->","00:00:01,000 -->");self.assertEqual(self.check()["status"],"BLOCK")
 def test_fast(self):self.s=self.s.replace("00:00:02,000\n","00:00:00,300\n");self.assertEqual(self.check()["status"],"BLOCK")
 def test_bad_end(self):self.s=self.s.replace("00:00:08,000","00:00:09,000");self.assertEqual(self.check()["status"],"BLOCK")
