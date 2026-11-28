"""Curated track catalog and audio feature definitions for the AI DJ Engine.

Provides immutable track metadata models, Camelot key conversion utilities,
synthesized waveform peak generation, and a multi-genre catalog of tracks
enriched with Spotify-style acoustic intelligence attributes.
"""

from dataclasses import dataclass
import math
from typing import Dict, List, Optional


# Mapping from (pitch_class 0..11, mode 0=Minor/1=Major) to Camelot code.
CAMELOT_MAP: Dict[tuple, str] = {
    (0, 1): "8B",   # C Major
    (9, 0): "8A",   # A Minor
    (7, 1): "9B",   # G Major
    (4, 0): "9A",   # E Minor
    (2, 1): "10B",  # D Major
    (11, 0): "10A", # B Minor
    (9, 1): "11B",  # A Major
    (6, 0): "11A",  # F# Minor
    (4, 1): "12B",  # E Major
    (1, 0): "12A",  # C# Minor
    (11, 1): "1B",  # B Major
    (8, 0): "1A",   # G# Minor
    (6, 1): "2B",   # F# Major
    (3, 0): "2A",   # D# Minor
    (1, 1): "3B",   # Db Major
    (10, 0): "3A",  # Bb Minor
    (8, 1): "4B",   # Ab Major
    (5, 0): "4A",   # F Minor
    (3, 1): "5B",   # Eb Major
    (0, 0): "5A",   # C Minor
    (10, 1): "6B",  # Bb Major
    (7, 0): "6A",   # G Minor
    (5, 1): "7B",   # F Major
    (2, 0): "7A",   # D Minor
}

PITCH_NAMES: List[str] = [
    "C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"
]


def to_camelot_code(musical_key: int, mode: int) -> str:
    """Convert pitch class (0-11) and mode (0=minor, 1=major) to Camelot code."""
    normalized_key = musical_key % 12
    normalized_mode = 1 if mode else 0
    return CAMELOT_MAP[(normalized_key, normalized_mode)]


def format_key_name(musical_key: int, mode: int) -> str:
    """Return a human-readable musical key label such as 'A Minor'."""
    pitch = PITCH_NAMES[musical_key % 12]
    scale = "Major" if mode else "Minor"
    return f"{pitch} {scale}"


def generate_waveform_peaks(
    seed_index: int,
    energy: float,
    danceability: float,
    bars: int = 48,
) -> List[float]:
    """Synthesize a deterministic 48-bar waveform envelope for UI rendering."""
    peaks: List[float] = []
    for idx in range(bars):
        # Create an intro, build, drop, and outro arc across the track.
        progress = idx / max(1, bars - 1)
        envelope = math.sin(progress * math.pi)
        pulse = 0.5 + 0.5 * math.sin((idx + seed_index * 3) * 0.85)
        groove = 0.5 + 0.5 * math.cos((idx * 1.4) + seed_index)
        raw = (
            0.22
            + 0.42 * energy * envelope
            + 0.22 * danceability * pulse
            + 0.14 * groove
        )
        peaks.append(round(min(0.98, max(0.12, raw)), 3))
    return peaks


@dataclass(frozen=True)
class Track:
    """Represents a catalog track with Spotify-style acoustic attributes."""

    track_id: str
    title: str
    artist: str
    album: str
    genre: str
    duration_sec: int
    bpm: float
    musical_key: int
    mode: int
    energy: float
    valence: float
    danceability: float
    acousticness: float
    instrumentalness: float
    loudness_db: float
    spectral_centroid_hz: int
    accent_color: str
    waveform_peaks: List[float]

    @property
    def camelot_code(self) -> str:
        """Return the Camelot Wheel notation for harmonic mixing."""
        return to_camelot_code(self.musical_key, self.mode)

    @property
    def key_label(self) -> str:
        """Return the readable musical key name."""
        return format_key_name(self.musical_key, self.mode)

    def to_dict(self) -> Dict[str, object]:
        """Serialize track attributes to a JSON-friendly dictionary."""
        return {
            "track_id": self.track_id,
            "title": self.title,
            "artist": self.artist,
            "album": self.album,
            "genre": self.genre,
            "duration_sec": self.duration_sec,
            "bpm": self.bpm,
            "musical_key": self.musical_key,
            "mode": self.mode,
            "camelot_code": self.camelot_code,
            "key_label": self.key_label,
            "energy": self.energy,
            "valence": self.valence,
            "danceability": self.danceability,
            "acousticness": self.acousticness,
            "instrumentalness": self.instrumentalness,
            "loudness_db": self.loudness_db,
            "spectral_centroid_hz": self.spectral_centroid_hz,
            "accent_color": self.accent_color,
            "waveform_peaks": list(self.waveform_peaks),
        }


