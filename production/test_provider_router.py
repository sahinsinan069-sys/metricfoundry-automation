import unittest
from provider_router import select_provider

class BudgetTests(unittest.TestCase):
    def test_free(self):
        self.assertEqual(select_provider("local_ffmpeg")["cost_minor"],0)
        self.assertEqual(select_provider("local_kokoro")["cost_minor"],0)
    def test_disabled(self):
        with self.assertRaises(PermissionError):
            select_provider("external_video")
    def test_unknown(self):
        with self.assertRaises(PermissionError):
            select_provider("unknown")
    def test_paid(self):
        with self.assertRaises(PermissionError):
            select_provider("paid",{"monthly_budget_minor":0,"allow_paid":False,"providers":[{"id":"paid","enabled":True,"cost_minor":1}]})
    def test_invalid_policy(self):
        with self.assertRaises(ValueError):
            select_provider("local_ffmpeg",{"monthly_budget_minor":1,"allow_paid":False})
if __name__=="__main__":
    unittest.main()
