import { useEffect, useRef, useState } from "react";

type VideoData = { video_id?: string; title?: string; author?: string };
export type YoutubePlayer = {
  cuePlaylist: (options: { listType: string; list: string }) => void;
  getPlaylist: () => string[] | undefined;
  getVideoData: () => VideoData;
  loadVideoById: (id: string) => void;
  playVideo: () => void;
  pauseVideo: () => void;
  setVolume: (volume: number) => void;
  mute: () => void;
  unMute: () => void;
  getCurrentTime: () => number;
  getDuration: () => number;
  seekTo: (seconds: number, allowSeekAhead: boolean) => void;
  destroy: () => void;
};
type YoutubeApi = {
  Player: new (element: HTMLElement, options: {
    width: string; height: string;
    events: {
      onReady: (event: { target: YoutubePlayer }) => void;
      onStateChange: (event: { target: YoutubePlayer; data: number }) => void;
      onError: (event: { data: number }) => void;
    };
  }) => YoutubePlayer;
};
declare global {
  interface Window {
    YT?: YoutubeApi;
    onYouTubeIframeAPIReady?: () => void;
  }
}

let apiPromise: Promise<YoutubeApi> | undefined;
function loadApi() {
  if (window.YT?.Player) return Promise.resolve(window.YT);
  if (!apiPromise) {
    apiPromise = new Promise<YoutubeApi>((resolve, reject) => {
      const previous = window.onYouTubeIframeAPIReady;
      window.onYouTubeIframeAPIReady = () => {
        previous?.();
        if (window.YT?.Player) resolve(window.YT);
        else reject(new Error("YouTube player unavailable."));
      };
      const script = document.createElement("script");
      script.src = "https://www.youtube.com/iframe_api";
      script.onerror = () => { script.remove(); reject(new Error("Could not load YouTube.")); };
      document.head.appendChild(script);
    }).catch(error => { apiPromise = undefined; throw error; });
  }
  return apiPromise;
}

export function playlistId(value: string) {
  const input = value.trim();
  if (/^[\w-]{10,}$/.test(input)) return input;
  try {
    const url = new URL(input);
    if (!["youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"].includes(url.hostname)) return "";
    const id = url.searchParams.get("list") || "";
    return /^[\w-]{10,}$/.test(id) ? id : "";
  } catch { return ""; }
}

// Keep the iframe mounted while the player panel is open so YouTube can display its controls.
export function useYoutubeMusic(id: string, enabled: boolean, revision: number, onState: (state: number) => void) {
  const host = useRef<HTMLDivElement>(null);
  const player = useRef<YoutubePlayer | null>(null);
  const stateCallback = useRef(onState);
  useEffect(() => { stateCallback.current = onState; }, [onState]);
  const [videos, setVideos] = useState<string[]>([]);
  const [titles, setTitles] = useState<Record<string, VideoData>>({});
  const [error, setError] = useState("");
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!id || !enabled || !host.current) return;
    let cancelled = false;
    const mount = document.createElement("div");
    host.current.appendChild(mount);
    void loadApi().then(api => {
      if (cancelled) return;
      player.current = new api.Player(mount, {
        width: "100%", height: "200",
        events: {
          onReady: event => {
            if (cancelled) return;
            setReady(true);
            event.target.cuePlaylist({ listType: "playlist", list: id });
          },
          onStateChange: event => {
            if (cancelled) return;
            if (event.data === 5 || event.data === 1) {
              const ids = event.target.getPlaylist();
              if (ids?.length) setVideos([...ids]);
              const data = event.target.getVideoData();
              if (data.video_id && data.title) setTitles(old => ({ ...old, [data.video_id!]: data }));
            }
            stateCallback.current(event.data);
          },
          onError: () => { if (!cancelled) setError("YouTube could not play this video or load the playlist. Check the link and your connection."); },
        },
      });
    }).catch(() => { if (!cancelled) setError("Could not load YouTube. Check your connection."); });
    return () => {
      cancelled = true;
      player.current?.destroy();
      player.current = null;
      mount.remove();
    };
  }, [id, enabled, revision]);

  return { host, player, videos, titles, error, ready };
}
