"""Acoustic intelligence engine for harmonic mixing and transition scoring.

Computes Camelot Wheel harmonic compatibility, tempo/half-time matching,
multi-dimensional acoustic vector similarity, and DJ crossfade plans.
"""

from dataclasses import dataclass
import math
from typing import Dict, Tuple

from track_catalog import Track


@dataclass(frozen=True)
class TransitionPlan:
    """Describes the acoustic compatibility and DJ transition strategy."""

    source_id: str
    target_id: str
    compatibility_score: float
    harmonic_score: float
    tempo_score: float
    timbre_score: float
    harmonic_relation: str
    bpm_delta: float
    bpm_ratio_mode: str
    crossfade_sec: int
    eq_strategy: str

    def to_dict(self) -> Dict[str, object]:
        """Serialize the transition plan to a JSON-friendly dictionary."""
        return {
            "source_id": self.source_id,
            "target_id": self.target_id,
            "compatibility_score": round(self.compatibility_score, 1),
            "harmonic_score": round(self.harmonic_score * 100, 1),
            "tempo_score": round(self.tempo_score * 100, 1),
            "timbre_score": round(self.timbre_score * 100, 1),
            "harmonic_relation": self.harmonic_relation,
            "bpm_delta": round(self.bpm_delta, 1),
            "bpm_ratio_mode": self.bpm_ratio_mode,
            "crossfade_sec": self.crossfade_sec,
            "eq_strategy": self.eq_strategy,
        }


def parse_camelot(camelot_code: str) -> Tuple[int, str]:
    """Parse a Camelot string like '8A' into (number 1..12, letter 'A'|'B')."""
    letter = camelot_code[-1].upper()
    number = int(camelot_code[:-1])
    return number, letter


def camelot_distance(code_a: str, code_b: str) -> int:
    """Compute circular Camelot wheel distance (0..6) between wheel numbers."""
    num_a, _ = parse_camelot(code_a)
    num_b, _ = parse_camelot(code_b)
    diff = abs(num_a - num_b)
    return min(diff, 12 - diff)


