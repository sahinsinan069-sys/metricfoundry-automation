import unittest
from datetime import date
from audience_market_plan import pilot_calendar, geography, plan

def fixture(rows):
    return {"columnHeaders":[{"name":k} for k in ("country","views","engagedViews","estimatedMinutesWatched","subscribersGained")],"rows":rows}

class MarketPlanTests(unittest.TestCase):
    def test_calendar_counts(self):
        rows=pilot_calendar(date(2026,12,21))
        self.assertEqual(len(rows),16)
        self.assertEqual(sum(r["format"]=="long" for r in rows),4)
        self.assertEqual(sum(r["format"]=="short" for r in rows),12)
        self.assertTrue(all(not r["publish_authorized"] for r in rows))
        self.assertEqual(len({r["utc"] for r in rows}),16)
    def test_winter_zones(self):
        r=pilot_calendar(date(2026,12,21),1)
        self.assertEqual(r[0]["utc"],"2026-12-23T23:00:00+00:00")
        self.assertTrue(r[0]["local_times"]["istanbul"].startswith("2026-12-24T02:00"))
        self.assertEqual(r[1]["utc"],"2026-12-24T18:00:00+00:00")
        self.assertEqual(r[3]["utc"],"2026-12-27T07:00:00+00:00")
    def test_dst(self):
        r=pilot_calendar(date(2027,3,8),2)
        self.assertEqual(r[0]["utc"],"2027-03-10T23:00:00+00:00")
        self.assertEqual(r[4]["utc"],"2027-03-17T22:00:00+00:00")
    def test_bad_calendar(self):
        for d,n in [(date(2026,12,22),4),(date(2026,12,21),0),(date(2026,12,21),True)]:
            with self.assertRaises(ValueError): pilot_calendar(d,n)
    def test_reported_not_channel_total(self):
        r=geography(fixture([["US",80,30,40,1],["CA",20,10,10,0],["ZZ",10,1,5,0]]))
        self.assertAlmostEqual(r["target_markets"]["US"]["views_share_of_reported"],80/110)
        self.assertIsNone(r["target_markets"]["GB"]["views"])
        self.assertFalse(r["target_markets"]["AU"]["reported"])
        self.assertEqual(r["unidentified_country"]["views"],10)
    def test_null_and_zero(self):
        r=geography(fixture([["US",10,2,None,0],["CA",0,0,0,0]]))
        self.assertIsNone(r["reported_totals"]["estimatedMinutesWatched"])
        self.assertEqual(r["target_markets"]["CA"]["views_share_of_reported"],0)
        self.assertIsNone(geography(fixture([]))["reported_totals"]["views"])
    def test_invalid_metrics(self):
        for rows in [[["US",-1,0,0,0]],[["US",True,0,0,0]],[["US",float("nan"),0,0,0]],[["US",1,0,0,0],["US",2,0,0,0]]]:
            with self.assertRaises(ValueError): geography(fixture(rows))
    def test_policy_integration(self):
        p=plan(date(2026,12,21),1)
        self.assertTrue(p["publication_hold"])
        self.assertFalse(p["long_runtime_enabled"])
        self.assertEqual(p["production_capacity_goals"],{"shorts_per_day":3,"long_per_week":3})
        self.assertEqual(p["pilot_targets"],{"long_per_week":1,"short_per_week":3})