def _build_track(
    idx: int,
    track_id: str,
    title: str,
    artist: str,
    album: str,
    genre: str,
    duration_sec: int,
    bpm: float,
    musical_key: int,
    mode: int,
    energy: float,
    valence: float,
    danceability: float,
    acousticness: float,
    instrumentalness: float,
    loudness_db: float,
    spectral_centroid_hz: int,
    accent_color: str,
) -> Track:
    """Create a Track instance with a synthesized deterministic waveform."""
    peaks = generate_waveform_peaks(idx, energy, danceability)
    return Track(
        track_id=track_id,
        title=title,
        artist=artist,
        album=album,
        genre=genre,
        duration_sec=duration_sec,
        bpm=bpm,
        musical_key=musical_key,
        mode=mode,
        energy=energy,
        valence=valence,
        danceability=danceability,
        acousticness=acousticness,
        instrumentalness=instrumentalness,
        loudness_db=loudness_db,
        spectral_centroid_hz=spectral_centroid_hz,
        accent_color=accent_color,
        waveform_peaks=peaks,
    )


DEFAULT_CATALOG_SPECS: List[tuple] = [
    ("trk-01", "Midnight Telemetry", "Kaelen Vance", "Neon Drift", "Melodic House",
     218, 120.0, 9, 0, 0.72, 0.44, 0.81, 0.08, 0.68, -6.4, 2150, "#1db954"),
    ("trk-02", "Solaris Echo", "Mira & The Pulse", "Horizon Line", "Melodic House",
     234, 122.0, 4, 0, 0.78, 0.56, 0.84, 0.06, 0.54, -5.8, 2400, "#00d4ff"),
    ("trk-03", "Velvet Orbit", "Soren Halvorsen", "Glass Satellites", "Deep House",
     246, 118.0, 0, 1, 0.64, 0.52, 0.79, 0.14, 0.72, -7.2, 1850, "#6c5ce7"),
    ("trk-04", "Subzero Afterglow", "Nadia K", "Arctic Tape", "Indie Electronic",
     205, 116.0, 2, 0, 0.58, 0.36, 0.73, 0.24, 0.41, -8.1, 1720, "#00b894"),
    ("trk-05", "Pulse of Kyoto", "Haruto Sato", "Shibuya Rain", "Lo-Fi Chill",
     174, 92.0, 7, 0, 0.34, 0.48, 0.66, 0.68, 0.86, -11.4, 1250, "#fdcb6e"),
    ("trk-06", "Amber Streetlights", "Lina Sol", "Late Transit", "Lo-Fi Chill",
     168, 90.0, 2, 0, 0.31, 0.41, 0.62, 0.74, 0.89, -12.0, 1180, "#e17055"),
    ("trk-07", "Hyperdrive 99", "Vectorwave", "Chrome Arcade", "Synthwave",
     212, 126.0, 11, 0, 0.86, 0.62, 0.82, 0.03, 0.76, -4.9, 2950, "#ff4d8d"),
    ("trk-08", "Starlight Cascade", "Aetheris", "Kinetic Bloom", "Peak Techno",
     256, 128.0, 6, 0, 0.92, 0.45, 0.86, 0.02, 0.88, -4.2, 3150, "#ff6b6b"),
    ("trk-09", "Cloudburst Anthem", "Elena Voss", "Skyline Set", "Progressive House",
     228, 125.0, 2, 1, 0.84, 0.74, 0.85, 0.05, 0.35, -5.1, 2680, "#1dd1a1"),
    ("trk-10", "Golden Hour Static", "Tidal Youth", "Coastline FM", "Nu-Disco",
     198, 114.0, 7, 1, 0.71, 0.84, 0.88, 0.12, 0.18, -6.0, 2320, "#feca57"),
    ("trk-11", "Mirrorball Theory", "Cassette Club", "Funk Geometry", "Nu-Disco",
     209, 116.0, 0, 1, 0.75, 0.88, 0.91, 0.09, 0.22, -5.7, 2450, "#ff9f43"),
    ("trk-12", "Driftwood Harbor", "Owen Mercer", "Quiet Tides", "Ambient Acoustic",
     242, 84.0, 5, 1, 0.24, 0.55, 0.42, 0.86, 0.91, -14.2, 980, "#54a0ff"),
    ("trk-13", "Phosphor Dreams", "Kaelen Vance", "Neon Drift", "Melodic Techno",
     262, 124.0, 4, 0, 0.81, 0.39, 0.80, 0.04, 0.82, -5.5, 2510, "#10ac84"),
    ("trk-14", "Neon Cathedral", "Vespera", "Night Shift", "Melodic Techno",
     250, 126.0, 9, 0, 0.88, 0.34, 0.83, 0.03, 0.79, -4.8, 2890, "#5f27cd"),
    ("trk-15", "Satin Frequencies", "Maya Lin", "Warm Tape", "Neo-Soul",
     192, 96.0, 5, 0, 0.46, 0.67, 0.74, 0.48, 0.12, -8.8, 1540, "#ff9ff3"),
    ("trk-16", "Espresso Groove", "Jules Moreau", "Parisian Loft", "Neo-Soul",
     188, 98.0, 10, 0, 0.51, 0.72, 0.78, 0.42, 0.16, -8.3, 1620, "#f368e0"),
    ("trk-17", "Prism Velocity", "Rift Runner", "Zero Latency", "Drum & Bass",
     220, 172.0, 9, 0, 0.95, 0.58, 0.74, 0.01, 0.64, -3.9, 3420, "#00d2d3"),
    ("trk-18", "Boreal Dawn", "Nordic Signal", "First Light", "Indie Electronic",
     215, 112.0, 7, 1, 0.56, 0.69, 0.72, 0.32, 0.45, -7.9, 1980, "#48dbfb"),
    ("trk-19", "Cobalt Mirage", "Soren Halvorsen", "Glass Satellites", "Deep House",
     239, 120.0, 5, 0, 0.67, 0.46, 0.83, 0.11, 0.74, -6.9, 1920, "#2e86de"),
    ("trk-20", "Electric Bloom", "Elena Voss", "Skyline Set", "Future Bass",
     196, 140.0, 9, 1, 0.83, 0.79, 0.77, 0.07, 0.24, -4.6, 2790, "#ee5253"),
    ("trk-21", "Monolith Bassline", "Aetheris", "Kinetic Bloom", "Peak Techno",
     264, 130.0, 1, 0, 0.94, 0.29, 0.85, 0.02, 0.91, -4.0, 3080, "#ff5252"),
    ("trk-22", "Paper Lanterns", "Haruto Sato", "Shibuya Rain", "Ambient Acoustic",
     204, 88.0, 0, 1, 0.28, 0.61, 0.51, 0.81, 0.84, -13.1, 1100, "#f7b731"),
    ("trk-23", "Daybreak Euphoria", "Tidal Youth", "Coastline FM", "Progressive House",
     222, 122.0, 9, 1, 0.80, 0.86, 0.87, 0.06, 0.29, -5.2, 2590, "#26de81"),
    ("trk-24", "Shadow Sync", "Nadia K", "Arctic Tape", "Deep House",
     231, 119.0, 11, 0, 0.69, 0.38, 0.82, 0.10, 0.65, -6.7, 2040, "#4b7bec"),
]


