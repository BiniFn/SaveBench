import { useSyncExternalStore } from "react";

export const LANGUAGES = [
  ["en", "English"], ["de", "Deutsch"], ["nl", "Nederlands"], ["fr", "Français"], ["es", "Español"],
  ["pt-BR", "Português (Brasil)"], ["it", "Italiano"], ["pl", "Polski"], ["ru", "Русский"], ["ar", "العربية"],
  ["ja", "日本語"], ["ko", "한국어"], ["zh-CN", "中文（简体）"], ["zh-TW", "繁體中文"], ["tr", "Türkçe"], ["vi", "Tiếng Việt"],
] as const;
export type LanguageCode = typeof LANGUAGES[number][0];
type Dictionary = Record<string, string>;

const STORAGE_KEY = "save-garage-language";
const VALID = new Set<string>(LANGUAGES.map(([code]) => code));
const RTL = new Set<string>(["ar"]);
let language = readLanguage();
let dictionary: Dictionary = {};
let requestVersion = 0;
const listeners = new Set<() => void>();
const cache = new Map<string, Dictionary>([["en", {}]]);

function readLanguage(): LanguageCode {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    return stored && VALID.has(stored) ? stored as LanguageCode : "en";
  } catch { return "en"; }
}

function notify() { listeners.forEach((listener) => listener()); }

async function loadDictionary(code: LanguageCode): Promise<Dictionary> {
  const cached = cache.get(code);
  if (cached) return cached;
  try {
    const response = await fetch(`/i18n/${encodeURIComponent(code)}.json`, { cache: "no-store", credentials: "same-origin" });
    if (!response.ok) return {};
    const value = await response.json() as unknown;
    if (!value || typeof value !== "object" || Array.isArray(value)) return {};
    const result = Object.fromEntries(Object.entries(value).filter((entry): entry is [string, string] => typeof entry[1] === "string"));
    cache.set(code, result);
    return result;
  } catch { return {}; }
}

function applyDocumentLanguage(code: string) {
  document.documentElement.lang = code;
  document.documentElement.dir = RTL.has(code) ? "rtl" : "ltr";
}

const initialLanguage = language;
void loadDictionary(initialLanguage).then((result) => {
  if (language === initialLanguage) dictionary = result;
  applyDocumentLanguage(language);
  notify();
});

export function subscribeLocale(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
export function getLanguage() { return language; }
export function translate(text: string) { return dictionary[text] || text; }

export function useLocale() {
  const code = useSyncExternalStore(subscribeLocale, getLanguage, () => "en");
  const setLanguage = async (next: string) => {
    if (!VALID.has(next)) return;
    const request = ++requestVersion;
    language = next as LanguageCode;
    const result = await loadDictionary(language);
    if (request !== requestVersion) return;
    dictionary = result;
    applyDocumentLanguage(language);
    try {
      if (language === "en") localStorage.removeItem(STORAGE_KEY);
      else localStorage.setItem(STORAGE_KEY, language);
    } catch { /* The current selection still applies when browser storage is disabled. */ }
    notify();
  };
  return { language: code, setLanguage, t: translate };
}

window.addEventListener("storage", (event) => {
  if (event.key !== STORAGE_KEY && event.key !== null) return;
  const request = ++requestVersion;
  const next = readLanguage();
  void loadDictionary(next).then((result) => {
    if (request !== requestVersion) return;
    language = next;
    dictionary = result;
    applyDocumentLanguage(next);
    notify();
  });
});
