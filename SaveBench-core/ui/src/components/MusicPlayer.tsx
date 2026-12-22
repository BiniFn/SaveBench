import { useCallback, useEffect, useRef, useState } from "react";
import { ChevronDown, ChevronUp, ListMusic, Pause, Play, Repeat, SkipBack, SkipForward, Volume2, VolumeX, X } from "lucide-react";
import { useYoutubeMusic } from "@/lib/youtubeMusic";
import { YOUTUBE_PLAYLIST } from "@/lib/youtubePlaylist";
import YoutubeFallback, { type YoutubeFallbackControls } from "./YoutubeFallback";
import "./music-player.css";

type MusicTrack = {
  title: string;
  artist: string;
  image?: string;
  src?: string;
  youtubeId?: string;
};

const DEFAULT_PLAYLIST = "PLQZuxG28VdTo";

const TRACKS: MusicTrack[] = [
  { title: "Flower In A Hurricane", artist: "Justice ft. Tame Impala, SZA & King Gizzard", src: "/local-audio/flower.mp3", image: "/music-art/flower.svg" },
  { title: "Burn This Shit Down", artist: "Travis Scott", src: "/local-audio/burn.mp3", image: "/music-art/burn.svg" },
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
  const fallbackRef = useRef<YoutubeFallbackControls>(null);
  const [fallbackActive, setFallbackActive] = useState(false);
  const activeYoutube = useRef(false);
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
  const history = useRef<number[]>([]);
  const yt: ReturnType<typeof useYoutubeMusic> = useYoutubeMusic(DEFAULT_PLAYLIST, true, 0, state => {
    if (!fallbackActive) handleYoutubeState(state);
  });
  function handleYoutubeState(state: number) {
    if (!activeYoutube.current) return;
    if (state === -3 || state === -4) {
      setLoading(false); setPlaying(false);
      if (state === -3) setFallbackActive(true);
    }
    if (state === -2) {
      setLoading(false); setPlaying(false);
      setError("Your browser blocked automatic playback. Press Play in the YouTube player.");
    }
    if (state === 1) { setPlaying(true); setLoading(false); setError(""); }
    if (state === 2) { setPlaying(false); setLoading(false); }
    if (state === 0) {
      setPlaying(false);
      if (repeat && fallbackActive) { fallbackRef.current?.seek(0); fallbackRef.current?.play(); }
      else if (repeat) { yt.player.current?.seekTo(0, true); yt.player.current?.playVideo(); }
      else advance.current(1);
    }
  }
  const tracks: MusicTrack[] = [...TRACKS, ...YOUTUBE_PLAYLIST.map(item => ({
    title: item.title,
    artist: item.artist,
    youtubeId: item.id,
    image: "https://i.ytimg.com/vi/" + item.id + "/hqdefault.jpg",
  }))];
  const index = trackIndex < tracks.length ? trackIndex : 0;
  const track = tracks[index];
  const isYoutube = Boolean(track.youtubeId);
  const advance = useRef<(direction: 1 | -1) => void>(() => {});

  useEffect(() => {
    if (!isYoutube || !loading) return;
    const timer = window.setTimeout(() => {
      setLoading(false);
      setError("YouTube did not start. Try Play again or open the track on YouTube.");
    }, 12000);
    return () => window.clearTimeout(timer);
  }, [isYoutube, loading, trackIndex]);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;
    audio.volume = volume / 100;
    audio.muted = muted;
    yt.player.current?.setVolume(volume);
    if (muted) yt.player.current?.mute();
    else yt.player.current?.unMute();
    fallbackRef.current?.volume(volume, muted);
  }, [muted, volume, yt.player, yt.videos, fallbackActive]);

  useEffect(() => {
    if (!expanded || minimized) {
      if (activeYoutube.current) {
        yt.player.current?.pauseVideo();
        fallbackRef.current?.pause();
        setPlaying(false);
      }
    }
  }, [expanded, minimized, yt.player]);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;
    const sync = () => {
      if (activeYoutube.current) return;
      setCurrentTime(Number.isFinite(audio.currentTime) ? audio.currentTime : 0);
      setDuration(Number.isFinite(audio.duration) ? audio.duration : 0);
    };
    const onPlay = () => { if (!activeYoutube.current) { setPlaying(true); setLoading(false); } };
    const onPause = () => { if (!activeYoutube.current) { setPlaying(false); setLoading(false); } };
    const onError = () => {
      if (!activeYoutube.current && audio.getAttribute("src")) {
        setPlaying(false); setLoading(false); setError("This local track could not be loaded.");
      }
    };
    const onEnded = () => {
      if (activeYoutube.current) return;
      setPlaying(false);
      if (repeat) { audio.currentTime = 0; void audio.play().catch(() => setLoading(false)); }
      else advance.current(1);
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

  useEffect(() => {
    if (!isYoutube) return;
    const timer = window.setInterval(() => {
      const player = yt.player.current;
      if (player && activeYoutube.current && !fallbackActive) {
        setCurrentTime(player.getCurrentTime() || 0);
        setDuration(player.getDuration() || 0);
      }
    }, 500);
    return () => window.clearInterval(timer);
  }, [isYoutube, yt.player, fallbackActive]);

  const playLocal = useCallback(async (src: string) => {
    const audio = audioRef.current;
    if (!audio) return;
    setError(""); setLoading(true);
    if (audio.getAttribute("src") !== src) audio.src = src;
    try { await audio.play(); setLoading(false); }
    catch (reason) {
      setLoading(false); setPlaying(false);
      if (!(reason instanceof Error && reason.name === "AbortError"))
        setError("Playback could not start. Press Play to try again.");
    }
  }, []);

  function selectTrack(next: number) {
    const item = tracks[next];
    if (!item) return;
    if (next !== index) history.current.push(index);
    activeYoutube.current = Boolean(item.youtubeId);
    audioRef.current?.pause();
    yt.player.current?.pauseVideo();
    fallbackRef.current?.pause();
    setTrackIndex(next); writePref(PREF.track, String(next < TRACKS.length ? next : 0));
    yt.clearError();
    setCurrentTime(0); setDuration(0); setPlaying(false); setError("");
    if (item.youtubeId) {
      setExpanded(true); setMinimized(false); setLoading(true);
      setFallbackActive(!yt.ready);
      if (yt.ready) yt.player.current?.loadVideoById(item.youtubeId);
    } else if (item.src) {
      setFallbackActive(false);
      setLoading(true);
      void playLocal(item.src);
    }
  }

  function move(direction: 1 | -1) {
    if (direction === -1 && history.current.length) {
      const previous = history.current.pop()!;
      selectTrack(previous);
      history.current.pop();
      return;
    }
    const offset = shuffle && tracks.length > 1 ? 1 + Math.floor(Math.random() * (tracks.length - 1)) : 1;
    selectTrack((index + direction * offset + tracks.length) % tracks.length);
  }
  advance.current = move;

  function togglePlayback() {
    if (isYoutube) {
      setExpanded(true); setMinimized(false);
      if (playing) {
        if (fallbackActive) fallbackRef.current?.pause();
        else yt.player.current?.pauseVideo();
      } else {
        activeYoutube.current = true;
        yt.clearError();
        setError(""); setLoading(true);
        if (fallbackActive) fallbackRef.current?.play();
        else if (yt.ready) yt.player.current?.loadVideoById(track.youtubeId!);
        else { setFallbackActive(true); setLoading(true); }
      }
      return;
    }
    const audio = audioRef.current;
    if (!audio) return;
    activeYoutube.current = false;
    if (audio.paused || audio.ended) void playLocal(track.src!);
    else audio.pause();
  }

  function previousTrack() {
    if (!isYoutube && audioRef.current && audioRef.current.currentTime > 3) {
      audioRef.current.currentTime = 0; setCurrentTime(0);
    } else move(-1);
  }

  function seek(value: number) {
    if (isYoutube && fallbackActive) fallbackRef.current?.seek(value);
    else if (isYoutube) yt.player.current?.seekTo(value, true);
    else if (audioRef.current && Number.isFinite(audioRef.current.duration))
      audioRef.current.currentTime = Math.min(audioRef.current.duration, Math.max(0, value));
    setCurrentTime(value);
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

  return (
    <section className={`sb-music ${minimized ? "is-minimized" : ""} ${playing ? "is-playing" : ""}`} aria-label="Music player">
      <audio ref={audioRef} preload="none" aria-hidden="true" />
        <div className="sb-music-panel" role="region" aria-label="Music player controls" hidden={minimized || !expanded}>
          <div className="sb-music-panel-head">
            <div><span className="sb-music-kicker">SAVEBENCH AUDIO</span><span className="sb-music-local">PLAYLIST · {tracks.length} TRACKS</span></div>
            <button type="button" className="sb-music-icon-button" onClick={toggleMinimized} aria-label="Minimize music player"><ChevronDown /></button>
          </div>
          <div className="sb-music-art" hidden={isYoutube && !error && !(yt.error && !fallbackActive)} aria-hidden="true">
            <span className="sb-music-orbit sb-music-orbit-one" /><span className="sb-music-orbit sb-music-orbit-two" />
            {track.image ? <img className="sb-music-art-img" src={track.image} alt="" /> : <span className="sb-music-art-center"><ListMusic /></span>}
            <span className="sb-music-art-index">{String(index + 1).padStart(2, "0")} / {String(tracks.length).padStart(2, "0")}</span>
          </div>
          <div className="sb-music-youtube" hidden={!isYoutube || Boolean(error && !error.includes("automatic playback")) || Boolean(yt.error && !fallbackActive)}>
            <div ref={yt.host} hidden={fallbackActive} />
            {isYoutube && fallbackActive && track.youtubeId ? <YoutubeFallback key={track.youtubeId} videoId={track.youtubeId}
              controlsRef={fallbackRef} onError={() => {
                setLoading(false); setPlaying(false);
                setError("This video cannot play in the embedded player. Open it on YouTube to listen.");
              }} onState={handleYoutubeState} onTime={(time, length) => {
                if (activeYoutube.current) { setCurrentTime(time); setDuration(length); }
              }} /> : null}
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
                <li key={item.src || item.youtubeId || item.title}>
                  <button type="button" className={isCurrent ? "is-current" : ""} aria-current={isCurrent ? "true" : undefined} onClick={() => void selectTrack(index)}>
                    {item.image ? <img className="sb-music-track-thumb" src={item.image} alt="" loading="lazy" /> : <span className="sb-music-track-number">{String(index + 1).padStart(2, "0")}</span>}
                    <span><strong>{item.title}</strong><small>{item.artist}</small></span>
                    {item.youtubeId ? <span className="sb-music-youtube-badge">YT</span> : null}
                    {isCurrent && playing ? <span className="sb-music-playing-label">PLAYING</span> : null}
                  </button>
                </li>
              );
            })}
          </ol>
          {error || (isYoutube && !fallbackActive && yt.error) ? <p className="sb-music-error" role="status">{error || yt.error}</p> : null}
          {isYoutube ? <a className="sb-music-watch" href={"https://www.youtube.com/watch?v=" + track.youtubeId} target="_blank" rel="noreferrer">Open on YouTube</a> : null}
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
          <button type="button" className="sb-music-dock-open" onClick={() => setExpanded((value) => !value)} aria-label={expanded ? "Close player details" : "Open player details"} aria-expanded={expanded}>{expanded ? <X /> : <ChevronUp />}</button>
        </div>
      )}
    </section>
  );
}
