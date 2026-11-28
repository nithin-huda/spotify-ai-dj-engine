"""Entrypoint showcasing each module of the Spotify AI DJ Engine platform.

Follows the project showcase architecture: distinct functionality lives in
dedicated modules, while `main()` invokes focused `example_*` functions.
"""

import argparse
from typing import Dict, List

from acoustic_engine import AcousticEngine
from dj_persona import DjPersona
from dj_queue_engine import DjQueueEngine
from track_catalog import TrackCatalog
from user_auth import UserStore
from web_server import create_app, run_server


def example_track_catalog() -> List[str]:
    """Showcase TrackCatalog filtering and Camelot metadata lookup."""
    catalog = TrackCatalog()
    melodic = catalog.list_tracks(genre="Melodic House")
    print(f"[Catalog] Total genres: {len(catalog.genres())}, "
          f"Melodic House tracks: {len(melodic)}")
    return [track.track_id for track in melodic]


def example_acoustic_engine() -> float:
    """Showcase AcousticEngine harmonic, tempo, and transition planning."""
    catalog = TrackCatalog()
    acoustic = AcousticEngine()
    track_a = catalog.get_track("trk-01")
    track_b = catalog.get_track("trk-02")
    assert track_a is not None and track_b is not None
    plan = acoustic.build_transition_plan(track_a, track_b)
    print(f"[Acoustic] {track_a.title} ({track_a.camelot_code}) -> "
          f"{track_b.title} ({track_b.camelot_code}): "
          f"{plan.compatibility_score}% ({plan.eq_strategy})")
    return plan.compatibility_score


def example_dj_persona() -> str:
    """Showcase DjPersona telemetry-driven transition commentary."""
    catalog = TrackCatalog()
    acoustic = AcousticEngine()
    persona = DjPersona()
    track_a = catalog.get_track("trk-01")
    track_b = catalog.get_track("trk-02")
    assert track_a is not None and track_b is not None
    plan = acoustic.build_transition_plan(track_a, track_b)
    callout = persona.build_transition_callout(track_a, track_b, plan)
    print(f"[Persona] {callout.headline}: {callout.script}")
    return callout.script


def example_dj_queue_engine() -> Dict[str, object]:
    """Showcase DjQueueEngine preset switching and adaptive skip steering."""
    engine = DjQueueEngine(db_path=":memory:")
    try:
        engine.apply_vibe_preset("sunrise-euphoria")
        engine.boost_track()
        engine.skip_track()
        snapshot = engine.get_state()
        print(f"[Queue] Now playing '{snapshot['deck']['current_track']['title']}', "
              f"Avg Transition Fit: "
              f"{snapshot['analytics']['average_transition_fit']}%")
        return snapshot
    finally:
        engine.close()


def example_user_auth() -> str:
    """Showcase UserStore registration, login authentication, and updates."""
    store = UserStore(db_path=":memory:")
    try:
        profile = store.register_user(
            username="dj_showcase",
            email="showcase@spotifyaidj.local",
            password="secret123",
            display_name="DJ Showcase",
        )
        authed = store.authenticate("dj_showcase", "secret123")
        assert authed is not None
        updated = store.update_profile(
            authed.user_id, default_preset_id="peak-hour-club"
        )
        assert updated is not None
        print(f"[Auth] Registered & verified @{updated.username} "
              f"(preset={updated.default_preset_id})")
        return updated.username
    finally:
        store.close()


def example_web_server(serve: bool = False, port: int = 5050) -> int:
    """Showcase Flask AI DJ web server creation or start the live server."""
    if serve:
        run_server(port=port)
        return 200
    engine = DjQueueEngine(db_path=":memory:")
    users = UserStore(db_path=":memory:")
    try:
        app = create_app(engine=engine, user_store=users, start_ticker=False)
        client = app.test_client()
        response = client.get("/api/health")
        print(f"[WebServer] GET /api/health -> {response.status_code} "
              f"{response.get_json()}")
        return response.status_code
    finally:
        engine.close()
        users.close()


def main() -> None:
    """Invoke each module showcase function cleanly."""
    example_track_catalog()
    example_acoustic_engine()
    example_dj_persona()
    example_dj_queue_engine()
    example_user_auth()
    example_web_server()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Spotify AI DJ Engine Entrypoint")
    parser.add_argument("--serve", action="store_true", help="Launch live web UI")
    parser.add_argument("--port", type=int, default=5050, help="Server TCP port")
    args = parser.parse_args()
    if args.serve:
        example_web_server(serve=True, port=args.port)
    else:
        main()