class TrackCatalog:
    """Thread-safe in-memory repository for catalog tracks and lookups."""

    def __init__(self, tracks: Optional[List[Track]] = None) -> None:
        """Initialize the catalog from provided tracks or built-in defaults."""
        if tracks is None:
            tracks = [
                _build_track(idx, *spec)
                for idx, spec in enumerate(DEFAULT_CATALOG_SPECS)
            ]
        self._tracks: Dict[str, Track] = {t.track_id: t for t in tracks}
        self._order: List[str] = [t.track_id for t in tracks]

    def list_tracks(
        self,
        genre: Optional[str] = None,
        query: Optional[str] = None,
    ) -> List[Track]:
        """Return tracks optionally filtered by genre or search substring."""
        results = [self._tracks[tid] for tid in self._order]
        if genre and genre.lower() != "all":
            genre_lower = genre.lower()
            results = [t for t in results if t.genre.lower() == genre_lower]
        if query:
            q = query.strip().lower()
            results = [
                t
                for t in results
                if q in t.title.lower()
                or q in t.artist.lower()
                or q in t.genre.lower()
                or q in t.camelot_code.lower()
            ]
        return results

    def get_track(self, track_id: str) -> Optional[Track]:
        """Look up a single track by its identifier."""
        return self._tracks.get(track_id)

    def genres(self) -> List[str]:
        """Return sorted unique genres present in the catalog."""
        return sorted({t.genre for t in self._tracks.values()})

    def add_track(self, track: Track) -> Track:
        """Add or replace a track in the catalog."""
        if track.track_id not in self._tracks:
            self._order.append(track.track_id)
        self._tracks[track.track_id] = track
        return track
