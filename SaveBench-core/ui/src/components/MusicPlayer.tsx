import { useCallback, useEffect, useRef, useState } from "react";
import { ChevronDown, ChevronUp, ListMusic, Pause, Play, Repeat, SkipBack, SkipForward, Volume2, VolumeX, X } from "lucide-react";
import "./music-player.css";

const TRACKS = [
  { title: "Flower In A Hurricane", artist: "Justice ft. Tame Impala, SZA & King Gizzard", src: "/local-audio/flower.mp3" },
  { title: "Burn This Shit Down", artist: "Travis Scott", src: "/local-audio/burn.mp3" },
] as const;

const PREF = {
  minimized: "savebench-music-minimized",
  volume: "savebench-music-volume",
  muted: "savebench-music-muted",
  shuffle: "savebench-music-shuffle",
  repeat: "savebench-music-repeat",
  track: "savebench-music-track",
};

function readPref(key: string) {
  try { return window.localStorage.getItem(key); } catch { return null; }
}

function writePref(key: string, value: string) {
  try { window.localStorage.setItem(key, value); } catch { /* Storage may be disabled. */ }
}

function timeLabel(value: number) {
  const safe = Number.isFinite(value) ? Math.max(0, Math.floor(value)) : 0;
  return `${Math.floor(safe / 60)}:${String(safe % 60).padStart(2, "0")}`;
}

function initialVolume() {
  const raw = readPref(PREF.volume);
  if (raw === null) return 35;
  const value = Number(raw);
  return Number.isFinite(value) ? Math.min(100, Math.max(0, value)) : 35;
}

function initialTrack() {
  const raw = Number(readPref(PREF.track));
  return Number.isInteger(raw) && raw >= 0 && raw < TRACKS.length ? raw : 0;
}

