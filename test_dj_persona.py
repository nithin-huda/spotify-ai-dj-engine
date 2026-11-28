"""Unit tests for dj_persona.py covering every class and method."""

import unittest

from acoustic_engine import AcousticEngine
from dj_persona import DjCommentary, DjPersona
from track_catalog import TrackCatalog


class TestDjPersona(unittest.TestCase):
    """Tests for DjCommentary serialization and DjPersona callouts."""

    def setUp(self) -> None:
        self.catalog = TrackCatalog()
        self.acoustic = AcousticEngine()
        self.persona = DjPersona()
        self.track_a = self.catalog.get_track("trk-01")
        self.track_b = self.catalog.get_track("trk-02")
        assert self.track_a is not None and self.track_b is not None

    def test_commentary_to_dict(self) -> None:
        """Verify DjCommentary.to_dict returns all structured fields."""
        entry = DjCommentary(
            timestamp_iso="12:00:00 UTC",
            event_type="transition",
            headline="Test Mix",
            script="Hello DJ",
            track_id="trk-01",
        )
        self.assertEqual(entry.to_dict()["headline"], "Test Mix")
        self.assertEqual(entry.to_dict()["track_id"], "trk-01")

    def test_build_session_intro(self) -> None:
        """Verify session intro commentary references preset name and track."""
        intro = self.persona.build_session_intro(self.track_a, "Late Night Drive")
        self.assertEqual(intro.event_type, "session_intro")
        self.assertIn("Late Night Drive", intro.script)
        self.assertIn(self.track_a.title, intro.script)

    def test_build_transition_callout(self) -> None:
        """Verify transition callout references Camelot codes and EQ strategy."""
        plan = self.acoustic.build_transition_plan(self.track_a, self.track_b)
        callout = self.persona.build_transition_callout(self.track_a, self.track_b, plan)
        self.assertEqual(callout.event_type, "transition")
        self.assertIn(self.track_b.title, callout.script)
        self.assertIn(self.track_b.camelot_code, callout.script)

    def test_build_skip_adaptation(self) -> None:
        """Verify skip adaptation explains target recalibration."""
        msg = self.persona.build_skip_adaptation(
            self.track_a, self.track_b, target_energy=0.82, target_bpm=124.0
        )
        self.assertEqual(msg.event_type, "adaptation")
        self.assertIn("82% energy", msg.script)
        self.assertIn(self.track_b.title, msg.script)

    def test_build_boost_callout(self) -> None:
        """Verify boost callout confirms target shift toward boosted track."""
        msg = self.persona.build_boost_callout(
            self.track_a, target_energy=0.75, target_valence=0.55
        )
        self.assertEqual(msg.event_type, "boost")
        self.assertIn("75% energy", msg.script)


if __name__ == "__main__":
    unittest.main()
