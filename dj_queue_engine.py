"""Real-time AI DJ queue optimization, vibe steering, and state engine.

Manages active playback telemetry, adaptive queue scoring, listener feedback
persistence (SQLite), locked queue slots, and Server-Sent Events (SSE) dispatch.
"""

from dataclasses import dataclass, field
import queue
import sqlite3
import threading
from typing import Dict, List, Optional, Tuple

from acoustic_engine import AcousticEngine, TransitionPlan
from dj_persona import DjCommentary, DjPersona
from track_catalog import Track, TrackCatalog


@dataclass(frozen=True)
class VibePreset:
    """Named acoustic target profile for one-click DJ mood switching."""

    preset_id: str
    name: str
    description: str
    target_energy: float
    target_valence: float
    target_bpm: float
    harmonic_strictness: float
    seed_track_id: str

    def to_dict(self) -> Dict[str, object]:
        """Serialize vibe preset to dictionary."""
        return {
            "preset_id": self.preset_id,
            "name": self.name,
            "description": self.description,
            "target_energy": self.target_energy,
            "target_valence": self.target_valence,
            "target_bpm": self.target_bpm,
            "harmonic_strictness": self.harmonic_strictness,
            "seed_track_id": self.seed_track_id,
        }


DEFAULT_VIBE_PRESETS: List[VibePreset] = [
    VibePreset(
        preset_id="late-night-drive",
        name="Late Night Drive",
        description="Hypnotic melodic house & deep grooves around 120 BPM",
        target_energy=0.70,
        target_valence=0.45,
        target_bpm=120.0,
        harmonic_strictness=0.50,
        seed_track_id="trk-01",
    ),
    VibePreset(
        preset_id="peak-hour-club",
        name="Peak Hour Club",
        description="High-energy techno & driving synthwave lifts at 126-130 BPM",
        target_energy=0.88,
        target_valence=0.44,
        target_bpm=127.0,
        harmonic_strictness=0.55,
        seed_track_id="trk-08",
    ),
    VibePreset(
        preset_id="sunrise-euphoria",
        name="Sunrise Euphoria",
        description="Uplifting nu-disco & progressive anthems with bright valence",
        target_energy=0.78,
        target_valence=0.82,
        target_bpm=120.0,
        harmonic_strictness=0.45,
        seed_track_id="trk-23",
    ),
    VibePreset(
        preset_id="focus-flow",
        name="Focus Flow",
        description="Warm lo-fi & acoustic downtempo textures around 90 BPM",
        target_energy=0.33,
        target_valence=0.49,
        target_bpm=90.0,
        harmonic_strictness=0.40,
        seed_track_id="trk-05",
    ),
    VibePreset(
        preset_id="neo-soul-lounge",
        name="Neo-Soul Lounge",
        description="Silky mid-tempo grooves & soulful harmonic blends",
        target_energy=0.50,
        target_valence=0.69,
        target_bpm=98.0,
        harmonic_strictness=0.42,
        seed_track_id="trk-15",
    ),
]


@dataclass
class QueueItem:
    """Represents a single queued track with explainability and transition plan."""

    track: Track
    transition_plan: TransitionPlan
    total_score: float
    vibe_fit_score: float
    diversity_score: float
    locked: bool = False
    injected: bool = False
    reason_tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        """Serialize queue item including track and transition explainability."""
        return {
            "track": self.track.to_dict(),
            "transition_plan": self.transition_plan.to_dict(),
            "total_score": round(self.total_score, 1),
            "vibe_fit_score": round(self.vibe_fit_score * 100, 1),
            "diversity_score": round(self.diversity_score * 100, 1),
            "locked": self.locked,
            "injected": self.injected,
            "reason_tags": list(self.reason_tags),
        }


def _clamp(value: float, low: float, high: float) -> float:
    """Clamp numeric value into [low, high]."""
    return min(high, max(low, value))


