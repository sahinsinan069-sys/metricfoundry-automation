import unittest,tempfile,math
from datetime import datetime,timezone
from studio_v4.catalog import CHANNELS,cast_catalog
from studio_v4.intelligence import score,learn,allocation,WEIGHTS
from studio_v4.control import route,Provider,Ledger,fingerprint,approval_payload,validate_approval
from studio_v4.quality import release_gate
from studio_v4.editorial import slots,storyboard,dashboard
class StudioTests(unittest.TestCase):
    def test_cast(self):
        c=cast_catalog()
        self.assertEqual(len(c),30);self.assertEqual(len({x["seed"] for x in c}),30)
        self.assertTrue(all(x["status"]=="brief_only" and x["fictional"] for x in c))
    def test_niches(self):
        self.assertGreaterEqual(sum(len(x["niches"]) for x in CHANNELS.values()),40)
        self.assertEqual(sum(x["active"] for x in CHANNELS.values()),1)
    def test_missing(self):
        self.assertIsNone(score({},True)["score"])
        self.assertEqual(score({},False)["status"],"blocked")
    def test_score(self):
        e={k:{"value":80,"source":"fixture","observed_at":"2026-12-09","kind":"editorial_estimate"} for k in WEIGHTS}
        r=score(e,True);self.assertEqual(r["score"],80);self.assertEqual(r["observed_weight"],0)
        e["demand"]["value"]=float("nan")
        with self.assertRaises(ValueError):score(e,True)
    def test_route(self):
        self.assertEqual(route("technical_animation").name,"local_ffmpeg")
        self.assertIsNone(route("avatar"))
        self.assertIsNone(route("technical_animation",excluded=["local_ffmpeg"]))
        self.assertIsNone(route("avatar",0,[Provider("paid",("avatar",),True,True,1,True)]))
    def test_ledger(self):
        with tempfile.TemporaryDirectory() as d:
            l=Ledger(d+"/state.db")
            self.assertTrue(l.claim("abc"));self.assertFalse(l.claim("abc"))
            self.assertTrue(l.reserve("abc",10,10));self.assertFalse(l.reserve("def",1,10))
            self.assertFalse(l.reserve("abc",10,10))
            self.assertTrue(l.transition("abc","claimed","draft"))
            self.assertFalse(l.transition("abc","claimed","draft"))
            with self.assertRaises(ValueError):l.transition("abc","draft","delivered")
            l.close()
            l=Ledger(d+"/state.db");self.assertFalse(l.claim("abc"));l.close()
    def test_approval(self):
        m=dict(platform="TIKTOK",account_ref="local-test",video_sha256="a"*64,caption="x",privacy="PUBLIC_TO_EVERYONE",comments=True,music_confirmed=True,ai_label=True,publish_at=None,revision="1")
        a=dict(explicit=True,digest=fingerprint(approval_payload(m)),receipt="test")
        self.assertTrue(validate_approval(m,a,["PUBLIC_TO_EVERYONE"]))
        self.assertFalse(validate_approval(m,a,["SELF_ONLY"]))
        m["caption"]="changed";self.assertFalse(validate_approval(m,a,["PUBLIC_TO_EVERYONE"]))
    def test_gate(self):
        self.assertEqual(release_gate({"technical_pass":True},None),"human_review_required")
        self.assertEqual(release_gate({"technical_pass":False},None),"blocked_technical")
        r=dict(facts=True,rights=True,originality=True,policy=True,caption_accuracy=True,visual_audio=True,ai_disclosure=True,technical=90,story=90,originality_score=90,publication=90,review_receipt="fixture")
        self.assertEqual(release_gate({"technical_pass":True},r),"eligible_for_creator_approval")
        r["rights"]=False;self.assertEqual(release_gate({"technical_pass":True},r),"human_review_required")
    def test_slots(self):
        now=datetime(2026,12,9,8,tzinfo=timezone.utc)
        self.assertEqual(slots(now),["2026-12-09T14:00:00+03:00","2026-12-09T19:00:00+03:00","2026-12-09T23:00:00+03:00"])
        self.assertNotIn(slots(now)[0],slots(now,[slots(now)[0]]))
    def test_learning(self):
        r=dict(platform="TIKTOK",channel="MetricFoundry",format="short",window_hours=24,variant="a",video_id="1",views=200,shares=2,follows=1)
        self.assertEqual(learn([r])[0]["status"],"insufficient_sample")
        self.assertEqual(learn([dict(r,video_id=str(i)) for i in range(5)])[0]["status"],"provisional")
        with self.assertRaises(ValueError):learn([r,r])
        self.assertEqual(allocation(False)["experimental"],50)
    def test_story_and_report(self):
        scene=dict(narration="x",visual="x",camera="wide",motion="move",sound="voice",source="https://example.org")
        self.assertEqual(storyboard("x",[scene]*3)["status"],"planned_not_rendered")
        with self.assertRaises(ValueError):storyboard("x",[scene]*3,channel="HumanFoundry",niche="comedy")
        self.assertIsNone(dashboard([])["views"])
if __name__=="__main__":unittest.main()
