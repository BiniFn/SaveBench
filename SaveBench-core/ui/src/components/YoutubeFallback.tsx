import { useCallback, useEffect, useImperativeHandle, useRef, type Ref } from "react";

export type YoutubeFallbackControls = {
  play: () => void;
  pause: () => void;
  seek: (seconds: number) => void;
  volume: (level: number, muted: boolean) => void;
};

export default function YoutubeFallback({ videoId, controlsRef, onState, onTime, onError }: {
  videoId: string;
  controlsRef: Ref<YoutubeFallbackControls>;
  onState: (state: number) => void;
  onTime: (time: number, duration: number) => void;
  onError: () => void;
}) {
  const frame = useRef<HTMLIFrameElement>(null);
  const callbacks = useRef({ onState, onTime, onError });
  useEffect(() => { callbacks.current = { onState, onTime, onError }; }, [onState, onTime, onError]);
  const send = useCallback((message: object) => frame.current?.contentWindow?.postMessage(JSON.stringify(message), "https://www.youtube.com"), []);
  const command = useCallback((func: string, args: unknown[] = []) => send({ event: "command", func, args }), [send]);
  useImperativeHandle(controlsRef, () => ({
    play: () => command("playVideo"),
    pause: () => command("pauseVideo"),
    seek: seconds => command("seekTo", [seconds, true]),
    volume: (level, muted) => { command("setVolume", [level]); command(muted ? "mute" : "unMute"); },
  }));

  useEffect(() => {
    const receive = (event: MessageEvent) => {
      if (event.origin !== "https://www.youtube.com" || event.source !== frame.current?.contentWindow) return;
      let data: { event?: string; info?: number | { playerState?: number; currentTime?: number; duration?: number } };
      try { data = typeof event.data === "string" ? JSON.parse(event.data) : event.data; } catch { return; }
      if (!data || typeof data !== "object") return;
      if (data.event === "onError") callbacks.current.onError();
      if (data.event === "onStateChange" && typeof data.info === "number") callbacks.current.onState(data.info);
      if (data.event === "infoDelivery" && data.info && typeof data.info === "object") {
        if (typeof data.info.currentTime === "number" && typeof data.info.duration === "number")
          callbacks.current.onTime(data.info.currentTime, data.info.duration);
      }
    };
    const subscribe = () => {
      send({ event: "listening" });
      command("addEventListener", ["onStateChange"]);
      command("addEventListener", ["onError"]);
    };
    window.addEventListener("message", receive);
    const timer = window.setInterval(subscribe, 1000);
    subscribe();
    return () => { window.clearInterval(timer); window.removeEventListener("message", receive); };
  }, [videoId, send, command]);

  const origin = encodeURIComponent(window.location.origin);
  return <iframe ref={frame} title="YouTube music playback" referrerPolicy="strict-origin-when-cross-origin" allow="autoplay; encrypted-media; picture-in-picture" allowFullScreen
    src={"https://www.youtube.com/embed/" + videoId + "?autoplay=1&enablejsapi=1&origin=" + origin} />;
}