export default function MusicPlayer() {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [trackIndex, setTrackIndex] = useState(initialTrack);
  const [minimized, setMinimized] = useState(() => readPref(PREF.minimized) === "true");
  const [expanded, setExpanded] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [volume, setVolume] = useState(initialVolume);
  const [muted, setMuted] = useState(() => readPref(PREF.muted) === "true");
  const [shuffle, setShuffle] = useState(() => readPref(PREF.shuffle) !== "false");
  const [repeat, setRepeat] = useState(() => readPref(PREF.repeat) === "true");
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const track = TRACKS[trackIndex];

  const nextTrack = useCallback((direction: 1 | -1) => {
    if (shuffle && TRACKS.length > 1) {
      const offset = 1 + Math.floor(Math.random() * (TRACKS.length - 1));
      return (trackIndex + direction * offset + TRACKS.length) % TRACKS.length;
    }
    return (trackIndex + direction + TRACKS.length) % TRACKS.length;
  }, [shuffle, trackIndex]);

  const startPlayback = useCallback(async () => {
    const audio = audioRef.current;
    if (!audio) return;
    setError("");
    if (!audio.src || new URL(audio.src, window.location.href).pathname !== track.src) audio.src = track.src;
    setLoading(true);
    try {
      await audio.play();
      // The play event is authoritative; keep the button honest if a browser resolves first.
      if (!audio.paused && !audio.ended) {
        setPlaying(true);
        setLoading(false);
      }
    } catch (reason) {
      setLoading(false);
      setPlaying(false);
      if (reason instanceof Error && reason.name === "NotAllowedError") setError("Tap Play to start local audio.");
      else if (!(reason instanceof Error && reason.name === "AbortError")) {
        setError("Playback could not start. Check that the local audio file is available.");
      }
    }
  }, [track.src]);

  const selectTrack = useCallback(async (index: number, autoplay: boolean) => {
    const next = (index + TRACKS.length) % TRACKS.length;
    const audio = audioRef.current;
    setTrackIndex(next);
    writePref(PREF.track, String(next));
    setCurrentTime(0);
    setDuration(0);
    setError("");
    setPlaying(false);
    if (!audio) return;
    audio.pause();
    audio.currentTime = 0;
    audio.src = TRACKS[next].src;
    audio.load();
    if (autoplay) {
      setLoading(true);
      try {
        await audio.play();
        if (!audio.paused && !audio.ended) {
          setPlaying(true);
          setLoading(false);
        }
      } catch (reason) {
        setLoading(false);
        if (!(reason instanceof Error && reason.name === "AbortError")) {
          setError("Playback could not start. Check that the local audio file is available.");
        }
      }
    }
  }, []);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;
    audio.volume = volume / 100;
    audio.muted = muted;
  }, [muted, volume]);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;
    const syncTime = () => {
      setCurrentTime(Number.isFinite(audio.currentTime) ? audio.currentTime : 0);
      setDuration(Number.isFinite(audio.duration) ? audio.duration : 0);
    };
    const onPlay = () => { setPlaying(true); setLoading(false); };
    const onPause = () => { setPlaying(false); setLoading(false); };
    const onError = () => {
      if (!audio.src) return;
      setPlaying(false);
      setLoading(false);
      setError("This local track could not be loaded. Check that the audio file is available.");
    };
    const onEnded = () => {
      setPlaying(false);
      if (repeat) {
        audio.currentTime = 0;
        void startPlayback();
      } else {
        void selectTrack(nextTrack(1), true);
      }
    };
    audio.addEventListener("timeupdate", syncTime);
    audio.addEventListener("loadedmetadata", syncTime);
    audio.addEventListener("durationchange", syncTime);
    audio.addEventListener("play", onPlay);
    audio.addEventListener("pause", onPause);
    audio.addEventListener("error", onError);
    audio.addEventListener("ended", onEnded);
    return () => {
      audio.removeEventListener("timeupdate", syncTime);
      audio.removeEventListener("loadedmetadata", syncTime);
      audio.removeEventListener("durationchange", syncTime);
      audio.removeEventListener("play", onPlay);
      audio.removeEventListener("pause", onPause);
      audio.removeEventListener("error", onError);
      audio.removeEventListener("ended", onEnded);
    };
  }, [nextTrack, repeat, selectTrack, startPlayback]);

  function togglePlayback() {
    const audio = audioRef.current;
    if (!audio) return;
    if (audio.paused || audio.ended) void startPlayback();
    else audio.pause();
  }

  function previousTrack() {
    const audio = audioRef.current;
    if (audio && audio.currentTime > 3) {
      audio.currentTime = 0;
      setCurrentTime(0);
      return;
    }
    void selectTrack(nextTrack(-1), true);
  }

  function nextTrackNow() {
    void selectTrack(nextTrack(1), true);
  }

  function toggleMinimized() {
    setMinimized((value) => {
      const next = !value;
      writePref(PREF.minimized, String(next));
      if (next) setExpanded(false);
      return next;
    });
  }

  function changeVolume(value: number) {
    const next = Math.min(100, Math.max(0, value));
    setVolume(next);
    writePref(PREF.volume, String(next));
    if (next > 0 && muted) {
      setMuted(false);
      writePref(PREF.muted, "false");
    }
  }

  function toggleMute() {
    setMuted((value) => {
      const next = !value;
      writePref(PREF.muted, String(next));
      return next;
    });
  }

  function toggleShuffle() {
    setShuffle((value) => {
      const next = !value;
      writePref(PREF.shuffle, String(next));
      return next;
    });
  }

  function toggleRepeat() {
    setRepeat((value) => {
      const next = !value;
      writePref(PREF.repeat, String(next));
      return next;
    });
  }

  function seek(value: number) {
    const audio = audioRef.current;
    if (!audio || !Number.isFinite(audio.duration)) return;
    audio.currentTime = Math.min(audio.duration, Math.max(0, value));
    setCurrentTime(audio.currentTime);
  }

  return (
    <section className={`sb-music ${minimized ? "is-minimized" : ""} ${playing ? "is-playing" : ""}`} aria-label="Local music player">
      <audio ref={audioRef} preload="none" aria-hidden="true" />
      {!minimized && expanded ? (
        <div className="sb-music-panel" role="region" aria-label="Music player controls">
          <div className="sb-music-panel-head">
            <div><span className="sb-music-kicker">SAVEBENCH AUDIO</span><span className="sb-music-local">LOCAL PLAYLIST · 2 TRACKS</span></div>
            <button type="button" className="sb-music-icon-button" onClick={toggleMinimized} aria-label="Minimize music player"><ChevronDown /></button>
          </div>
          <div className="sb-music-art" aria-hidden="true">
            <span className="sb-music-orbit sb-music-orbit-one" /><span className="sb-music-orbit sb-music-orbit-two" />
            <span className="sb-music-art-center"><ListMusic /></span>
            <span className="sb-music-art-index">{String(trackIndex + 1).padStart(2, "0")} / {String(TRACKS.length).padStart(2, "0")}</span>
          </div>
          <div className="sb-music-track-head"><div><h2>{track.title}</h2><p>{track.artist}</p></div><span className={`sb-music-live ${playing ? "is-live" : ""}`} aria-label={playing ? "Playing" : loading ? "Loading" : "Paused"}><i /><i /><i /><i /></span></div>
          <div className="sb-music-seeker">
            <label className="sb-music-sr-only" htmlFor="sb-music-seek">Track position</label>
            <input id="sb-music-seek" type="range" min={0} max={duration || 1} step="0.1" value={Math.min(currentTime, duration || 1)} disabled={duration <= 0} onChange={(event) => seek(Number(event.currentTarget.value))} />
            <div className="sb-music-times"><span>{timeLabel(currentTime)}</span><span>{duration ? timeLabel(duration) : "--:--"}</span></div>
          </div>
          <div className="sb-music-controls">
            <button type="button" className={`sb-music-icon-button ${shuffle ? "is-active" : ""}`} aria-label="Shuffle" aria-pressed={shuffle} onClick={toggleShuffle}><span className="sb-music-shuffle">⤨</span></button>
            <button type="button" className="sb-music-icon-button" aria-label="Previous track" onClick={previousTrack}><SkipBack /></button>
            <button type="button" className="sb-music-play" onClick={togglePlayback} aria-label={playing ? "Pause" : loading ? "Loading audio" : "Play"} disabled={loading}>{playing ? <Pause fill="currentColor" /> : <Play fill="currentColor" />}</button>
            <button type="button" className="sb-music-icon-button" aria-label="Next track" onClick={nextTrackNow}><SkipForward /></button>
            <button type="button" className={`sb-music-icon-button ${repeat ? "is-active" : ""}`} aria-label="Repeat track" aria-pressed={repeat} onClick={toggleRepeat}><Repeat /></button>
          </div>
          <div className="sb-music-volume-row">
            <button type="button" className="sb-music-text-button" aria-label={muted ? "Unmute" : "Mute"} aria-pressed={muted} onClick={toggleMute}>{muted || volume === 0 ? <VolumeX /> : <Volume2 />}</button>
            <label className="sb-music-sr-only" htmlFor="sb-music-volume">Volume</label>
            <input id="sb-music-volume" type="range" min={0} max={100} step={1} value={volume} onChange={(event) => changeVolume(Number(event.currentTarget.value))} />
            <span>{muted ? "Muted" : `${volume}%`}</span>
          </div>
          <div className="sb-music-queue-head"><span>PLAYLIST</span><span>ON THIS DEVICE</span></div>
          <ol className="sb-music-track-list">
            {TRACKS.map((item, index) => <li key={item.src}><button type="button" className={index === trackIndex ? "is-current" : ""} aria-current={index === trackIndex ? "true" : undefined} onClick={() => void selectTrack(index, true)}><span className="sb-music-track-number">{String(index + 1).padStart(2, "0")}</span><span><strong>{item.title}</strong><small>{item.artist}</small></span>{index === trackIndex && playing ? <span className="sb-music-playing-label">PLAYING</span> : null}</button></li>)}
          </ol>
          <div className="sb-music-spotify">
            <div className="sb-music-queue-head"><span>SPOTIFY PLAYLIST</span><span>BINIFN PLAYLIST</span></div>
            <iframe
              title="Spotify playlist embed"
              src="https://open.spotify.com/embed/playlist/37i9dQZF1DX6RSJAsEDz7H?utm_source=generator"
              width="100%"
              height="352"
              frameBorder="0"
              allowFullScreen
              allow="autoplay; clipboard-write; encrypted-media; fullscreen; picture-in-picture"
              loading="lazy"
            />
            <p className="sb-music-spotify-note">Full Spotify playback may require a Spotify account. Local tracks above play without one.</p>
          </div>
          {error ? <p className="sb-music-error" role="status">{error}</p> : null}
        </div>
      ) : null}
      {minimized ? (
        <button type="button" className="sb-music-pill" onClick={() => setMinimized(false)} aria-label="Open music player">
          <span className="sb-music-pill-mark" aria-hidden="true"><ListMusic /></span>
          <span className="sb-music-pill-copy"><strong>{track.title}</strong><small>{playing ? "Playing" : loading ? "Loading" : "Paused"}</small></span>
          <span className={`sb-music-bars ${playing ? "is-live" : ""}`} aria-hidden="true"><i /><i /><i /><i /></span>
          <ChevronUp aria-hidden="true" className="sb-music-pill-open" />
        </button>
      ) : (
        <div className="sb-music-dock">
          <div className="sb-music-dock-mark" aria-hidden="true"><ListMusic /></div>
          <div className="sb-music-dock-copy"><strong>{track.title}</strong><small>{playing ? "Playing" : loading ? "Loading local track" : "Paused"}</small></div>
          <button type="button" className="sb-music-dock-play" onClick={togglePlayback} aria-label={playing ? "Pause" : loading ? "Loading audio" : "Play"} disabled={loading}>{playing ? <Pause fill="currentColor" /> : <Play fill="currentColor" />}</button>
          <button type="button" className="sb-music-dock-open" onClick={() => setExpanded((value) => !value)} aria-label={expanded ? "Close player details" : "Open player details"} aria-expanded={expanded}>{expanded ? <X /> : <ChevronUp />}</button>
        </div>
      )}
    </section>
  );
}
