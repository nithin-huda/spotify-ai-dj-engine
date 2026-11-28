/**
 * Spotify AI DJ Engine — Studio Frontend Controller
 * Manages SSE real-time updates, interactive Canvas telemetry,
 * Web Audio API rhythmic synthesizer, and AI DJ voice announcements.
 */

const state = {
    snapshot: null,
    catalog: [],
    synthEnabled: false,
    voiceEnabled: false,
    audioCtx: null,
    synthTimer: null,
    lastSpokenTimestamp: null,
    sliderDebounce: null,
};

function formatTime(seconds) {
    const whole = Math.max(0, Math.floor(seconds));
    const mins = Math.floor(whole / 60);
    const secs = String(whole % 60).padStart(2, "0");
    return `${mins}:${secs}`;
}

async function postJson(url, payload = {}) {
    const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
    });
    if (!res.ok) {
        throw new Error(`Request failed: ${res.status}`);
    }
    const data = await res.json();
    applySnapshot(data);
    await refreshCatalog();
    return data;
}

async function fetchInitialData() {
    const [stateRes] = await Promise.all([fetch("/api/state")]);
    const snapshot = await stateRes.json();
    applySnapshot(snapshot);
    await refreshCatalog(true);
}

async function refreshCatalog(populateGenres = false) {
    const q = document.getElementById("catalog-search").value.trim();
    const genre = document.getElementById("catalog-genre").value;
    const params = new URLSearchParams();
    if (genre && genre !== "all") params.set("genre", genre);
    if (q) params.set("q", q);

    const res = await fetch(`/api/catalog?${params.toString()}`);
    const data = await res.json();
    state.catalog = data.tracks || [];

    if (populateGenres && Array.isArray(data.genres)) {
        const select = document.getElementById("catalog-genre");
        const currentVal = select.value;
        select.innerHTML = '<option value="all">All Genres</option>';
        data.genres.forEach((g) => {
            const opt = document.createElement("option");
            opt.value = g;
            opt.textContent = g;
            select.appendChild(opt);
        });
        select.value = currentVal || "all";
    }
    renderCatalog();
    drawScatterMap();
}

function applySnapshot(snapshot) {
    if (!snapshot || !snapshot.deck) return;
    state.snapshot = snapshot;
    renderDeck(snapshot.deck);
    renderVibeControls(snapshot.vibe);
    renderQueue(snapshot.queue, snapshot.analytics);
    renderCommentary(snapshot.commentary);
    drawWaveform();
    drawScatterMap();
    drawRadarChart();
    syncSynthPlayback();
}

function renderDeck(deck) {
    const track = deck.current_track;
    document.getElementById("deck-title").textContent = track.title;
    document.getElementById("deck-artist").textContent = track.artist;
    document.getElementById("deck-album").textContent = `${track.album} • ${track.genre}`;
    document.getElementById("deck-genre-badge").textContent = track.genre;
    document.getElementById("deck-camelot").textContent = track.camelot_code;
    document.getElementById("deck-bpm").textContent = `${Math.round(track.bpm)} BPM`;
    document.getElementById("deck-key").textContent = `${track.key_label} (${track.camelot_code})`;
    document.getElementById("deck-energy").textContent = `Energy ${Math.round(track.energy * 100)}%`;
    document.getElementById("deck-valence").textContent = `Mood ${Math.round(track.valence * 100)}%`;

    document.getElementById("time-elapsed").textContent = formatTime(deck.playback_position_sec);
    document.getElementById("time-total").textContent = formatTime(track.duration_sec);

    const nextPlan = deck.next_transition;
    document.getElementById("crossfade-hint").textContent = nextPlan
        ? `Crossfade: ${nextPlan.crossfade_sec}s • ${nextPlan.harmonic_relation}`
        : "Crossfade Ready";
    document.getElementById("next-strategy-label").textContent = nextPlan
        ? nextPlan.eq_strategy
        : "EQ Strategy";

    const playBtn = document.getElementById("btn-play-pause");
    playBtn.textContent = deck.is_playing ? "Pause Mix" : "Play Mix";

    const disc = document.getElementById("vinyl-disc");
    disc.classList.toggle("spinning", Boolean(deck.is_playing));
    const label = document.getElementById("vinyl-label");
    label.style.background = `linear-gradient(135deg, ${track.accent_color}, #00d4ff)`;
}

