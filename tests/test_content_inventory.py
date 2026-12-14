import json, os, tempfile, unittest
from helpers import *
import content_inventory as ci

NOW = "2026-12-11T00:00:00+00:00"


def item(i, status="idea", fmt="short", cat="c", **kw):
    d = {"id": i, "title": i.replace("-", " "), "format": fmt, "category": cat, "status": status, "updated_at": NOW}; d.update(kw); return d


class T(unittest.TestCase):
    def test_duplicates(self):
        self.assertTrue(ci.is_duplicate("How Gearboxes Work", ["how gearboxes work!"]))
        self.assertFalse(ci.is_duplicate("How Turbochargers Boost Power", ["How Gearboxes Work"]))

    def test_score_trend_unmeasured_is_not_faked(self):
        s = ci.score_topic(item("a", research={"coverage": 0.8, "sources": 3})); self.assertEqual(s["trend_status"], "unmeasured")
        fake = ci.score_topic(item("a", research={"coverage": 0.8, "sources": 3}, trend={"score_0_100": 99, "source": "guess", "measured_at": NOW}))
        self.assertEqual(fake["trend_status"], "unmeasured"); self.assertEqual(fake["score"], s["score"])
        real = ci.score_topic(item("a", research={"coverage": 0.8, "sources": 3}, trend={"score_0_100": 80, "source": "vidiq", "measured_at": NOW}))
        self.assertEqual(real["trend_status"], "measured"); self.assertGreater(real["score"], s["score"])

    def test_low_research_penalized(self):
        hi = ci.score_topic(item("a", research={"coverage": 0.6, "sources": 2})); lo = ci.score_topic(item("a", research={"coverage": 0.4, "sources": 2}))
        self.assertTrue(lo["research_penalty"]); self.assertLess(lo["score"], hi["score"] / 2 + 1)

    def test_stock_and_plan(self):
        items = [item(f"u{i}", "researched") for i in range(4)] + [item("p", "published")] + [item(f"i{i}", "idea", research={"coverage": 0.9, "sources": 3}) for i in range(10)]
        self.assertEqual(ci.stock(items), 4)
        p = ci.plan_replenishment(items); self.assertEqual(p["stock_shortfall"], 5); self.assertEqual(len(p["promote_ids"]), 5); self.assertIsNone(p["blocked_reason"])
        self.assertEqual(p["needed_long_this_week"], 3)

    def test_plan_blocked_when_pool_small(self):
        p = ci.plan_replenishment([item("x", "idea")]); self.assertIsNotNone(p["blocked_reason"])

    def test_ingest_skips_published_repeats(self):
        items = [item("how-gearboxes-work", "published")]
        out, added = ci.ingest_candidates(items, [{"title": "How Gearboxes Work"}, {"title": "How Lathes Turn Metal"}])
        self.assertEqual(len(added), 1); self.assertEqual(len(out), 2)

    def test_merge_never_loses_and_never_regresses(self):
        remote = [item("a", "published", youtube_video_id="YT1"), item("b", "idea")]
        local = [item("a", "rendered"), item("c", "idea"), item("b", "scripted")]
        m = {i["id"]: i for i in ci.merge_queue(local, remote)}
        self.assertEqual(set(m), {"a", "b", "c"}); self.assertEqual(m["a"]["status"], "published"); self.assertEqual(m["a"]["youtube_video_id"], "YT1"); self.assertEqual(m["b"]["status"], "scripted")

    def test_merge_keeps_video_id_from_loser(self):
        m = ci.merge_queue([item("a", "published")], [item("a", "rendered", youtube_video_id="Z")])
        self.assertEqual(m[0]["youtube_video_id"], "Z")

    def test_catalog_has_40_categories_and_no_scores(self):
        cat = jload(os.path.join(ROOT, "config", "content_catalog.json")); self.assertEqual(len(cat["categories"]), 40)
        keys = {k for c in cat["categories"] for t in c["topics"] for k in t}; self.assertEqual(keys, {"title", "format"})

    def test_cli_apply(self):
        q = os.path.join(tempfile.mkdtemp(), "q.json")
        self.assertEqual(ci.main(["--queue", q, "--catalog", os.path.join(ROOT, "config", "content_catalog.json"), "--apply"]), 0)
        self.assertEqual(len(jload(q)), 80)


if __name__ == "__main__":
    unittest.main()
