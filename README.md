# Spotify AI DJ Engine — Real-Time Queue & Acoustic Intelligence Platform

A fullstack Python web application that simulates an intelligent AI DJ engine with Camelot Wheel harmonic mixing, tempo/half-time beatmatching, adaptive real-time queue optimization, Server-Sent Events (SSE) telemetry streaming, session-based user accounts, and interactive HTML5 Canvas acoustic visualizations.

---

## Key Features

- **Acoustic Intelligence Engine (`acoustic_engine.py`)**
  - Computes **Camelot Wheel** harmonic compatibility (`1A`–`12B`: perfect match, `+/-1` energy lift/cooldown, relative major/minor shift, modal diagonal blends).
  - Evaluates **BPM compatibility** across `1:1 Beatmatch`, `Double-Time Lock`, and `Half-Time Lock`.
  - Scores 6-dimensional timbral similarity (energy, valence, danceability, acousticness, instrumentalness, spectral centroid) and generates a `TransitionPlan` with crossfade duration and EQ strategy.
- **Real-Time Adaptive Queue & Vibe Steering (`dj_queue_engine.py`)**
  - Chain-coherent queue scoring with artist diversity cooldowns, slot locking, manual track injection, reordering, and instant re-optimization.
  - Five built-in Vibe Presets (*Late Night Drive*, *Peak Hour Club*, *Sunrise Euphoria*, *Focus Flow*, *Neo-Soul Lounge*) plus live sliders for Target Energy, Valence (Mood), Tempo (BPM), and Harmonic Strictness.
  - **Adaptive Skip & Boost** feedback nudges target acoustic vectors in real time and persists events in SQLite.
- **AI DJ "X" Persona (`dj_persona.py`)**
  - Generates telemetry-grounded commentary for session intros, transitions, adaptive skip recalibrations, and vibe boosts (with optional browser Web Speech API narration).
- **Interactive Studio & Acoustic Visualizations**
  - Clickable 48-bar waveform scrubber with crossfade outro highlighting.
  - 2D **Mood & Energy Trajectory** scatter plot and **6-Axis Transition Radar** rendered on HTML5 Canvas.
  - Built-in optional **Web Audio API** harmonic beat synthesizer synced to active deck BPM and musical key.
  - Live updates pushed via **Server-Sent Events** (`/api/stream`).
- **Full Multi-Page Web App & Authentication (`user_auth.py`, `web_server.py`)**
  - Session-cookie authentication with PBKDF2 password hashing (`werkzeug.security`) backed by SQLite (`dj_engine.db`).
  - Dedicated pages for **DJ Studio** (`/`), **Track Library** (`/library`), **Acoustic Lab** (`/analytics`), **DJ Profile** (`/profile`), **Log In** (`/login`), and **Register** (`/register`).

---

## Project Structure

```text
├── main.py                  # Showcase entrypoint (example_* functions + --serve CLI)
├── track_catalog.py         # 24-track multi-genre catalog, Camelot mapping, waveforms
├── acoustic_engine.py       # Harmonic, tempo, timbre scoring & TransitionPlan builder
├── dj_persona.py            # Telemetry-driven AI DJ commentary generator
├── dj_queue_engine.py       # Real-time queue optimizer, SSE publisher, SQLite feedback log
├── user_auth.py             # SQLite user accounts, PBKDF2 auth & DJ profile store
├── web_server.py            # Flask REST API, SSE stream, and multi-page router
├── requirements.txt         # Python dependencies (Flask, Werkzeug)
├── templates/
│   ├── dj_studio.html       # Live AI DJ Studio dashboard (/)
│   ├── library.html         # Searchable 24-track catalog explorer (/library)
│   ├── analytics.html       # 8x8 compatibility matrix & acoustic lab (/analytics)
│   ├── profile.html         # Protected DJ profile & taste DNA (/profile)
│   ├── login.html           # Sign-in page (/login)
│   └── register.html        # Account registration page (/register)
├── static/
│   ├── dj_studio.css        # Spotify-inspired dark studio design system
│   ├── dj_studio.js         # Deck controls, Canvas charts, Web Audio synth, SSE client
│   └── site_nav.js          # Shared top navigation bar & session state hydration
└── test_*.py                # Unit & integration test suites (46 tests)
```

---

## Pages & API Endpoints

### Web Pages

| Route | Description |
| :--- | :--- |
| `/` | Live AI DJ Studio (Active Deck, Vibe Steering, Real-Time Queue, Radar & Scatter Telemetry) |
| `/library` | Full 24-track catalog table with search, genre filter, deck fit score, and Queue/Load actions |
| `/analytics` | Acoustic Lab with 8×8 transition heatmap, pairwise calculator, genre averages, and feedback audit log |
| `/profile` | Authenticated DJ Profile, editable preferences, and Acoustic Taste DNA (redirects to `/login` if signed out) |
| `/login` | Sign-in form with one-click Demo DJ login |
| `/register` | New DJ account registration |

### Core REST & SSE APIs

- `GET /api/health` — Service status, catalog count, genres, and registered user count
- `GET /api/state` — Full live snapshot (deck, vibe targets, queue explainability, analytics, commentary)
- `GET /api/stream` — Server-Sent Events (`text/event-stream`) live telemetry & state stream
- `GET /api/catalog` — Filterable catalog (`?genre=...&q=...`) with transition fit from active deck
- `GET /api/analytics/compatibility` & `GET /api/analytics/overview` — Pairwise transition plan, 8×8 matrix, and genre breakdown
- `POST /api/deck/play-pause`, `/api/deck/next`, `/api/deck/skip`, `/api/deck/seek`, `/api/deck/load`
- `POST /api/vibe/preset`, `/api/vibe/targets`, `/api/feedback/boost`
- `POST /api/queue/inject`, `/api/queue/lock`, `/api/queue/move`, `/api/queue/remove`, `/api/queue/regenerate`
- `GET /api/auth/me`, `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`
- `GET / PUT /api/profile` — Read or update authenticated DJ profile and taste DNA

---

## Database Storage

The application uses **SQLite** via Python's built-in `sqlite3` module (stored in `dj_engine.db` during live server runs and `:memory:` during tests):

- `users`: Account credentials (`password_hash`), display name, bio, favorite genre, default vibe preset, and avatar accent color.
- `feedback_events`: Persistent audit log of listener `skip` and `boost` events with the steered target energy, valence, and BPM values.

---

## Getting Started

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the Showcase CLI

```bash
python main.py
```

### 3. Launch the Fullstack Web App

```bash
python main.py --serve --port 5050
```

Then open **http://127.0.0.1:5050** in your browser.

### Demo Account

You can register your own account at `/register` or use the pre-seeded demo account on `/login`:

- **Username:** `dj_demo`
- **Password:** `password123`

---

## Running Unit Tests

Run all 46 unit and integration tests across every module:

```bash
python -m unittest discover -s . -p "test_*.py" -v
```
