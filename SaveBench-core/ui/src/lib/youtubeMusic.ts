import { useEffect, useRef, useState } from "react";

export type YoutubePlayer = {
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
  Player: new (element: HTMLIFrameElement, options: {
    events: {
      onReady: (event: { target: YoutubePlayer }) => void;
      onStateChange: (event: { data: number }) => void;
      onError: (event: { data: number }) => void;
      onAutoplayBlocked: () => void;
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

// Create the player only when its video is visible and selected.
export function useYoutubeMusic(videoId: string | undefined, onEvent: (event: number) => void, onError: (code: number) => void, revision: number) {
  const host = useRef<HTMLDivElement>(null);
  const player = useRef<YoutubePlayer | null>(null);
  const callbacks = useRef({ onEvent, onError });
  useEffect(() => { callbacks.current = { onEvent, onError }; }, [onEvent, onError]);
  const [readyId, setReadyId] = useState<string | undefined>();

  useEffect(() => {
    const container = host.current;
    if (!videoId || !container) return;
    let cancelled = false;
    let instance: YoutubePlayer | null = null;
    const frame = document.createElement("iframe");
    frame.title = "YouTube music player";
    frame.width = "100%";
    frame.height = "200";
    frame.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
    frame.referrerPolicy = "strict-origin-when-cross-origin";
    const params = new URLSearchParams({ enablejsapi: "1", autoplay: "1", origin: window.location.origin });
    const mount = () => {
      frame.src = "https://www.youtube.com/embed/" + videoId + "?" + params.toString();
      container.appendChild(frame);
    };
    void loadApi().then(api => {
      if (cancelled) return;
      mount();
      instance = new api.Player(frame, { events: {
        onReady: event => {
          if (cancelled) return;
          player.current = event.target;
          setReadyId(videoId);
          event.target.playVideo();
        },
        onStateChange: event => { if (!cancelled) callbacks.current.onEvent(event.data); },
        onError: event => { if (!cancelled) callbacks.current.onError(event.data); },
        onAutoplayBlocked: () => { if (!cancelled) callbacks.current.onEvent(-2); },
      } });
    }).catch(() => {
      if (!cancelled) { mount(); callbacks.current.onError(-1); }
    });
    return () => {
      cancelled = true;
      setReadyId(undefined);
      instance?.destroy();
      if (player.current === instance || !instance) player.current = null;
      frame.remove();
    };
  }, [videoId, revision]);

  return { host, player, ready: Boolean(videoId && readyId === videoId) };
}
