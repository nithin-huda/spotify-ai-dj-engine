"""Unit tests for main.py showcase functions and main entrypoint."""

import unittest

import main as app_main


class TestMainShowcase(unittest.TestCase):
    """Verify every showcase function and main() executes cleanly."""

    def test_example_track_catalog(self) -> None:
        """Verify example_track_catalog returns Melodic House track IDs."""
        ids = app_main.example_track_catalog()
        self.assertIn("trk-01", ids)

    def test_example_acoustic_engine(self) -> None:
        """Verify example_acoustic_engine returns a valid compatibility score."""
        score = app_main.example_acoustic_engine()
        self.assertGreater(score, 80.0)

    def test_example_dj_persona(self) -> None:
        """Verify example_dj_persona generates non-empty DJ commentary."""
        script = app_main.example_dj_persona()
        self.assertIn("Solaris Echo", script)

    def test_example_dj_queue_engine(self) -> None:
        """Verify example_dj_queue_engine returns a populated state snapshot."""
        snapshot = app_main.example_dj_queue_engine()
        self.assertIn("deck", snapshot)
        self.assertIn("queue", snapshot)

    def test_example_user_auth(self) -> None:
        """Verify example_user_auth registers, authenticates, and updates user."""
        username = app_main.example_user_auth()
        self.assertEqual(username, "dj_showcase")

    def test_example_web_server(self) -> None:
        """Verify example_web_server verifies health endpoint with status 200."""
        status = app_main.example_web_server(serve=False)
        self.assertEqual(status, 200)

    def test_main(self) -> None:
        """Verify main() runs all showcase methods without raising."""
        app_main.main()


if __name__ == "__main__":
    unittest.main()
