import tempfile,unittest
from datetime import datetime,timezone
from pathlib import Path
from studio_v4.catalog import cast_catalog
from studio_v4.characters import portrait
from studio_v4.compliance import check_assets
from studio_v4.recovery import retry_read,ReadFailure,Breaker,CircuitOpen,recover_submission
from studio_v4.runtime import build_plan,report,write_html
from studio_v4.quality import validate_srt
from studio_v4.intelligence import WEIGHTS
class RuntimeTests(unittest.TestCase):
    def test_portraits(self):
        c=cast_catalog();a=[portrait(x).tobytes() for x in c]
        self.assertEqual(len(set(a)),30)
        self.assertEqual(a[0],portrait(c[0]).tobytes())
        self.assertNotEqual(a[0],portrait(c[0],1.2,True).tobytes())
    def test_retry(self):
        calls=[];sleep=[]
        def f():
            calls.append(1)
            if len(calls)<3:raise ReadFailure(503)
            return "ok"
        self.assertEqual(retry_read(f,Breaker(),sleep=sleep.append,clock=lambda:0),"ok")
        self.assertEqual(sleep,[1,2])
        with self.assertRaises(ReadFailure):retry_read(lambda:(_ for _ in ()).throw(ReadFailure(401)),Breaker(),sleep=sleep.append)
        b=Breaker(limit=1)
        with self.assertRaises(TimeoutError):retry_read(lambda:(_ for _ in ()).throw(TimeoutError()),b,clock=lambda:0)
        with self.assertRaises(CircuitOpen):b.allow(1)
        self.assertEqual(recover_submission("submitted",None)["action"],"manual_reconciliation_required")
    def test_rights(self):
        a=dict(asset_id="a",source="original",rights_holder="maker",license_reference="receipt",sha256="a"*64,commercial_use_confirmed=True,unauthorized_likeness=False)
        self.assertTrue(check_assets([a],True,True)["eligible"])
        self.assertFalse(check_assets([a],True,False)["eligible"])
        self.assertFalse(check_assets([dict(a,commercial_use_confirmed=False)],False,False)["eligible"])
    def test_srt(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.srt";p.write_text("1\n00:00:00,000 --> 00:00:09,500\nExample\n")
            self.assertTrue(validate_srt(p,10)["pass"])
            self.assertFalse(validate_srt(p,5)["pass"])
    def test_plan(self):
        e={k:dict(value=75,kind="editorial_estimate",source="test",observed_at="2026-12-09") for k in WEIGHTS}
        c=dict(topic="Gears",niche="engineering",policy_ok=True,evidence=e,source_id="1")
        now=datetime(2026,12,9,8,tzinfo=timezone.utc)
        p=build_plan({"candidates":[c,dict(c,topic=" Gears "),dict(c,topic="Other")],"occupied_slots":["2026-12-09T11:00:00Z"]},now)
        self.assertEqual(len(p),1);self.assertEqual(p[0]["slot"],"2026-12-09T19:00:00+03:00")
        self.assertEqual(build_plan({"candidates":[c],"used_topics":["gears"]},now),[])
        self.assertEqual(build_plan({"candidates":[dict(c,evidence={})]},now),[])
    def test_dashboard(self):
        r=report({"posts":[{"state":"delivered"}]})
        self.assertEqual(r["dashboard"]["counts"]["delivered"],1)
        self.assertIsNone(r["dashboard"]["qualified_views"])
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"dashboard.html";write_html(p,r)
            self.assertIn("not available",p.read_text())
if __name__=="__main__":unittest.main()