function renderVibeControls(vibe) {
    const strip = document.getElementById("preset-strip");
    strip.innerHTML = "";
    (vibe.presets || []).forEach((preset) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `preset-btn ${preset.preset_id === vibe.active_preset_id ? "active" : ""}`;
        btn.textContent = preset.name;
        btn.title = preset.description;
        btn.addEventListener("click", () => {
            postJson("/api/vibe/preset", { preset_id: preset.preset_id });
        });
        strip.appendChild(btn);
    });

    document.getElementById("active-vibe-name").textContent = vibe.active_preset_name;
    const ePct = Math.round(vibe.target_energy * 100);
    const vPct = Math.round(vibe.target_valence * 100);
    const bpm = Math.round(vibe.target_bpm);
    const hPct = Math.round(vibe.harmonic_strictness * 100);

    document.getElementById("slider-energy").value = ePct;
    document.getElementById("val-energy").textContent = `${ePct}%`;
    document.getElementById("slider-valence").value = vPct;
    document.getElementById("val-valence").textContent = `${vPct}%`;
    document.getElementById("slider-bpm").value = bpm;
    document.getElementById("val-bpm").textContent = `${bpm} BPM`;
    document.getElementById("slider-harmonic").value = hPct;
    document.getElementById("val-harmonic").textContent = `${hPct}%`;
}

function renderQueue(queueItems, analytics) {
    document.getElementById("avg-fit-kpi").textContent =
        `Avg Fit: ${analytics ? analytics.average_transition_fit : 0}%`;

    const container = document.getElementById("queue-list");
    container.innerHTML = "";

    queueItems.forEach((item, index) => {
        const t = item.track;
        const plan = item.transition_plan;
        const el = document.createElement("div");
        el.className = `queue-item ${item.locked ? "locked" : ""}`;

        const tagsHtml = (item.reason_tags || [])
            .map((tag) => `<span class="reason-tag">${tag}</span>`)
            .join("");

        el.innerHTML = `
            <div class="queue-bridge">
                <span>${plan.harmonic_relation} • ${plan.bpm_ratio_mode}</span>
                <span>${plan.eq_strategy} (${plan.crossfade_sec}s)</span>
            </div>
            <div class="queue-main">
                <div class="queue-rank">${index + 1}</div>
                <div class="queue-info">
                    <div class="queue-title">${t.title}</div>
                    <div class="queue-sub">
                        ${t.artist} • ${Math.round(t.bpm)} BPM • ${t.camelot_code} (${t.key_label})
                    </div>
                    <div class="reason-tags">${tagsHtml}</div>
                    <div class="score-bars">
                        <div class="mini-bar-wrap">
                            Harmonic ${Math.round(plan.harmonic_score)}%
                            <div class="mini-bar-track"><div class="mini-bar-fill" style="width:${plan.harmonic_score}%"></div></div>
                        </div>
                        <div class="mini-bar-wrap">
                            Tempo ${Math.round(plan.tempo_score)}%
                            <div class="mini-bar-track"><div class="mini-bar-fill" style="width:${plan.tempo_score}%;background:#00d4ff"></div></div>
                        </div>
                        <div class="mini-bar-wrap">
                            Vibe ${Math.round(item.vibe_fit_score)}%
                            <div class="mini-bar-track"><div class="mini-bar-fill" style="width:${item.vibe_fit_score}%;background:#ffb020"></div></div>
                        </div>
                    </div>
                </div>
                <div class="queue-controls">
                    <span class="total-score-pill">${item.total_score}% Fit</span>
                    <div class="icon-btn-row">
                        <button type="button" class="icon-btn ${item.locked ? "active" : ""}" data-act="lock" title="Lock slot">${item.locked ? "Locked" : "Lock"}</button>
                        <button type="button" class="icon-btn" data-act="up" title="Move up">↑</button>
                        <button type="button" class="icon-btn" data-act="down" title="Move down">↓</button>
                        <button type="button" class="icon-btn" data-act="remove" title="Remove">✕</button>
                    </div>
                </div>
            </div>
        `;

        el.querySelector('[data-act="lock"]').addEventListener("click", () => {
            postJson("/api/queue/lock", { track_id: t.track_id });
        });
        el.querySelector('[data-act="up"]').addEventListener("click", () => {
            postJson("/api/queue/move", { track_id: t.track_id, direction: -1 });
        });
        el.querySelector('[data-act="down"]').addEventListener("click", () => {
            postJson("/api/queue/move", { track_id: t.track_id, direction: 1 });
        });
        el.querySelector('[data-act="remove"]').addEventListener("click", () => {
            postJson("/api/queue/remove", { track_id: t.track_id });
        });

        container.appendChild(el);
    });
}

