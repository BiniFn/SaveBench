import { useCallback, useEffect, useRef, useState } from "react";
import { ChevronDown, ChevronUp, ListMusic, Pause, Play, Repeat, SkipBack, SkipForward, Volume2, VolumeX, X } from "lucide-react";
import "./music-player.css";

type MusicTrack = {
  title: string;
  artist: string;
  image?: string;
  src?: string;
};

const TRACKS: MusicTrack[] = [
  { title: "Flower In A Hurricane", artist: "Justice ft. Tame Impala, SZA & King Gizzard", src: new URL("../../local-audio/flower.mp3", import.meta.url).href, image: new URL("../../music-art/flower.svg", import.meta.url).href },
  { title: "Burn This Shit Down", artist: "Travis Scott", src: new URL("../../local-audio/burn.mp3", import.meta.url).href, image: new URL("../../music-art/burn.svg", import.meta.url).href },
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
  const advance = useRef<(direction: 1 | -1) => void>(() => {});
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
  const [seekPreview, setSeekPreview] = useState<number | null>(null);
  const [duration, setDuration] = useState(0);
  const tracks = TRACKS;
  const index = trackIndex;
  const track = TRACKS[trackIndex];

  useEffect(() => {
    const audio = audioRef.current;
    if (audio) { audio.volume = volume / 100; audio.muted = muted; }
  }, [volume, muted]);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;
    const sync = () => {
      setCurrentTime(Number.isFinite(audio.currentTime) ? audio.currentTime : 0);
      setDuration(Number.isFinite(audio.duration) ? audio.duration : 0);
    };
    const onPlay = () => { setPlaying(true); setLoading(false); setError(""); };
    const onPause = () => { setPlaying(false); setLoading(false); };
    const onError = () => {
      if (audio.getAttribute("src")) {
        setPlaying(false); setLoading(false); setError("This local track could not be loaded.");
      }
    };
    const onEnded = () => {
      setPlaying(false);
      if (repeat) {
        audio.currentTime = 0;
        void audio.play().catch(() => setError("Playback could not restart. Press Play to try again."));
      } else advance.current(1);
    };
    audio.addEventListener("timeupdate", sync);
    audio.addEventListener("loadedmetadata", sync);
    audio.addEventListener("durationchange", sync);
    audio.addEventListener("play", onPlay);
    audio.addEventListener("pause", onPause);
    audio.addEventListener("error", onError);
    audio.addEventListener("ended", onEnded);
    return () => {
      audio.removeEventListener("timeupdate", sync);
      audio.removeEventListener("loadedmetadata", sync);
      audio.removeEventListener("durationchange", sync);
      audio.removeEventListener("play", onPlay);
      audio.removeEventListener("pause", onPause);
      audio.removeEventListener("error", onError);
      audio.removeEventListener("ended", onEnded);
    };
  }, [repeat]);

  const playLocal = useCallback(async (src: string, restart = false) => {
    const audio = audioRef.current;
    if (!audio) return;
    setError(""); setLoading(true);
    if (audio.getAttribute("src") !== src) audio.src = src;
    else if (restart) audio.currentTime = 0;
    try { await audio.play(); setLoading(false); }
    catch (reason) {
      setLoading(false); setPlaying(false);
      if (!(reason instanceof Error && reason.name === "AbortError"))
        setError("Playback could not start. Press Play to try again.");
    }
  }, []);

  function selectTrack(next: number) {
    const item = TRACKS[next];
    if (!item) return;
    setTrackIndex(next); writePref(PREF.track, String(next));
    setCurrentTime(0); setDuration(0); setSeekPreview(null);
    void playLocal(item.src!, true);
  }

  function move(direction: 1 | -1) {
    const next = shuffle && direction === 1 && TRACKS.length > 1
      ? (trackIndex + 1 + Math.floor(Math.random() * (TRACKS.length - 1))) % TRACKS.length
      : (trackIndex + direction + TRACKS.length) % TRACKS.length;
    selectTrack(next);
  }
  useEffect(() => { advance.current = move; });

  function togglePlayback() {
    const audio = audioRef.current;
    if (!audio) return;
    if (audio.paused || audio.ended) void playLocal(track.src!);
    else audio.pause();
  }

  function previousTrack() {
    const audio = audioRef.current;
    if (audio && audio.currentTime > 3) {
      audio.currentTime = 0; setCurrentTime(0);
    } else move(-1);
  }

  function seek(value: number) {
    const audio = audioRef.current;
    if (!audio || !Number.isFinite(audio.duration)) return;
    audio.currentTime = Math.min(audio.duration, Math.max(0, value));
    setCurrentTime(audio.currentTime);
  }

  function toggleMinimized() {
    const next = !minimized;
    setMinimized(next);
    writePref(PREF.minimized, String(next));
    if (next) setExpanded(false);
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

  return (
    <section className={`sb-music ${minimized ? "is-minimized" : ""} ${playing ? "is-playing" : ""}`} aria-label="Music player">
      <audio ref={audioRef} preload="none" aria-hidden="true" />
        <div className="sb-music-panel" role="region" aria-label="Music player controls" hidden={minimized || !expanded}>
          <div className="sb-music-panel-head">
            <div><span className="sb-music-kicker">SAVEBENCH AUDIO</span><span className="sb-music-local">PLAYLIST · {tracks.length} TRACKS</span></div>
            <button type="button" className="sb-music-icon-button" onClick={toggleMinimized} aria-label="Minimize music player"><ChevronDown /></button>
          </div>
          <div className="sb-music-art" aria-hidden="true">
            <span className="sb-music-orbit sb-music-orbit-one" /><span className="sb-music-orbit sb-music-orbit-two" />
            {track.image ? <img className="sb-music-art-img" src={track.image} alt="" /> : <span className="sb-music-art-center"><ListMusic /></span>}
            <span className="sb-music-art-index">{String(index + 1).padStart(2, "0")} / {String(tracks.length).padStart(2, "0")}</span>
          </div>
          <div className="sb-music-track-head"><div><h2>{track.title}</h2><p>{track.artist}</p></div><span className={`sb-music-live ${playing ? "is-live" : ""}`} aria-label={playing ? "Playing" : loading ? "Loading" : "Paused"}><i /><i /><i /><i /></span></div>
          <div className="sb-music-seeker">
            <label className="sb-music-sr-only" htmlFor="sb-music-seek">Track position</label>
            <input id="sb-music-seek" type="range" min={0} max={duration || 1} step="0.1" value={Math.min(seekPreview ?? currentTime, duration || 1)} disabled={duration <= 0}
              onPointerDown={() => setSeekPreview(currentTime)}
              onPointerUp={(event) => { seek(Number(event.currentTarget.value)); setSeekPreview(null); }}
              onPointerCancel={() => setSeekPreview(null)}
              onBlur={() => setSeekPreview(null)}
              onChange={(event) => {
                const value = Number(event.currentTarget.value);
                if (seekPreview !== null) setSeekPreview(value);
                else seek(value);
              }} />
            <div className="sb-music-times"><span>{timeLabel(seekPreview ?? currentTime)}</span><span>{duration ? timeLabel(duration) : "--:--"}</span></div>
          </div>
          <div className="sb-music-controls">
            <button type="button" className={`sb-music-icon-button ${shuffle ? "is-active" : ""}`} aria-label="Shuffle" aria-pressed={shuffle} onClick={toggleShuffle}><span className="sb-music-shuffle">⤨</span></button>
            <button type="button" className="sb-music-icon-button" aria-label="Previous track" onClick={previousTrack}><SkipBack /></button>
            <button type="button" className="sb-music-play" onClick={togglePlayback} aria-label={playing ? "Pause" : loading ? "Loading audio" : "Play"} disabled={loading}>{playing ? <Pause fill="currentColor" /> : <Play fill="currentColor" />}</button>
            <button type="button" className="sb-music-icon-button" aria-label="Next track" onClick={() => move(1)}><SkipForward /></button>
            <button type="button" className={`sb-music-icon-button ${repeat ? "is-active" : ""}`} aria-label="Repeat track" aria-pressed={repeat} onClick={toggleRepeat}><Repeat /></button>
          </div>
          <div className="sb-music-volume-row">
            <button type="button" className="sb-music-text-button" aria-label={muted ? "Unmute" : "Mute"} aria-pressed={muted} onClick={toggleMute}>{muted || volume === 0 ? <VolumeX /> : <Volume2 />}</button>
            <label className="sb-music-sr-only" htmlFor="sb-music-volume">Volume</label>
            <input id="sb-music-volume" type="range" min={0} max={100} step={1} value={volume} onChange={(event) => changeVolume(Number(event.currentTarget.value))} />
            <span>{muted ? "Muted" : `${volume}%`}</span>
          </div>
          <div className="sb-music-queue-head"><span>PLAYLIST</span><span>{shuffle ? "SHUFFLE ALL TRACKS" : "IN ORDER"}</span></div>
          <ol className="sb-music-track-list">
            {tracks.map((item, index) => {
              const isCurrent = index === trackIndex;
              return (
                <li key={item.src || item.title}>
                  <button type="button" className={isCurrent ? "is-current" : ""} aria-current={isCurrent ? "true" : undefined} onClick={() => selectTrack(index)}>
                    {item.image ? <img className="sb-music-track-thumb" src={item.image} alt="" loading="lazy" /> : <span className="sb-music-track-number">{String(index + 1).padStart(2, "0")}</span>}
                    <span><strong>{item.title}</strong><small>{item.artist}</small></span>
                    {isCurrent && playing ? <span className="sb-music-playing-label">PLAYING</span> : null}
                  </button>
                </li>
              );
            })}
          </ol>
          {error ? <p className="sb-music-error" role="status">{error}</p> : null}
        </div>
      {minimized ? (
        <button type="button" className="sb-music-pill" onClick={() => setMinimized(false)} aria-label="Open music player">
          <span className="sb-music-pill-mark" aria-hidden="true">{track.image ? <img className="sb-music-pill-thumb" src={track.image} alt="" /> : <ListMusic />}</span>
          <span className="sb-music-pill-copy"><strong>{track.title}</strong><small>{playing ? "Playing" : loading ? "Loading" : "Paused"}</small></span>
          <span className={`sb-music-bars ${playing ? "is-live" : ""}`} aria-hidden="true"><i /><i /><i /><i /></span>
          <ChevronUp aria-hidden="true" className="sb-music-pill-open" />
        </button>
      ) : (
        <div className="sb-music-dock">
          <div className="sb-music-dock-mark" aria-hidden="true">{track.image ? <img className="sb-music-dock-thumb" src={track.image} alt="" /> : <ListMusic />}</div>
          <div className="sb-music-dock-copy"><strong>{track.title}</strong><small>{playing ? "Playing" : loading ? "Loading" : "Paused"}</small></div>
          <button type="button" className="sb-music-dock-play" onClick={togglePlayback} aria-label={playing ? "Pause" : loading ? "Loading audio" : "Play"} disabled={loading}>{playing ? <Pause fill="currentColor" /> : <Play fill="currentColor" />}</button>
          <button type="button" className="sb-music-dock-open" onClick={() => setExpanded(value => !value)} aria-label={expanded ? "Close player details" : "Open player details"} aria-expanded={expanded}>{expanded ? <X /> : <ChevronUp />}</button>
        </div>
      )}
    </section>
  );
}
