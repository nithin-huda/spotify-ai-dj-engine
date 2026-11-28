"""Unit tests for track_catalog.py covering every function and method."""

import unittest

from track_catalog import (
    Track,
    TrackCatalog,
    format_key_name,
    generate_waveform_peaks,
    to_camelot_code,
)


class TestTrackCatalogUtilities(unittest.TestCase):
    """Tests for module-level key, Camelot, and waveform helpers."""

    def test_to_camelot_code(self) -> None:
        """Verify pitch class and mode map accurately to Camelot notation."""
        self.assertEqual(to_camelot_code(9, 0), "8A")
        self.assertEqual(to_camelot_code(0, 1), "8B")
        self.assertEqual(to_camelot_code(21, 0), "8A")

    def test_format_key_name(self) -> None:
        """Verify pitch class and mode format to readable musical key strings."""
        self.assertEqual(format_key_name(9, 0), "A Minor")
        self.assertEqual(format_key_name(0, 1), "C Major")

    def test_generate_waveform_peaks(self) -> None:
        """Verify generated waveform length and bounded peak values."""
        peaks = generate_waveform_peaks(seed_index=2, energy=0.8, danceability=0.7, bars=32)
        self.assertEqual(len(peaks), 32)
        self.assertTrue(all(0.12 <= p <= 0.98 for p in peaks))


class TestTrackModel(unittest.TestCase):
    """Tests for Track properties and serialization."""

    def setUp(self) -> None:
        self.track = Track(
            track_id="trk-test",
            title="Test Pulse",
            artist="Test Artist",
            album="Test Album",
            genre="House",
            duration_sec=200,
            bpm=122.0,
            musical_key=4,
            mode=0,
            energy=0.75,
            valence=0.5,
            danceability=0.8,
            acousticness=0.1,
            instrumentalness=0.6,
            loudness_db=-6.0,
            spectral_centroid_hz=2100,
            accent_color="#1db954",
            waveform_peaks=[0.4, 0.7],
        )

    def test_camelot_code_property(self) -> None:
        """Verify Track.camelot_code returns expected wheel code."""
        self.assertEqual(self.track.camelot_code, "9A")

    def test_key_label_property(self) -> None:
        """Verify Track.key_label returns expected key label."""
        self.assertEqual(self.track.key_label, "E Minor")

    def test_to_dict(self) -> None:
        """Verify Track.to_dict includes computed Camelot and key metadata."""
        payload = self.track.to_dict()
        self.assertEqual(payload["track_id"], "trk-test")
        self.assertEqual(payload["camelot_code"], "9A")
        self.assertEqual(payload["key_label"], "E Minor")
        self.assertEqual(payload["waveform_peaks"], [0.4, 0.7])


class TestTrackCatalog(unittest.TestCase):
    """Tests for TrackCatalog query, lookup, genre, and mutation methods."""

    def setUp(self) -> None:
        self.catalog = TrackCatalog()

    def test_list_tracks_filtering(self) -> None:
        """Verify list_tracks supports full list, genre filter, and search query."""
        all_tracks = self.catalog.list_tracks()
        self.assertGreaterEqual(len(all_tracks), 20)

        house_tracks = self.catalog.list_tracks(genre="Deep House")
        self.assertTrue(all(t.genre == "Deep House" for t in house_tracks))

        query_tracks = self.catalog.list_tracks(query="8A")
        self.assertTrue(any(t.camelot_code == "8A" for t in query_tracks))

    def test_get_track(self) -> None:
        """Verify get_track retrieves known IDs and returns None for missing."""
        self.assertIsNotNone(self.catalog.get_track("trk-01"))
        self.assertIsNone(self.catalog.get_track("non-existent"))

    def test_genres(self) -> None:
        """Verify genres returns sorted unique genre names."""
        genres = self.catalog.genres()
        self.assertEqual(genres, sorted(set(genres)))
        self.assertIn("Melodic House", genres)

    def test_add_track(self) -> None:
        """Verify add_track inserts a new track and retrieves it cleanly."""
        custom = Track(
            track_id="trk-custom",
            title="Custom Signal",
            artist="Unit Tester",
            album="Suite",
            genre="Synthwave",
            duration_sec=190,
            bpm=124.0,
            musical_key=0,
            mode=1,
            energy=0.8,
            valence=0.6,
            danceability=0.8,
            acousticness=0.1,
            instrumentalness=0.7,
            loudness_db=-5.5,
            spectral_centroid_hz=2300,
            accent_color="#00d4ff",
            waveform_peaks=[0.5] * 10,
        )
        added = self.catalog.add_track(custom)
        self.assertEqual(added.track_id, "trk-custom")
        self.assertEqual(self.catalog.get_track("trk-custom"), custom)


if __name__ == "__main__":
    unittest.main()
