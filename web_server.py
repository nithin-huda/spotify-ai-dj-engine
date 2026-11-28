"""Flask fullstack server and SSE telemetry endpoint for the AI DJ Engine.

Serves multi-page studio views (Studio, Library, Acoustic Lab, Login, Register,
and Profile), session-backed authentication APIs, and real-time SSE updates.
"""

import json
import os
from pathlib import Path
import queue
import threading
import time
from typing import Dict, List, Optional

from flask import (
    Flask,
    Response,
    jsonify,
    request,
    session,
    stream_with_context,
)

from dj_queue_engine import DEFAULT_VIBE_PRESETS, DjQueueEngine
from user_auth import UserProfile, UserStore

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


def _json_payload() -> Dict[str, object]:
    """Safely parse JSON body from an incoming Flask request."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _render_html_page(filename: str) -> Response:
    """Read and serve a static HTML page without Jinja C-extension dependencies."""
    html = (TEMPLATES_DIR / filename).read_text(encoding="utf-8")
    return Response(html, mimetype="text/html")


def create_app(
    engine: Optional[DjQueueEngine] = None,
    user_store: Optional[UserStore] = None,
    start_ticker: bool = False,
) -> Flask:
    """Create and configure the Flask application for the AI DJ platform."""
    app = Flask(__name__)
    app.secret_key = os.environ.get("DJ_SECRET_KEY", "spotify-ai-dj-dev-secret-key")

    dj_engine = engine or DjQueueEngine(db_path="dj_engine.db")
    accounts = user_store or UserStore(db_path="dj_engine.db")
    app.config["DJ_ENGINE"] = dj_engine
    app.config["USER_STORE"] = accounts

    if start_ticker:
        _start_playback_ticker(dj_engine)

    def _current_user() -> Optional[UserProfile]:
        """Resolve the currently signed-in user from Flask session cookie."""
        uid = session.get("user_id")
        if uid is None:
            return None
        return accounts.get_by_id(int(uid))

    # ------------------------------------------------------------------
    # Multi-Page HTML Routes
    # ------------------------------------------------------------------

    @app.route("/")
    def index() -> Response:
        """Render the Spotify AI DJ Engine Studio interface."""
        return _render_html_page("dj_studio.html")

    @app.route("/login")
    def login_page() -> Response:
        """Render the user sign-in page."""
        return _render_html_page("login.html")

    @app.route("/register")
    def register_page() -> Response:
        """Render the new account registration page."""
        return _render_html_page("register.html")

    @app.route("/profile")
    def profile_page() -> Response:
        """Render the authenticated DJ profile page, or redirect to login."""
        if _current_user() is None:
            return Response(
                "",
                status=302,
                headers={"Location": "/login?next=/profile"},
            )
        return _render_html_page("profile.html")

    @app.route("/library")
    def library_page() -> Response:
        """Render the full Track Library & Acoustic Catalog page."""
        return _render_html_page("library.html")

    @app.route("/analytics")
    def analytics_page() -> Response:
        """Render the Acoustic Lab & Camelot Compatibility Matrix page."""
        return _render_html_page("analytics.html")

    # ------------------------------------------------------------------
    # Health & Authentication APIs
    # ------------------------------------------------------------------

    @app.route("/api/health")
    def health() -> Response:
        """Return service health status and catalog summary."""
        tracks = dj_engine.catalog.list_tracks()
        return jsonify(
            {
                "status": "ok",
                "catalog_count": len(tracks),
                "genres": dj_engine.catalog.genres(),
                "users_count": len(accounts.list_users()),
            }
        )

    @app.route("/api/auth/me")
    def auth_me() -> Response:
        """Return current authenticated user session metadata."""
        user = _current_user()
        return jsonify(
            {
                "authenticated": user is not None,
                "user": user.to_dict() if user else None,
            }
        )

    @app.route("/api/auth/register", methods=["POST"])
    def auth_register() -> Response:
        """Register a new DJ account and establish an authenticated session."""
        body = _json_payload()
        try:
            user = accounts.register_user(
                username=str(body.get("username", "")),
                email=str(body.get("email", "")),
                password=str(body.get("password", "")),
                display_name=str(body.get("display_name", "")),
                favorite_genre=str(body.get("favorite_genre", "Melodic House")),
                bio=str(body.get("bio", "")),
                avatar_color=str(body.get("avatar_color", "#1db954")),
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        session["user_id"] = user.user_id
        return jsonify({"authenticated": True, "user": user.to_dict()}), 201

    @app.route("/api/auth/login", methods=["POST"])
    def auth_login() -> Response:
        """Authenticate username or email + password and start user session."""
        body = _json_payload()
        identifier = str(body.get("identifier", ""))
        password = str(body.get("password", ""))
        user = accounts.authenticate(identifier, password)
        if user is None:
            return jsonify({"error": "Invalid username/email or password."}), 401

        session["user_id"] = user.user_id
        if body.get("apply_default_preset"):
            dj_engine.apply_vibe_preset(user.default_preset_id)
        return jsonify({"authenticated": True, "user": user.to_dict()})

    @app.route("/api/auth/logout", methods=["POST"])
    def auth_logout() -> Response:
        """Clear the active user session cookie."""
        session.pop("user_id", None)
        return jsonify({"authenticated": False, "user": None})

    @app.route("/api/profile", methods=["GET", "PUT", "POST"])
    def api_profile() -> Response:
        """Read or update the authenticated DJ profile and acoustic taste DNA."""
        user = _current_user()
        if user is None:
            return jsonify({"error": "Authentication required."}), 401

        if request.method in ("PUT", "POST"):
            body = _json_payload()
            updated = accounts.update_profile(
                user_id=user.user_id,
                display_name=body.get("display_name"),
                bio=body.get("bio"),
                favorite_genre=body.get("favorite_genre"),
                default_preset_id=body.get("default_preset_id"),
                avatar_color=body.get("avatar_color"),
            )
            if updated is None:
                return jsonify({"error": "User not found."}), 404
            user = updated

        boosted_tracks = [
            t.to_dict()
            for tid in sorted(dj_engine.boosted_ids)
            if (t := dj_engine.catalog.get_track(tid)) is not None
        ]
        skipped_tracks = [
            t.to_dict()
            for tid in sorted(dj_engine.skipped_ids)
            if (t := dj_engine.catalog.get_track(tid)) is not None
        ]
        recent_tracks = [
            t.to_dict()
            for tid in dj_engine.history_ids[-8:][::-1]
            if (t := dj_engine.catalog.get_track(tid)) is not None
        ]
        return jsonify(
            {
                "user": user.to_dict(),
                "taste_dna": {
                    "active_preset": dj_engine.active_preset_name,
                    "target_energy": round(dj_engine.target_energy, 2),
                    "target_valence": round(dj_engine.target_valence, 2),
                    "target_bpm": round(dj_engine.target_bpm, 1),
                    "boosted_tracks": boosted_tracks,
                    "skipped_tracks": skipped_tracks,
                    "recent_tracks": recent_tracks,
                    "feedback_history": dj_engine.get_feedback_history(limit=12),
                },
                "presets": [p.to_dict() for p in DEFAULT_VIBE_PRESETS],
                "genres": dj_engine.catalog.genres(),
            }
        )

    # ------------------------------------------------------------------
    # DJ Engine State, Catalog, & Acoustic Analytics APIs
    # ------------------------------------------------------------------

    @app.route("/api/state")
    def get_state() -> Response:
        """Return full real-time deck, vibe, queue, and analytics snapshot."""
        return jsonify(dj_engine.get_state())

    @app.route("/api/catalog")
    def get_catalog() -> Response:
        """Return filtered catalog tracks annotated with compatibility to deck."""
        genre = request.args.get("genre")
        query = request.args.get("q")
        tracks = dj_engine.catalog.list_tracks(genre=genre, query=query)
        current = dj_engine.current_track
        enriched = []
        for track in tracks:
            plan = dj_engine.acoustic.build_transition_plan(
                current, track, harmonic_weight=dj_engine.harmonic_strictness
            )
            item = track.to_dict()
            item["fit_from_deck"] = plan.to_dict()
            enriched.append(item)
        return jsonify(
            {
                "tracks": enriched,
                "genres": dj_engine.catalog.genres(),
            }
        )

    @app.route("/api/analytics/compatibility")
    def get_compatibility() -> Response:
        """Compute transition plan between any two catalog tracks."""
        source_id = request.args.get("source", dj_engine.current_track.track_id)
        target_id = request.args.get("target", "")
        source = dj_engine.catalog.get_track(source_id)
        target = dj_engine.catalog.get_track(target_id)
        if source is None or target is None:
            return jsonify({"error": "Invalid source or target track_id"}), 404
        plan = dj_engine.acoustic.build_transition_plan(
            source, target, harmonic_weight=dj_engine.harmonic_strictness
        )
        return jsonify(plan.to_dict())

    @app.route("/api/analytics/overview")
    def get_analytics_overview() -> Response:
        """Return genre statistics, Camelot counts, and transition matrix sample."""
        tracks = dj_engine.catalog.list_tracks()
        genre_buckets: Dict[str, List[object]] = {}
        camelot_counts: Dict[str, int] = {}
        for trk in tracks:
            genre_buckets.setdefault(trk.genre, []).append(trk)
            camelot_counts[trk.camelot_code] = (
                camelot_counts.get(trk.camelot_code, 0) + 1
            )

        genre_summary = []
        for genre_name, items in sorted(genre_buckets.items()):
            count = len(items)
            genre_summary.append(
                {
                    "genre": genre_name,
                    "count": count,
                    "avg_bpm": round(sum(t.bpm for t in items) / count, 1),
                    "avg_energy": round(sum(t.energy for t in items) / count, 2),
                    "avg_valence": round(sum(t.valence for t in items) / count, 2),
                    "avg_danceability": round(
                        sum(t.danceability for t in items) / count, 2
                    ),
                }
            )

        # Build an 8x8 compatibility heatmap over top catalog tracks.
        matrix_tracks = tracks[:8]
        matrix_rows = []
        for src in matrix_tracks:
            cells = []
            for dst in matrix_tracks:
                plan = dj_engine.acoustic.build_transition_plan(
                    src, dst, harmonic_weight=dj_engine.harmonic_strictness
                )
                cells.append(
                    {
                        "target_id": dst.track_id,
                        "score": round(plan.compatibility_score, 1),
                        "relation": plan.harmonic_relation,
                    }
                )
            matrix_rows.append(
                {
                    "track_id": src.track_id,
                    "title": src.title,
                    "camelot_code": src.camelot_code,
                    "bpm": src.bpm,
                    "cells": cells,
                }
            )

        return jsonify(
            {
                "genre_summary": genre_summary,
                "camelot_counts": camelot_counts,
                "matrix": matrix_rows,
                "feedback_history": dj_engine.get_feedback_history(limit=15),
                "current_track": dj_engine.current_track.to_dict(),
            }
        )

    @app.route("/api/deck/play-pause", methods=["POST"])
    def deck_play_pause() -> Response:
        """Toggle or explicitly set deck playback status."""
        body = _json_payload()
        playing = body.get("playing")
        dj_engine.toggle_play_pause(
            playing=bool(playing) if playing is not None else None
        )
        return jsonify(dj_engine.get_state())

    @app.route("/api/deck/next", methods=["POST"])
    def deck_next() -> Response:
        """Advance cleanly to the top queued track."""
        dj_engine.advance_track()
        return jsonify(dj_engine.get_state())

    @app.route("/api/deck/skip", methods=["POST"])
    def deck_skip() -> Response:
        """Trigger AI adaptive skip and recalibrate the queue."""
        dj_engine.skip_track()
        return jsonify(dj_engine.get_state())

    @app.route("/api/deck/seek", methods=["POST"])
    def deck_seek() -> Response:
        """Seek playback cursor to a given second offset."""
        body = _json_payload()
        position = float(body.get("position_sec", 0.0))
        dj_engine.seek(position)
        return jsonify(dj_engine.get_state())

    @app.route("/api/deck/load", methods=["POST"])
    def deck_load() -> Response:
        """Load a specific catalog track directly onto the active deck."""
        body = _json_payload()
        track_id = str(body.get("track_id", ""))
        if dj_engine.load_track(track_id) is None:
            return jsonify({"error": "Track not found"}), 404
        return jsonify(dj_engine.get_state())

    @app.route("/api/vibe/preset", methods=["POST"])
    def vibe_preset() -> Response:
        """Activate a named acoustic vibe preset."""
        body = _json_payload()
        preset_id = str(body.get("preset_id", ""))
        if not dj_engine.apply_vibe_preset(preset_id):
            return jsonify({"error": "Unknown preset_id"}), 404
        return jsonify(dj_engine.get_state())

    @app.route("/api/vibe/targets", methods=["POST"])
    def vibe_targets() -> Response:
        """Update custom Energy, Valence, BPM, or Harmonic Strictness."""
        body = _json_payload()
        dj_engine.update_vibe_targets(
            target_energy=body.get("target_energy"),
            target_valence=body.get("target_valence"),
            target_bpm=body.get("target_bpm"),
            harmonic_strictness=body.get("harmonic_strictness"),
        )
        return jsonify(dj_engine.get_state())

    @app.route("/api/feedback/boost", methods=["POST"])
    def feedback_boost() -> Response:
        """Record positive boost for current or specified track."""
        body = _json_payload()
        track_id = body.get("track_id")
        boosted = dj_engine.boost_track(
            str(track_id) if track_id is not None else None
        )
        if boosted is None:
            return jsonify({"error": "Track not found"}), 404
        return jsonify(dj_engine.get_state())

    @app.route("/api/queue/inject", methods=["POST"])
    def queue_inject() -> Response:
        """Inject a track into the queue at a requested slot index."""
        body = _json_payload()
        track_id = str(body.get("track_id", ""))
        position = int(body.get("position", 0))
        if not dj_engine.inject_track(track_id, position=position):
            return jsonify({"error": "Track not found"}), 404
        return jsonify(dj_engine.get_state())

    @app.route("/api/queue/lock", methods=["POST"])
    def queue_lock() -> Response:
        """Toggle lock flag on a queued track."""
        body = _json_payload()
        track_id = str(body.get("track_id", ""))
        if dj_engine.toggle_lock(track_id) is None:
            return jsonify({"error": "Track not in queue"}), 404
        return jsonify(dj_engine.get_state())

    @app.route("/api/queue/remove", methods=["POST"])
    def queue_remove() -> Response:
        """Remove a queued track and allow AI backfill."""
        body = _json_payload()
        track_id = str(body.get("track_id", ""))
        if not dj_engine.remove_from_queue(track_id):
            return jsonify({"error": "Track not in queue"}), 404
        return jsonify(dj_engine.get_state())

    @app.route("/api/queue/move", methods=["POST"])
    def queue_move() -> Response:
        """Move a queued track up (-1) or down (+1)."""
        body = _json_payload()
        track_id = str(body.get("track_id", ""))
        direction = int(body.get("direction", -1))
        if not dj_engine.move_queue_item(track_id, direction):
            return jsonify({"error": "Cannot move track"}), 400
        return jsonify(dj_engine.get_state())

    @app.route("/api/queue/regenerate", methods=["POST"])
    def queue_regenerate() -> Response:
        """Re-optimize all unlocked queue slots immediately."""
        dj_engine.regenerate_queue(preserve_locked=True)
        return jsonify(dj_engine.get_state())

    @app.route("/api/stream")
    def stream_events() -> Response:
        """Stream real-time engine updates to the browser via SSE."""
        subscriber = dj_engine.subscribe()

        def event_generator():
            try:
                initial = json.dumps(
                    {"event": "connected", "state": dj_engine.get_state()}
                )
                yield f"data: {initial}\n\n"
                while True:
                    try:
                        msg = subscriber.get(timeout=2.0)
                        yield f"data: {json.dumps(msg)}\n\n"
                    except queue.Empty:
                        pulse = json.dumps(
                            {
                                "event": "tick",
                                "deck": {
                                    "playback_position_sec": round(
                                        dj_engine.playback_position_sec, 1
                                    ),
                                    "is_playing": dj_engine.is_playing,
                                    "track_id": dj_engine.current_track.track_id,
                                },
                            }
                        )
                        yield f"data: {pulse}\n\n"
            finally:
                dj_engine.unsubscribe(subscriber)

        return Response(
            stream_with_context(event_generator()),
            mimetype="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    return app


def _start_playback_ticker(engine: DjQueueEngine) -> threading.Thread:
    """Launch a daemon background loop advancing playback when active."""

    def _run() -> None:
        while True:
            time.sleep(1.0)
            engine.tick(1.0)

    worker = threading.Thread(target=_run, daemon=True, name="dj-playback-ticker")
    worker.start()
    return worker


def run_server(host: str = "127.0.0.1", port: int = 5050) -> None:
    """Start the production-ready Flask development server for AI DJ Studio."""
    app = create_app(start_ticker=True)
    app.run(host=host, port=port, debug=False, threaded=True)


if __name__ == "__main__":
    run_server()
