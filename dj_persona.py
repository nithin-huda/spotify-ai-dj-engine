"""AI DJ Persona ("DJ X") commentary and transition narrative generator.

Produces context-aware spoken-style announcements grounded in real-time
acoustic telemetry, Camelot harmonic transitions, and adaptive feedback.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict

from acoustic_engine import TransitionPlan
from track_catalog import Track


@dataclass(frozen=True)
class DjCommentary:
    """Represents a single AI DJ announcement entry in the studio feed."""

    timestamp_iso: str
    event_type: str
    headline: str
    script: str
    track_id: str

    def to_dict(self) -> Dict[str, str]:
        """Serialize commentary entry to a JSON-friendly dictionary."""
        return {
            "timestamp_iso": self.timestamp_iso,
            "event_type": self.event_type,
            "headline": self.headline,
            "script": self.script,
            "track_id": self.track_id,
        }


class DjPersona:
    """Generates Spotify AI DJ style commentary from acoustic transitions."""

    def _now_iso(self) -> str:
        """Return current UTC ISO-8601 timestamp string."""
        return datetime.now(timezone.utc).strftime("%H:%M:%S UTC")

    def build_session_intro(self, track: Track, vibe_name: str) -> DjCommentary:
        """Create the opening DJ commentary when a session or preset starts."""
        script = (
            f"Locking into {vibe_name} mode. Starting things off with "
            f"'{track.title}' by {track.artist} at {int(round(track.bpm))} BPM "
            f"in {track.key_label} ({track.camelot_code})."
        )
        return DjCommentary(
            timestamp_iso=self._now_iso(),
            event_type="session_intro",
            headline=f"Session Locked: {vibe_name}",
            script=script,
            track_id=track.track_id,
        )

    def build_transition_callout(
        self,
        from_track: Track,
        to_track: Track,
        plan: TransitionPlan,
    ) -> DjCommentary:
        """Describe why the incoming track was selected and how it mixes in."""
        bpm_from = int(round(from_track.bpm))
        bpm_to = int(round(to_track.bpm))
        script = (
            f"Up next, '{to_track.title}' by {to_track.artist}. "
            f"We're executing a {plan.harmonic_relation.lower()} from "
            f"{from_track.camelot_code} to {to_track.camelot_code} "
            f"({bpm_from} to {bpm_to} BPM) with a {plan.crossfade_sec}s "
            f"{plan.eq_strategy.lower()} — {plan.compatibility_score:.0f}% match."
        )
        return DjCommentary(
            timestamp_iso=self._now_iso(),
            event_type="transition",
            headline=f"Mix Ready • {plan.compatibility_score:.0f}% Fit",
            script=script,
            track_id=to_track.track_id,
        )

    def build_skip_adaptation(
        self,
        skipped_track: Track,
        next_track: Track,
        target_energy: float,
        target_bpm: float,
    ) -> DjCommentary:
        """Explain how the AI DJ adapted the queue after a listener skip."""
        energy_pct = int(round(target_energy * 100))
        script = (
            f"Got it — skipping '{skipped_track.title}'. I've recalibrated the "
            f"vibe vector toward {energy_pct}% energy and {int(round(target_bpm))} BPM, "
            f"pivoting immediately into '{next_track.title}' by {next_track.artist}."
        )
        return DjCommentary(
            timestamp_iso=self._now_iso(),
            event_type="adaptation",
            headline="Queue Recalibrated After Skip",
            script=script,
            track_id=next_track.track_id,
        )

    def build_boost_callout(
        self,
        boosted_track: Track,
        target_energy: float,
        target_valence: float,
    ) -> DjCommentary:
        """Acknowledge a positive boost and explain the target shift."""
        script = (
            f"Noted that boost on '{boosted_track.title}'. Pulling upcoming picks "
            f"closer to {int(round(target_energy * 100))}% energy and "
            f"{int(round(target_valence * 100))}% mood positivity."
        )
        return DjCommentary(
            timestamp_iso=self._now_iso(),
            event_type="boost",
            headline=f"Vibe Anchored to {boosted_track.title}",
            script=script,
            track_id=boosted_track.track_id,
        )
