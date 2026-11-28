"""Unit tests for acoustic_engine.py covering every function and method."""

import unittest

from acoustic_engine import (
    AcousticEngine,
    TransitionPlan,
    camelot_distance,
    parse_camelot,
)
from track_catalog import TrackCatalog


class TestCamelotHelpers(unittest.TestCase):
    """Tests for Camelot Wheel parsing and circular distance utilities."""

    def test_parse_camelot(self) -> None:
        """Verify Camelot strings split cleanly into wheel number and mode."""
        self.assertEqual(parse_camelot("8A"), (8, "A"))
        self.assertEqual(parse_camelot("12b"), (12, "B"))

    def test_camelot_distance(self) -> None:
        """Verify wrap-around shortest distance on the 12-step Camelot Wheel."""
        self.assertEqual(camelot_distance("8A", "8A"), 0)
        self.assertEqual(camelot_distance("12A", "1A"), 1)
        self.assertEqual(camelot_distance("1A", "7A"), 6)


class TestTransitionPlan(unittest.TestCase):
    """Tests for TransitionPlan serialization."""

    def test_to_dict(self) -> None:
        """Verify TransitionPlan.to_dict converts normalized scores to 0..100."""
        plan = TransitionPlan(
            source_id="trk-01",
            target_id="trk-02",
            compatibility_score=91.45,
            harmonic_score=0.93,
            tempo_score=0.95,
            timbre_score=0.84,
            harmonic_relation="Energy Lift (+1)",
            bpm_delta=2.0,
            bpm_ratio_mode="1:1 Beatmatch",
            crossfade_sec=16,
            eq_strategy="Bass Swap + 16-Beat Phrase Blend",
        )
        data = plan.to_dict()
        self.assertEqual(data["compatibility_score"], 91.5)
        self.assertEqual(data["harmonic_score"], 93.0)
        self.assertEqual(data["crossfade_sec"], 16)


class TestAcousticEngine(unittest.TestCase):
    """Tests for all AcousticEngine scoring and transition methods."""

    def setUp(self) -> None:
        self.catalog = TrackCatalog()
        self.engine = AcousticEngine()

    def test_score_harmonic(self) -> None:
        """Verify harmonic match scoring for identical and adjacent keys."""
        t1 = self.catalog.get_track("trk-01")  # 8A
        t2 = self.catalog.get_track("trk-02")  # 9A
        t3 = self.catalog.get_track("trk-03")  # 8B
        assert t1 and t2 and t3

        same_score, same_label = self.engine.score_harmonic(t1, t1)
        self.assertEqual(same_score, 1.0)
        self.assertEqual(same_label, "Perfect Key Match")

        adj_score, adj_label = self.engine.score_harmonic(t1, t2)
        self.assertGreater(adj_score, 0.9)
        self.assertIn("Energy Lift", adj_label)

        rel_score, rel_label = self.engine.score_harmonic(t1, t3)
        self.assertGreater(rel_score, 0.85)
        self.assertIn("Relative", rel_label)

    def test_score_tempo(self) -> None:
        """Verify direct beatmatch and half/double-time locking."""
        t1 = self.catalog.get_track("trk-01")  # 120 BPM
        t2 = self.catalog.get_track("trk-02")  # 122 BPM
        t_ambient = self.catalog.get_track("trk-12")  # 84 BPM
        t_dnb = self.catalog.get_track("trk-17")  # 172 BPM
        assert t1 and t2 and t_ambient and t_dnb

        score, delta, mode = self.engine.score_tempo(t1, t2)
        self.assertGreater(score, 0.9)
        self.assertEqual(delta, 2.0)
        self.assertEqual(mode, "1:1 Beatmatch")

        _, _, double_mode = self.engine.score_tempo(t_ambient, t_dnb)
        self.assertEqual(double_mode, "Double-Time Lock")

    def test_score_timbre(self) -> None:
        """Verify timbre similarity is 1.0 for identical tracks and lower across genres."""
        t1 = self.catalog.get_track("trk-01")
        t_ambient = self.catalog.get_track("trk-12")
        assert t1 and t_ambient

        self.assertEqual(self.engine.score_timbre(t1, t1), 1.0)
        self.assertLess(self.engine.score_timbre(t1, t_ambient), 0.5)

    def test_build_transition_plan(self) -> None:
        """Verify transition plan picks phrase blend for close matches."""
        t1 = self.catalog.get_track("trk-01")
        t2 = self.catalog.get_track("trk-02")
        assert t1 and t2

        plan = self.engine.build_transition_plan(t1, t2)
        self.assertGreater(plan.compatibility_score, 85.0)
        self.assertEqual(plan.crossfade_sec, 16)
        self.assertIn("Bass Swap", plan.eq_strategy)

    def test_compute_vibe_fit(self) -> None:
        """Verify vibe fit rewards tracks near target energy, valence, and BPM."""
        t1 = self.catalog.get_track("trk-01")
        assert t1
        close_fit = self.engine.compute_vibe_fit(t1, t1.energy, t1.valence, t1.bpm)
        far_fit = self.engine.compute_vibe_fit(t1, 0.1, 0.95, 80.0)
        self.assertEqual(close_fit, 1.0)
        self.assertLess(far_fit, close_fit)


if __name__ == "__main__":
    unittest.main()