class AcousticEngine:
    """Calculates harmonic, rhythmic, and timbral compatibility between tracks."""

    def score_harmonic(self, track_a: Track, track_b: Track) -> Tuple[float, str]:
        """Return (0..1 score, human label) for Camelot Wheel compatibility."""
        code_a = track_a.camelot_code
        code_b = track_b.camelot_code
        num_a, let_a = parse_camelot(code_a)
        num_b, let_b = parse_camelot(code_b)
        dist = camelot_distance(code_a, code_b)

        if code_a == code_b:
            return 1.0, "Perfect Key Match"
        if num_a == num_b and let_a != let_b:
            return 0.91, "Relative Major/Minor Shift"
        if let_a == let_b and dist == 1:
            # +1 clockwise on Camelot lifts energy; -1 cools energy smoothly.
            step = (num_b - num_a) % 12
            direction = "Energy Lift (+1)" if step == 1 else "Smooth Cooldown (-1)"
            return 0.93, direction
        if let_a == let_b and dist == 2:
            return 0.78, "Energy Boost (+2/+10)"
        if let_a != let_b and dist == 1:
            return 0.72, "Modal Diagonal Blend"
        if dist == 3:
            return 0.56, "Dramatic Key Pivot"
        return max(0.22, 0.50 - dist * 0.06), "Dissonant Jump (Filter Recommended)"

    def score_tempo(self, track_a: Track, track_b: Track) -> Tuple[float, float, str]:
        """Evaluate BPM compatibility including half-time/double-time locking.

        Returns (0..1 score, signed bpm delta, ratio mode label).
        """
        bpm_a = max(1.0, track_a.bpm)
        bpm_b = max(1.0, track_b.bpm)

        # Evaluate direct tempo, double-time, and half-time candidates.
        candidates = [
            (bpm_b - bpm_a, abs(bpm_b - bpm_a) / bpm_a, "1:1 Beatmatch"),
            (bpm_b - (bpm_a * 2.0), abs(bpm_b - bpm_a * 2.0) / (bpm_a * 2.0), "Double-Time Lock"),
            (bpm_b - (bpm_a * 0.5), abs(bpm_b - bpm_a * 0.5) / (bpm_a * 0.5), "Half-Time Lock"),
        ]
        delta, rel_diff, mode_label = min(candidates, key=lambda item: item[1])

        if rel_diff <= 0.025:
            score = 1.0 - rel_diff * 2.0
        elif rel_diff <= 0.06:
            score = 0.92 - (rel_diff - 0.025) * 6.0
        elif rel_diff <= 0.14:
            score = 0.71 - (rel_diff - 0.06) * 4.5
        else:
            score = max(0.15, 0.35 - (rel_diff - 0.14) * 1.2)
        return round(min(1.0, max(0.0, score)), 4), delta, mode_label

    def score_timbre(self, track_a: Track, track_b: Track) -> float:
        """Compute normalized similarity across acoustic & spectral attributes."""
        vec_a = (
            track_a.energy,
            track_a.valence,
            track_a.danceability,
            track_a.acousticness,
            track_a.instrumentalness,
            min(1.0, track_a.spectral_centroid_hz / 4000.0),
        )
        vec_b = (
            track_b.energy,
            track_b.valence,
            track_b.danceability,
            track_b.acousticness,
            track_b.instrumentalness,
            min(1.0, track_b.spectral_centroid_hz / 4000.0),
        )
        sq_dist = sum((a - b) ** 2 for a, b in zip(vec_a, vec_b))
        euclidean = math.sqrt(sq_dist / len(vec_a))
        return round(max(0.0, 1.0 - euclidean * 1.45), 4)

    def build_transition_plan(
        self,
        source: Track,
        target: Track,
        harmonic_weight: float = 0.40,
    ) -> TransitionPlan:
        """Compute a complete DJ transition plan from source to target track."""
        h_score, h_label = self.score_harmonic(source, target)
        t_score, bpm_delta, ratio_mode = self.score_tempo(source, target)
        timbre_score = self.score_timbre(source, target)

        # Balance harmonic, tempo, and timbre weights cleanly.
        clamped_h = min(0.65, max(0.15, harmonic_weight))
        remaining = 1.0 - clamped_h
        tempo_w = remaining * 0.62
        timbre_w = remaining * 0.38

        total_score = (
            h_score * clamped_h + t_score * tempo_w + timbre_score * timbre_w
        ) * 100.0

        # Select crossfade length and EQ strategy based on match profile.
        if h_score >= 0.88 and t_score >= 0.88:
            crossfade_sec = 16
            eq_strategy = "Bass Swap + 16-Beat Phrase Blend"
        elif t_score >= 0.75 and h_score >= 0.70:
            crossfade_sec = 12
            eq_strategy = "High-Pass Entry + Mid Scoop"
        elif abs(bpm_delta) > 12 or ratio_mode != "1:1 Beatmatch":
            crossfade_sec = 6
            eq_strategy = "Echo Out + Downbeat Drop"
        else:
            crossfade_sec = 8
            eq_strategy = "Low-Pass Sweep Crossfade"

        return TransitionPlan(
            source_id=source.track_id,
            target_id=target.track_id,
            compatibility_score=round(total_score, 2),
            harmonic_score=h_score,
            tempo_score=t_score,
            timbre_score=timbre_score,
            harmonic_relation=h_label,
            bpm_delta=bpm_delta,
            bpm_ratio_mode=ratio_mode,
            crossfade_sec=crossfade_sec,
            eq_strategy=eq_strategy,
        )

    def compute_vibe_fit(
        self,
        track: Track,
        target_energy: float,
        target_valence: float,
        target_bpm: float,
    ) -> float:
        """Score how well a candidate track matches the active vibe targets."""
        e_diff = abs(track.energy - target_energy)
        v_diff = abs(track.valence - target_valence)
        bpm_diff = min(1.0, abs(track.bpm - target_bpm) / 45.0)
        penalty = (e_diff * 0.42) + (v_diff * 0.33) + (bpm_diff * 0.25)
        return round(max(0.0, 1.0 - penalty * 1.35), 4)