function renderCommentary(entries) {
    const feed = document.getElementById("commentary-feed");
    feed.innerHTML = "";
    (entries || []).forEach((entry, idx) => {
        const div = document.createElement("div");
        div.className = `commentary-item ${entry.event_type}`;
        div.innerHTML = `
            <div class="commentary-top">
                <strong>${entry.headline}</strong>
                <span>${entry.timestamp_iso}</span>
            </div>
            <div class="commentary-script">${entry.script}</div>
        `;
        feed.appendChild(div);

        if (idx === 0 && state.voiceEnabled && entry.timestamp_iso !== state.lastSpokenTimestamp) {
            state.lastSpokenTimestamp = entry.timestamp_iso;
            speakCommentary(entry.script);
        }
    });
}

function renderCatalog() {
    const list = document.getElementById("catalog-list");
    document.getElementById("catalog-count").textContent = `${state.catalog.length} tracks`;
    list.innerHTML = "";

    state.catalog.forEach((t) => {
        const fit = t.fit_from_deck ? Math.round(t.fit_from_deck.compatibility_score) : 0;
        const row = document.createElement("div");
        row.className = "catalog-row";
        row.innerHTML = `
            <div class="catalog-row-info">
                <div class="catalog-row-title">${t.title}</div>
                <div class="catalog-row-meta">${t.artist} • ${t.genre} • ${Math.round(t.bpm)} BPM • ${t.camelot_code}</div>
            </div>
            <div class="catalog-row-actions">
                <span class="fit-pill">${fit}%</span>
                <button type="button" class="btn-ghost" data-act="queue">Queue Next</button>
                <button type="button" class="btn-ghost" data-act="load">Load</button>
            </div>
        `;
        row.querySelector('[data-act="queue"]').addEventListener("click", () => {
            postJson("/api/queue/inject", { track_id: t.track_id, position: 0 });
        });
        row.querySelector('[data-act="load"]').addEventListener("click", () => {
            postJson("/api/deck/load", { track_id: t.track_id });
        });
        list.appendChild(row);
    });
}

function drawWaveform() {
    const canvas = document.getElementById("waveform-canvas");
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    if (!state.snapshot) return;
    const track = state.snapshot.deck.current_track;
    const peaks = track.waveform_peaks || [];
    const progress = track.duration_sec > 0
        ? state.snapshot.deck.playback_position_sec / track.duration_sec
        : 0;
    const nextPlan = state.snapshot.deck.next_transition;
    const crossfadeStartRatio = nextPlan && track.duration_sec > 0
        ? Math.max(0.65, 1 - nextPlan.crossfade_sec / track.duration_sec)
        : 0.9;

    // Highlight crossfade outro zone.
    ctx.fillStyle = "rgba(0, 212, 255, 0.12)";
    ctx.fillRect(crossfadeStartRatio * w, 0, w * (1 - crossfadeStartRatio), h);

    const barWidth = w / Math.max(1, peaks.length);
    peaks.forEach((peak, idx) => {
        const ratio = idx / peaks.length;
        const barH = Math.max(8, peak * (h - 14));
        const x = idx * barWidth + 1;
        const y = (h - barH) / 2;
        if (ratio <= progress) {
            ctx.fillStyle = "#1db954";
        } else if (ratio >= crossfadeStartRatio) {
            ctx.fillStyle = "#00d4ff";
        } else {
            ctx.fillStyle = "rgba(255, 255, 255, 0.24)";
        }
        ctx.fillRect(x, y, Math.max(2, barWidth - 3), barH);
    });

    // Playhead cursor
    const playX = progress * w;
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(playX - 1, 2, 2, h - 4);
}