class DjQueueEngine:
    """Real-time stateful AI DJ queue coordinator and telemetry publisher."""

    def __init__(
        self,
        catalog: Optional[TrackCatalog] = None,
        acoustic_engine: Optional[AcousticEngine] = None,
        persona: Optional[DjPersona] = None,
        db_path: str = ":memory:",
        queue_length: int = 6,
    ) -> None:
        """Initialize the AI DJ engine, SQLite feedback store, and live queue."""
        self.catalog = catalog or TrackCatalog()
        self.acoustic = acoustic_engine or AcousticEngine()
        self.persona = persona or DjPersona()
        self.queue_length = max(3, queue_length)
        self._lock = threading.RLock()
        self._subscribers: List[queue.Queue] = []

        # Initialize SQLite persistence for feedback and telemetry events.
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._init_db()

        # Default to the first preset ('Late Night Drive').
        default_preset = DEFAULT_VIBE_PRESETS[0]
        self.active_preset_id: str = default_preset.preset_id
        self.active_preset_name: str = default_preset.name
        self.target_energy: float = default_preset.target_energy
        self.target_valence: float = default_preset.target_valence
        self.target_bpm: float = default_preset.target_bpm
        self.harmonic_strictness: float = default_preset.harmonic_strictness

        self.current_track: Track = (
            self.catalog.get_track(default_preset.seed_track_id)
            or self.catalog.list_tracks()[0]
        )
        self.playback_position_sec: float = 0.0
        self.is_playing: bool = False
        self.history_ids: List[str] = [self.current_track.track_id]
        self.skipped_ids: set = set()
        self.boosted_ids: set = set()
        self.commentary_log: List[DjCommentary] = [
            self.persona.build_session_intro(
                self.current_track, self.active_preset_name
            )
        ]
        self.queue_items: List[QueueItem] = []
        self.regenerate_queue(preserve_locked=False)

    def _init_db(self) -> None:
        """Create SQLite table for feedback audit logs if absent."""
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS feedback_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    track_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target_energy REAL NOT NULL,
                    target_valence REAL NOT NULL,
                    target_bpm REAL NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def _record_feedback_db(self, track_id: str, action: str) -> None:
        """Persist a listener feedback event into SQLite."""
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO feedback_events (
                    track_id, action, target_energy, target_valence, target_bpm
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    track_id,
                    action,
                    self.target_energy,
                    self.target_valence,
                    self.target_bpm,
                ),
            )

    def get_feedback_history(self, limit: int = 12) -> List[Dict[str, object]]:
        """Return recent persisted listener feedback events."""
        with self._lock:
            cursor = self._conn.execute(
                """
                SELECT id, track_id, action, target_energy, target_valence,
                       target_bpm, created_at
                FROM feedback_events
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = cursor.fetchall()
        return [
            {
                "id": row[0],
                "track_id": row[1],
                "action": row[2],
                "target_energy": round(row[3], 2),
                "target_valence": round(row[4], 2),
                "target_bpm": round(row[5], 1),
                "created_at": row[6],
            }
            for row in rows
        ]

    def subscribe(self) -> queue.Queue:
        """Register an SSE subscriber queue for live engine updates."""
        sub: queue.Queue = queue.Queue(maxsize=32)
        with self._lock:
            self._subscribers.append(sub)
        return sub

    def unsubscribe(self, sub: queue.Queue) -> None:
        """Remove an SSE subscriber queue on client disconnect."""
        with self._lock:
            if sub in self._subscribers:
                self._subscribers.remove(sub)

    def _publish_event(self, event_name: str) -> None:
        """Broadcast a state snapshot notification to all active SSE clients."""
        snapshot = self.get_state()
        payload = {"event": event_name, "state": snapshot}
        with self._lock:
            dead_subs: List[queue.Queue] = []
            for sub in self._subscribers:
                try:
                    sub.put_nowait(payload)
                except queue.Full:
                    dead_subs.append(sub)
            for sub in dead_subs:
                self._subscribers.remove(sub)

    def _append_commentary(self, entry: DjCommentary) -> None:
        """Prepend commentary and retain the latest 20 items."""
        self.commentary_log.insert(0, entry)
        del self.commentary_log[20:]

    def _score_candidate(
        self,
        anchor: Track,
        candidate: Track,
        recent_artists: List[str],
    ) -> Tuple[float, QueueItem]:
        """Compute total AI DJ rank score and build an explainable QueueItem."""
        plan = self.acoustic.build_transition_plan(
            anchor, candidate, harmonic_weight=self.harmonic_strictness
        )
        vibe_fit = self.acoustic.compute_vibe_fit(
            candidate, self.target_energy, self.target_valence, self.target_bpm
        )

        # Penalize repeating artists back-to-back or recently skipped tracks.
        diversity = 1.0
        if candidate.artist == anchor.artist:
            diversity -= 0.35
        elif candidate.artist in recent_artists:
            diversity -= 0.18
        if candidate.track_id in self.skipped_ids:
            diversity -= 0.45
        if candidate.track_id in self.boosted_ids:
            diversity = min(1.0, diversity + 0.15)
        diversity = _clamp(diversity, 0.1, 1.0)

        total_score = (
            (plan.compatibility_score / 100.0) * 0.50
            + vibe_fit * 0.36
            + diversity * 0.14
        ) * 100.0

        tags: List[str] = [plan.harmonic_relation, plan.bpm_ratio_mode]
        if vibe_fit >= 0.82:
            tags.append("High Vibe Match")
        if candidate.track_id in self.boosted_ids:
            tags.append("Boosted Affinity")

        item = QueueItem(
            track=candidate,
            transition_plan=plan,
            total_score=total_score,
            vibe_fit_score=vibe_fit,
            diversity_score=diversity,
            reason_tags=tags[:3],
        )
        return total_score, item

    def _recompute_chain_transitions(self) -> None:
        """Recompute transition plans sequentially from deck through queue."""
        anchor = self.current_track
        updated: List[QueueItem] = []
        recent_artists = [self.current_track.artist]
        for item in self.queue_items:
            _, scored = self._score_candidate(anchor, item.track, recent_artists)
            scored.locked = item.locked
            scored.injected = item.injected
            if item.injected and "Manual Queue" not in scored.reason_tags:
                scored.reason_tags = ["Manual Queue"] + scored.reason_tags[:2]
            updated.append(scored)
            anchor = item.track
            recent_artists.append(item.track.artist)
        self.queue_items = updated

    def regenerate_queue(self, preserve_locked: bool = True) -> List[QueueItem]:
        """Rebuild unlocked queue slots using greedy chain-coherent scoring."""
        with self._lock:
            locked_map: Dict[int, QueueItem] = {}
            if preserve_locked:
                for idx, item in enumerate(self.queue_items):
                    if item.locked or item.injected:
                        locked_map[idx] = item

            used_ids = {self.current_track.track_id}
            # Avoid recently played tracks unless catalog gets exhausted.
            recent_history = set(self.history_ids[-5:])
            for item in locked_map.values():
                used_ids.add(item.track.track_id)

            all_tracks = self.catalog.list_tracks()
            new_queue: List[QueueItem] = []
            anchor = self.current_track
            recent_artists = [self.current_track.artist]

            for slot_idx in range(self.queue_length):
                if slot_idx in locked_map:
                    locked_item = locked_map[slot_idx]
                    _, rescored = self._score_candidate(
                        anchor, locked_item.track, recent_artists
                    )
                    rescored.locked = locked_item.locked
                    rescored.injected = locked_item.injected
                    new_queue.append(rescored)
                    anchor = rescored.track
                    recent_artists.append(rescored.track.artist)
                    continue

                candidates = [
                    t
                    for t in all_tracks
                    if t.track_id not in used_ids
                    and t.track_id not in recent_history
                ]
                if not candidates:
                    candidates = [t for t in all_tracks if t.track_id not in used_ids]
                if not candidates:
                    candidates = list(all_tracks)

                scored_candidates = [
                    self._score_candidate(anchor, cand, recent_artists)
                    for cand in candidates
                ]
                _, best_item = max(scored_candidates, key=lambda pair: pair[0])
                new_queue.append(best_item)
                used_ids.add(best_item.track.track_id)
                anchor = best_item.track
                recent_artists.append(best_item.track.artist)

            self.queue_items = new_queue
            self._recompute_chain_transitions()
            return list(self.queue_items)

    def apply_vibe_preset(self, preset_id: str) -> bool:
        """Activate a named vibe preset and smoothly re-optimize the queue."""
        preset = next(
            (p for p in DEFAULT_VIBE_PRESETS if p.preset_id == preset_id), None
        )
        if preset is None:
            return False

        with self._lock:
            self.active_preset_id = preset.preset_id
            self.active_preset_name = preset.name
            self.target_energy = preset.target_energy
            self.target_valence = preset.target_valence
            self.target_bpm = preset.target_bpm
            self.harmonic_strictness = preset.harmonic_strictness

            seed_track = self.catalog.get_track(preset.seed_track_id)
            if seed_track is not None:
                self.current_track = seed_track
                self.playback_position_sec = 0.0
                self.history_ids.append(seed_track.track_id)

            self.regenerate_queue(preserve_locked=False)
            self._append_commentary(
                self.persona.build_session_intro(
                    self.current_track, self.active_preset_name
                )
            )
            self._publish_event("vibe_preset_changed")
            return True

    def update_vibe_targets(
        self,
        target_energy: Optional[float] = None,
        target_valence: Optional[float] = None,
        target_bpm: Optional[float] = None,
        harmonic_strictness: Optional[float] = None,
    ) -> None:
        """Update custom acoustic steering targets and recalculate queue."""
        with self._lock:
            self.active_preset_id = "custom"
            self.active_preset_name = "Custom Acoustic Target"
            if target_energy is not None:
                self.target_energy = _clamp(float(target_energy), 0.05, 0.98)
            if target_valence is not None:
                self.target_valence = _clamp(float(target_valence), 0.05, 0.98)
            if target_bpm is not None:
                self.target_bpm = _clamp(float(target_bpm), 70.0, 180.0)
            if harmonic_strictness is not None:
                self.harmonic_strictness = _clamp(float(harmonic_strictness), 0.15, 0.65)
            self.regenerate_queue(preserve_locked=True)
            self._publish_event("vibe_updated")

    def toggle_play_pause(self, playing: Optional[bool] = None) -> bool:
        """Toggle or explicitly set deck playback state."""
        with self._lock:
            self.is_playing = (not self.is_playing) if playing is None else bool(playing)
            self._publish_event("playback_toggled")
            return self.is_playing

    def seek(self, position_sec: float) -> float:
        """Seek playback cursor within the current track's duration."""
        with self._lock:
            self.playback_position_sec = _clamp(
                float(position_sec), 0.0, float(self.current_track.duration_sec)
            )
            self._publish_event("deck_seeked")
            return self.playback_position_sec

    def tick(self, delta_sec: float = 1.0) -> bool:
        """Advance playback timer when playing; auto-mix when track ends."""
        with self._lock:
            if not self.is_playing:
                return False
            self.playback_position_sec += max(0.0, delta_sec)
            if self.playback_position_sec >= self.current_track.duration_sec:
                self.advance_track()
                return True
            return False

    def load_track(self, track_id: str) -> Optional[Track]:
        """Load any catalog track immediately onto the active deck."""
        track = self.catalog.get_track(track_id)
        if track is None:
            return None
        with self._lock:
            prev = self.current_track
            plan = self.acoustic.build_transition_plan(
                prev, track, harmonic_weight=self.harmonic_strictness
            )
            self.current_track = track
            self.playback_position_sec = 0.0
            self.is_playing = True
            self.history_ids.append(track.track_id)
            self.regenerate_queue(preserve_locked=True)
            self._append_commentary(
                self.persona.build_transition_callout(prev, track, plan)
            )
            self._publish_event("track_loaded")
            return track

    def advance_track(self) -> Track:
        """Transition from current track to the top queued pick and top up queue."""
        with self._lock:
            if not self.queue_items:
                self.regenerate_queue(preserve_locked=False)
            prev_track = self.current_track
            next_item = self.queue_items.pop(0)
            self.current_track = next_item.track
            self.playback_position_sec = 0.0
            self.history_ids.append(self.current_track.track_id)
            self.regenerate_queue(preserve_locked=True)
            self._append_commentary(
                self.persona.build_transition_callout(
                    prev_track, self.current_track, next_item.transition_plan
                )
            )
            self._publish_event("track_advanced")
            return self.current_track

    def skip_track(self) -> Track:
        """Skip the current track, steer away from its acoustic profile, and mix next."""
        with self._lock:
            skipped = self.current_track
            self.skipped_ids.add(skipped.track_id)

            # Adaptive steering: nudge target away from the skipped track.
            self.target_energy = _clamp(
                self.target_energy + (self.target_energy - skipped.energy) * 0.25,
                0.15,
                0.95,
            )
            self.target_valence = _clamp(
                self.target_valence + (self.target_valence - skipped.valence) * 0.25,
                0.15,
                0.95,
            )
            self.target_bpm = _clamp(
                self.target_bpm + (self.target_bpm - skipped.bpm) * 0.20,
                75.0,
                175.0,
            )
            self._record_feedback_db(skipped.track_id, "skip")

            # Force re-ranking before choosing the replacement track.
            if self.queue_items:
                self.queue_items[0].locked = False
            self.regenerate_queue(preserve_locked=True)
            next_item = self.queue_items.pop(0)
            self.current_track = next_item.track
            self.playback_position_sec = 0.0
            self.history_ids.append(self.current_track.track_id)
            self.regenerate_queue(preserve_locked=True)

            self._append_commentary(
                self.persona.build_skip_adaptation(
                    skipped,
                    self.current_track,
                    self.target_energy,
                    self.target_bpm,
                )
            )
            self._publish_event("track_skipped")
            return self.current_track

    def boost_track(self, track_id: Optional[str] = None) -> Optional[Track]:
        """Boost a track (defaults to deck track) to pull vibe targets toward it."""
        with self._lock:
            target = (
                self.catalog.get_track(track_id)
                if track_id
                else self.current_track
            )
            if target is None:
                return None

            self.boosted_ids.add(target.track_id)
            self.skipped_ids.discard(target.track_id)
            self.target_energy = _clamp(
                self.target_energy * 0.65 + target.energy * 0.35, 0.10, 0.98
            )
            self.target_valence = _clamp(
                self.target_valence * 0.65 + target.valence * 0.35, 0.10, 0.98
            )
            self.target_bpm = _clamp(
                self.target_bpm * 0.70 + target.bpm * 0.30, 75.0, 175.0
            )
            self._record_feedback_db(target.track_id, "boost")
            self.regenerate_queue(preserve_locked=True)
            self._append_commentary(
                self.persona.build_boost_callout(
                    target, self.target_energy, self.target_valence
                )
            )
            self._publish_event("track_boosted")
            return target

    def inject_track(self, track_id: str, position: int = 0) -> bool:
        """Manually insert a catalog track into the queue and lock its slot."""
        track = self.catalog.get_track(track_id)
        if track is None:
            return False
        with self._lock:
            # Remove existing duplicate in queue if present.
            self.queue_items = [
                item for item in self.queue_items if item.track.track_id != track_id
            ]
            clamped_pos = max(0, min(position, len(self.queue_items)))
            anchor = (
                self.current_track
                if clamped_pos == 0
                else self.queue_items[clamped_pos - 1].track
            )
            _, new_item = self._score_candidate(
                anchor, track, [self.current_track.artist]
            )
            new_item.locked = True
            new_item.injected = True
            new_item.reason_tags = ["Manual Queue"] + new_item.reason_tags[:2]
            self.queue_items.insert(clamped_pos, new_item)
            self.queue_items = self.queue_items[: self.queue_length]
            self._recompute_chain_transitions()
            self._publish_event("queue_injected")
            return True

    def toggle_lock(self, track_id: str) -> Optional[bool]:
        """Toggle lock status on a queued track so AI re-ranking preserves it."""
        with self._lock:
            for item in self.queue_items:
                if item.track.track_id == track_id:
                    item.locked = not item.locked
                    self._publish_event("queue_locked")
                    return item.locked
            return None

    def remove_from_queue(self, track_id: str) -> bool:
        """Remove a track from the queue and backfill with an AI recommendation."""
        with self._lock:
            original_len = len(self.queue_items)
            self.queue_items = [
                item for item in self.queue_items if item.track.track_id != track_id
            ]
            if len(self.queue_items) == original_len:
                return False
            self.regenerate_queue(preserve_locked=True)
            self._publish_event("queue_removed")
            return True

    def move_queue_item(self, track_id: str, direction: int) -> bool:
        """Move a queued track up (-1) or down (+1) and recompute transitions."""
        with self._lock:
            idx = next(
                (i for i, item in enumerate(self.queue_items) if item.track.track_id == track_id),
                -1,
            )
            if idx < 0:
                return False
            target_idx = idx + direction
            if target_idx < 0 or target_idx >= len(self.queue_items):
                return False
            self.queue_items[idx], self.queue_items[target_idx] = (
                self.queue_items[target_idx],
                self.queue_items[idx],
            )
            self.queue_items[target_idx].locked = True
            self._recompute_chain_transitions()
            self._publish_event("queue_reordered")
            return True

    def get_state(self) -> Dict[str, object]:
        """Return a complete JSON-serializable snapshot of the AI DJ platform."""
        with self._lock:
            next_item = self.queue_items[0] if self.queue_items else None
            avg_fit = (
                round(
                    sum(
                        item.transition_plan.compatibility_score
                        for item in self.queue_items
                    )
                    / len(self.queue_items),
                    1,
                )
                if self.queue_items
                else 0.0
            )
            return {
                "deck": {
                    "current_track": self.current_track.to_dict(),
                    "playback_position_sec": round(self.playback_position_sec, 1),
                    "is_playing": self.is_playing,
                    "remaining_sec": round(
                        max(
                            0.0,
                            self.current_track.duration_sec
                            - self.playback_position_sec,
                        ),
                        1,
                    ),
                    "next_transition": (
                        next_item.transition_plan.to_dict() if next_item else None
                    ),
                },
                "vibe": {
                    "active_preset_id": self.active_preset_id,
                    "active_preset_name": self.active_preset_name,
                    "target_energy": round(self.target_energy, 3),
                    "target_valence": round(self.target_valence, 3),
                    "target_bpm": round(self.target_bpm, 1),
                    "harmonic_strictness": round(self.harmonic_strictness, 2),
                    "presets": [p.to_dict() for p in DEFAULT_VIBE_PRESETS],
                },
                "queue": [item.to_dict() for item in self.queue_items],
                "analytics": {
                    "average_transition_fit": avg_fit,
                    "history_count": len(self.history_ids),
                    "boosted_ids": sorted(self.boosted_ids),
                    "skipped_ids": sorted(self.skipped_ids),
                    "feedback_history": self.get_feedback_history(limit=8),
                },
                "commentary": [c.to_dict() for c in self.commentary_log],
            }

    def close(self) -> None:
        """Close underlying SQLite connection cleanly."""
        with self._lock:
            self._conn.close()
