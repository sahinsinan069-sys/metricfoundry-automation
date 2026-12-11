import unittest
from helpers import *
import whisper_script_match as w

SCRIPT = "Gearboxes trade speed for torque. Power flows through the gears."
SRT = "1\n00:00:00,000 --> 00:00:02,500\nGearboxes trade speed for torque.\n\n2\n00:00:02,600 --> 00:00:06,000\nPower flows through the gears.\n"


class T(unittest.TestCase):
    def test_wer(self):
        self.assertEqual(w.word_error_rate("a b c", "a b c"), 0)
        self.assertAlmostEqual(w.word_error_rate("a b c d", "a x c d"), 0.25)
        self.assertEqual(w.word_error_rate("", ""), 0.0)

    def test_normalize_turkish_and_punct(self):
        self.assertEqual(w.normalize_text("Hız, TORK!"), "hız tork")
        self.assertEqual(w.normalize_text("İstanbul"), "istanbul")

    def test_parse_srt(self):
        c = w.parse_srt(SRT)
        self.assertEqual(len(c), 2); self.assertAlmostEqual(c[1]["start"], 2.6)

    def test_pass_with_transcript(self):
        r = w.check(SCRIPT, SRT, SCRIPT, duration=6.0)
        self.assertEqual(r["status"], "PASSED"); self.assertEqual(r["evidence"]["scope"], "text_consistency_only")

    def test_no_transcript_is_not_run(self):
        self.assertEqual(w.check(SCRIPT, SRT, None, 6.0)["status"], "NOT_RUN")

    def test_voice_mismatch_critical(self):
        r = w.check(SCRIPT, SRT, "completely different narration text here", 6.0)
        self.assertEqual(r["status"], "FAILED")
        self.assertIn("VOICE_SCRIPT_MISMATCH", [f["code"] for f in r["evidence"]["findings"]])

    def test_subtitle_mismatch(self):
        bad = SRT.replace("Gearboxes trade speed for torque.", "Something else entirely different.")
        self.assertEqual(w.check(SCRIPT, bad, SCRIPT, 6.0)["status"], "FAILED")

    def test_overlap_fast_and_past_end(self):
        srt = "1\n00:00:00,000 --> 00:00:01,000\n" + "x" * 60 + "\n\n2\n00:00:00,500 --> 00:00:09,000\nok\n"
        codes = {f["code"] for f in w.subtitle_findings(w.parse_srt(srt), 5.0, w.DEFAULTS)}
        self.assertTrue({"CUE_TOO_FAST", "CUE_OVERLAP", "SUBTITLE_PAST_END"} <= codes)

    def test_empty_srt_and_script(self):
        self.assertEqual(w.check(SCRIPT, "", SCRIPT, 6.0)["status"], "FAILED")
        self.assertEqual(w.check("", SRT, SCRIPT, 6.0)["status"], "NOT_RUN")

    def test_transcribe_unavailable(self):
        try:
            import whisper  # noqa
            self.skipTest("whisper kurulu")
        except ImportError:
            with self.assertRaises(w.BackendUnavailable):
                w.transcribe("x.mp4")


if __name__ == "__main__":
    unittest.main()