function drawScatterMap() {
    const canvas = document.getElementById("scatter-canvas");
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    const pad = 24;
    ctx.clearRect(0, 0, w, h);

    // Quadrant grid
    ctx.strokeStyle = "rgba(255, 255, 255, 0.08)";
    ctx.lineWidth = 1;
    ctx.strokeRect(pad, pad, w - pad * 2, h - pad * 2);
    ctx.beginPath();
    ctx.moveTo(w / 2, pad);
    ctx.lineTo(w / 2, h - pad);
    ctx.moveTo(pad, h / 2);
    ctx.lineTo(w - pad, h / 2);
    ctx.stroke();

    ctx.fillStyle = "#6c798a";
    ctx.font = "10px sans-serif";
    ctx.fillText("Energy →", w - 62, h - 7);
    ctx.fillText("Mood ↑", 6, 14);

    const toX = (energy) => pad + energy * (w - pad * 2);
    const toY = (valence) => h - pad - valence * (h - pad * 2);

    // Draw all catalog tracks subtly
    state.catalog.forEach((t) => {
        ctx.beginPath();
        ctx.arc(toX(t.energy), toY(t.valence), 3.5, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(255, 255, 255, 0.22)";
        ctx.fill();
    });

    if (!state.snapshot) return;
    const current = state.snapshot.deck.current_track;
    const queue = state.snapshot.queue || [];
    const vibe = state.snapshot.vibe;

    // Trajectory line from current through queue
    ctx.beginPath();
    ctx.moveTo(toX(current.energy), toY(current.valence));
    queue.slice(0, 4).forEach((item) => {
        ctx.lineTo(toX(item.track.energy), toY(item.track.valence));
    });
    ctx.strokeStyle = "rgba(0, 212, 255, 0.55)";
    ctx.lineWidth = 1.6;
    ctx.stroke();

    // Target vibe crosshair
    const tx = toX(vibe.target_energy);
    const ty = toY(vibe.target_valence);
    ctx.strokeStyle = "#ffb020";
    ctx.beginPath();
    ctx.arc(tx, ty, 7, 0, Math.PI * 2);
    ctx.stroke();

    // Queued next track
    if (queue[0]) {
        ctx.beginPath();
        ctx.arc(toX(queue[0].track.energy), toY(queue[0].track.valence), 5.5, 0, Math.PI * 2);
        ctx.fillStyle = "#00d4ff";
        ctx.fill();
    }

    // Current track
    ctx.beginPath();
    ctx.arc(toX(current.energy), toY(current.valence), 6.5, 0, Math.PI * 2);
    ctx.fillStyle = "#1db954";
    ctx.fill();
}

function drawRadarChart() {
    const canvas = document.getElementById("radar-canvas");
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    if (!state.snapshot) return;
    const cx = w / 2;
    const cy = h / 2 + 4;
    const radius = Math.min(w, h) * 0.34;
    const axes = [
        { key: "energy", label: "Energy" },
        { key: "valence", label: "Mood" },
        { key: "danceability", label: "Dance" },
        { key: "acousticness", label: "Acoustic" },
        { key: "instrumentalness", label: "Inst" },
        { key: "bpm_norm", label: "Tempo" },
    ];

    const angleFor = (idx) => (Math.PI * 2 * idx) / axes.length - Math.PI / 2;

    // Web rings
    ctx.strokeStyle = "rgba(255, 255, 255, 0.1)";
    [0.33, 0.66, 1.0].forEach((ring) => {
        ctx.beginPath();
        axes.forEach((_, idx) => {
            const ang = angleFor(idx);
            const x = cx + Math.cos(ang) * radius * ring;
            const y = cy + Math.sin(ang) * radius * ring;
            if (idx === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
        });
        ctx.closePath();
        ctx.stroke();
    });

    // Axis labels
    ctx.fillStyle = "#9aa7b8";
    ctx.font = "10px sans-serif";
    axes.forEach((ax, idx) => {
        const ang = angleFor(idx);
        const lx = cx + Math.cos(ang) * (radius + 16) - 14;
        const ly = cy + Math.sin(ang) * (radius + 14) + 3;
        ctx.fillText(ax.label, lx, ly);
    });

    const extractVec = (track) => [
        track.energy,
        track.valence,
        track.danceability,
        track.acousticness,
        track.instrumentalness,
        Math.min(1, Math.max(0.1, (track.bpm - 75) / 105)),
    ];

    const drawPoly = (vec, stroke, fill) => {
        ctx.beginPath();
        vec.forEach((val, idx) => {
            const ang = angleFor(idx);
            const x = cx + Math.cos(ang) * radius * val;
            const y = cy + Math.sin(ang) * radius * val;
            if (idx === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
        });
        ctx.closePath();
        ctx.fillStyle = fill;
        ctx.fill();
        ctx.strokeStyle = stroke;
        ctx.lineWidth = 1.8;
        ctx.stroke();
    };

    const current = state.snapshot.deck.current_track;
    drawPoly(extractVec(current), "#1db954", "rgba(29, 185, 84, 0.18)");

    const nextItem = state.snapshot.queue[0];
    if (nextItem) {
        drawPoly(extractVec(nextItem.track), "#00d4ff", "rgba(0, 212, 255, 0.12)");
    }
}

/* Web Audio Beat & Harmonic Pad Synthesizer */
function syncSynthPlayback() {
    if (!state.synthEnabled || !state.snapshot || !state.snapshot.deck.is_playing) {
        stopSynthLoop();
        return;
    }
    startSynthLoop(state.snapshot.deck.current_track);
}

function startSynthLoop(track) {
    stopSynthLoop();
    if (!state.audioCtx) {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) return;
        state.audioCtx = new AudioCtx();
    }
    if (state.audioCtx.state === "suspended") {
        state.audioCtx.resume();
    }
    const intervalMs = Math.max(220, (60 / Math.max(60, track.bpm)) * 1000);
    let step = 0;

    const triggerBeat = () => {
        if (!state.synthEnabled || !state.audioCtx) return;
        const now = state.audioCtx.currentTime;
        const osc = state.audioCtx.createOscillator();
        const gain = state.audioCtx.createGain();
        const rootHz = 55 * Math.pow(2, (track.musical_key % 12) / 12);
        osc.type = step % 4 === 0 ? "sine" : "triangle";
        osc.frequency.setValueAtTime(step % 2 === 0 ? rootHz * 2 : rootHz * 3, now);
        gain.gain.setValueAtTime(0.08 * track.energy + 0.02, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.18);
        osc.connect(gain);
        gain.connect(state.audioCtx.destination);
        osc.start(now);
        osc.stop(now + 0.19);
        step += 1;
    };

    triggerBeat();
    state.synthTimer = setInterval(triggerBeat, intervalMs);
}

function stopSynthLoop() {
    if (state.synthTimer) {
        clearInterval(state.synthTimer);
        state.synthTimer = null;
    }
}

function speakCommentary(text) {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.rate = 1.03;
    window.speechSynthesis.speak(utter);
}

function connectSSE() {
    const source = new EventSource("/api/stream");
    const badgeText = document.getElementById("sse-text");

    source.onopen = () => {
        badgeText.textContent = "Live SSE Stream";
    };

    source.onmessage = (event) => {
        try {
            const payload = JSON.parse(event.data);
            if (payload.state) {
                applySnapshot(payload.state);
            } else if (payload.event === "tick" && state.snapshot && payload.deck) {
                state.snapshot.deck.playback_position_sec = payload.deck.playback_position_sec;
                state.snapshot.deck.is_playing = payload.deck.is_playing;
                document.getElementById("time-elapsed").textContent =
                    formatTime(payload.deck.playback_position_sec);
                drawWaveform();
            }
        } catch (err) {
            console.warn("SSE parse skipped", err);
        }
    };

    source.onerror = () => {
        badgeText.textContent = "Reconnecting...";
    };
}

function wireEvents() {
    document.getElementById("btn-play-pause").addEventListener("click", () => {
        postJson("/api/deck/play-pause");
    });
    document.getElementById("btn-next-track").addEventListener("click", () => {
        postJson("/api/deck/next");
    });
    document.getElementById("btn-adaptive-skip").addEventListener("click", () => {
        postJson("/api/deck/skip");
    });
    document.getElementById("btn-boost-deck").addEventListener("click", () => {
        postJson("/api/feedback/boost");
    });
    document.getElementById("btn-regen-queue").addEventListener("click", () => {
        postJson("/api/queue/regenerate");
    });

    document.getElementById("waveform-canvas").addEventListener("click", (ev) => {
        if (!state.snapshot) return;
        const rect = ev.target.getBoundingClientRect();
        const ratio = Math.min(1, Math.max(0, (ev.clientX - rect.left) / rect.width));
        const targetSec = ratio * state.snapshot.deck.current_track.duration_sec;
        postJson("/api/deck/seek", { position_sec: targetSec });
    });

    const scheduleVibeUpdate = () => {
        const energy = Number(document.getElementById("slider-energy").value) / 100;
        const valence = Number(document.getElementById("slider-valence").value) / 100;
        const bpm = Number(document.getElementById("slider-bpm").value);
        const harmonic = Number(document.getElementById("slider-harmonic").value) / 100;

        document.getElementById("val-energy").textContent = `${Math.round(energy * 100)}%`;
        document.getElementById("val-valence").textContent = `${Math.round(valence * 100)}%`;
        document.getElementById("val-bpm").textContent = `${Math.round(bpm)} BPM`;
        document.getElementById("val-harmonic").textContent = `${Math.round(harmonic * 100)}%`;

        clearTimeout(state.sliderDebounce);
        state.sliderDebounce = setTimeout(() => {
            postJson("/api/vibe/targets", {
                target_energy: energy,
                target_valence: valence,
                target_bpm: bpm,
                harmonic_strictness: harmonic,
            });
        }, 120);
    };

    ["slider-energy", "slider-valence", "slider-bpm", "slider-harmonic"].forEach((id) => {
        document.getElementById(id).addEventListener("input", scheduleVibeUpdate);
    });

    document.getElementById("catalog-search").addEventListener("input", () => {
        refreshCatalog(false);
    });
    document.getElementById("catalog-genre").addEventListener("change", () => {
        refreshCatalog(false);
    });

    document.getElementById("btn-audio-synth").addEventListener("click", (ev) => {
        state.synthEnabled = !state.synthEnabled;
        ev.currentTarget.classList.toggle("active", state.synthEnabled);
        document.getElementById("synth-label").textContent = state.synthEnabled ? "ON" : "OFF";
        syncSynthPlayback();
    });

    document.getElementById("btn-voice-dj").addEventListener("click", (ev) => {
        state.voiceEnabled = !state.voiceEnabled;
        ev.currentTarget.classList.toggle("active", state.voiceEnabled);
        document.getElementById("voice-label").textContent = state.voiceEnabled ? "ON" : "OFF";
        if (!state.voiceEnabled && "speechSynthesis" in window) {
            window.speechSynthesis.cancel();
        }
    });
}

document.addEventListener("DOMContentLoaded", async () => {
    wireEvents();
    await fetchInitialData();
    connectSSE();
});
