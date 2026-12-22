import { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import "./preferences-dialog.css";

const KEYS = {
  theme: "save-garage-theme",
  size: "save-garage-text-size",
  palette: "save-garage-palette",
  colour: "save-garage-colour-vision",
} as const;

type Preferences = { theme: string; size: string; palette: string; colour: string };
const DEFAULTS: Preferences = { theme: "dark", size: "100", palette: "original", colour: "default" };
const THEMES = ["dark", "light", "system"];
const SIZES = ["100", "125", "150", "175", "200"];
const PALETTES = ["original", "midnight", "ocean", "sunset", "lavender", "midnight-tropical", "forest", "ember", "arctic"];
const COLOURS = ["default", "protanopia", "deuteranopia", "tritanopia", "high-contrast"];

function readPreferences(): Preferences {
  try {
    return {
      theme: THEMES.includes(localStorage.getItem(KEYS.theme) || "dark") ? localStorage.getItem(KEYS.theme) || "dark" : "dark",
      size: SIZES.includes(localStorage.getItem(KEYS.size) || "100") ? localStorage.getItem(KEYS.size) || "100" : "100",
      palette: PALETTES.includes(localStorage.getItem(KEYS.palette) || "original") ? localStorage.getItem(KEYS.palette) || "original" : "original",
      colour: COLOURS.includes(localStorage.getItem(KEYS.colour) || "default") ? localStorage.getItem(KEYS.colour) || "default" : "default",
    };
  } catch { return DEFAULTS; }
}

function applyPreferences(value: Preferences) {
  const root = document.documentElement;
  const shownTheme = value.theme === "system"
    ? (window.matchMedia?.("(prefers-color-scheme: light)").matches ? "light" : "dark")
    : value.theme;
  if (shownTheme === "light") root.dataset.theme = "light";
  else delete root.dataset.theme;
  if (value.size === "100") delete root.dataset.textSize;
  else root.dataset.textSize = value.size;
  if (value.palette === "original") delete root.dataset.palette;
  else root.dataset.palette = value.palette;
  if (value.colour === "default") delete root.dataset.cv;
  else root.dataset.cv = value.colour;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", shownTheme === "light" ? "#f4f4f5" : "#0b0c0e");
}

export default function PreferencesDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [preferences, setPreferences] = useState<Preferences>(readPreferences);

  useEffect(() => {
    applyPreferences(preferences);
    try {
      (Object.keys(KEYS) as Array<keyof Preferences>).forEach((key) => {
        const value = preferences[key] === DEFAULTS[key] ? null : preferences[key];
        if (value === null) localStorage.removeItem(KEYS[key]);
        else localStorage.setItem(KEYS[key], value);
      });
    } catch { /* Preferences still apply in this tab when storage is unavailable. */ }
  }, [preferences]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  useEffect(() => {
    const media = window.matchMedia?.("(prefers-color-scheme: light)");
    const onSystem = () => { if (preferences.theme === "system") applyPreferences(preferences); };
    media?.addEventListener?.("change", onSystem);
    return () => media?.removeEventListener?.("change", onSystem);
  }, [preferences]);

  const set = (key: keyof Preferences, value: string) => setPreferences((current) => ({ ...current, [key]: value }));
  return <dialog ref={dialogRef} className="preferences-dialog" aria-labelledby="preferences-title" onClose={onClose} onCancel={(event) => { event.preventDefault(); onClose(); }}>
    <div className="preferences-heading">
      <div><span className="preferences-eyebrow">DISPLAY</span><h2 id="preferences-title">Preferences</h2><p>Theme, text size, colour palette, and accessibility.</p></div>
      <button type="button" className="preferences-close" aria-label="Close preferences" onClick={onClose}><X /></button>
    </div>
    <div className="preferences-body">
      <label className="preference-row"><span><strong>Theme</strong><small>Choose dark, light, or follow your device.</small></span><select value={preferences.theme} onChange={(event) => set("theme", event.target.value)}><option value="dark">Dark</option><option value="light">Light</option><option value="system">System</option></select></label>
      <label className="preference-row"><span><strong>Text size</strong><small>Scale the interface text from 100% to 200%.</small></span><select value={preferences.size} onChange={(event) => set("size", event.target.value)}>{SIZES.map((size) => <option key={size} value={size}>{size}%</option>)}</select></label>
      <label className="preference-row"><span><strong>Colour palette</strong><small>Use a different dark surface palette.</small></span><select value={preferences.palette} onChange={(event) => set("palette", event.target.value)}>{PALETTES.map((palette) => <option key={palette} value={palette}>{palette.replaceAll("-", " ").replace(/\b\w/g, (letter) => letter.toUpperCase())}</option>)}</select></label>
      <label className="preference-row"><span><strong>Colour accessibility</strong><small>Adjust status and interface colours for contrast.</small></span><select value={preferences.colour} onChange={(event) => set("colour", event.target.value)}>{COLOURS.map((colour) => <option key={colour} value={colour}>{colour.replaceAll("-", " ").replace(/\b\w/g, (letter) => letter.toUpperCase())}</option>)}</select></label>
    </div>
    <div className="preferences-footer"><span>Your choices stay in this browser.</span><button type="button" onClick={() => setPreferences(DEFAULTS)}>Reset preferences</button><button type="button" className="preferences-done" onClick={onClose}>Done</button></div>
  </dialog>;
}
