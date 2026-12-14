import json,unittest
from studio_v4.production_bridge import require_local_render,POLICY
class BridgeTests(unittest.TestCase):
    def test_main_zero_budget(self):
        self.assertEqual(require_local_render()["id"],"local_ffmpeg")
    def test_fail_closed(self):
        base=json.loads(POLICY.read_text())
        for override in ({"allow_unknown_cost":True},{"allow_auto_upgrade":True},{"monthly_budget_minor":1},{"allow_paid":True}):
            with self.assertRaises((ValueError,PermissionError)):
                require_local_render(dict(base,**override))
        with self.assertRaises(PermissionError):
            require_local_render(dict(base,providers=[{"id":"local_ffmpeg","enabled":False,"cost_minor":0}]))
if __name__=="__main__":unittest.main()
