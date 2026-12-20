'use strict';
(() => {
  const byId = id => document.getElementById(id);
  const openDialog = (button, dialog, close) => {
    byId(button).addEventListener('click', () => byId(dialog).showModal());
    byId(close).addEventListener('click', () => byId(dialog).close());
  };
  openDialog('sb-guide-open', 'sb-guide-dialog', 'sb-guide-close');
  openDialog('sb-library-open', 'sb-library-dialog', 'sb-library-close');

  const playerPanel = byId('sb-player');
  const playerSummary = playerPanel.querySelector('summary');
  const minimizePlayer = byId('sb-player-minimize');
  const setPlayerMinimized = minimized => {
    playerPanel.classList.toggle('is-minimized', minimized);
    playerSummary.setAttribute('aria-label', minimized ? 'Restore music player' : 'Open music player');
    try { localStorage.setItem('savebench-music-minimized', String(minimized)); } catch { /* Storage may be disabled. */ }
  };
  try {
    if (localStorage.getItem('savebench-music-minimized') === 'true') setPlayerMinimized(true);
  } catch { /* Storage may be disabled. */ }
  minimizePlayer.addEventListener('click', () => {
    playerPanel.open = false;
    setPlayerMinimized(true);
  });
  playerSummary.addEventListener('click', event => {
    if (!playerPanel.classList.contains('is-minimized')) return;
    event.preventDefault();
    setPlayerMinimized(false);
  });
  document.addEventListener('pointerdown', event => {
    if (playerPanel.open && !playerPanel.contains(event.target)) playerPanel.open = false;
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && playerPanel.open) {
      playerPanel.open = false;
      playerPanel.querySelector('summary').focus();
    }
  });

  const tracks = [
    {name: 'Flower In A Hurricane', artist: 'Justice ft. Tame Impala, SZA & King Gizzard', file: 'local-audio/flower.mp3'},
    {name: 'Burn This Shit Down', artist: 'Travis Scott', file: 'local-audio/burn.mp3'}
  ];
  const audio = new Audio();
  audio.preload = 'none';
  const play = byId('sb-play'), mute = byId('sb-mute'), volume = byId('sb-volume');
  const seek = byId('sb-seek'), shuffle = byId('sb-shuffle'), repeat = byId('sb-repeat');
  const message = byId('sb-audio-message'), list = byId('sb-track-list');
  let current = 0;
  let repeating = false;
  let seeking = false;
  const icon = name => '<svg aria-hidden="true"><use href="#sb-ico-' + name + '"/></svg>';
  const timeLabel = seconds => {
    const time = Number.isFinite(seconds) ? Math.max(0, Math.floor(seconds)) : 0;
    return Math.floor(time / 60) + ':' + String(time % 60).padStart(2, '0');
  };
  function syncTime() {
    const duration = Number.isFinite(audio.duration) ? audio.duration : 0;
    seek.disabled = duration <= 0;
    seek.max = String(duration || 100);
    if (!seeking) seek.value = String(audio.currentTime || 0);
    byId('sb-elapsed').textContent = timeLabel(seeking ? Number(seek.value) : audio.currentTime);
    byId('sb-duration').textContent = timeLabel(duration);
    seek.style.setProperty('--progress', (duration ? Math.min(100, Number(seek.value) / duration * 100) : 0) + '%');
  }
  const readPref = key => { try { return localStorage.getItem(key); } catch { return null; } };
  const writePref = (key, value) => { try { localStorage.setItem(key, value); } catch { /* Storage may be disabled. */ } };
  const savedVolume = readPref('savebench-music-volume');
  const level = savedVolume === null ? 35 : Math.max(0, Math.min(100, Number(savedVolume) || 0));
  volume.value = String(level);
  audio.volume = level / 100;
  audio.muted = readPref('savebench-music-muted') === 'true';
  let shuffled = readPref('savebench-music-shuffle') !== 'false';
  repeating = readPref('savebench-music-repeat') === 'true';
  if (shuffled) current = Math.floor(Math.random() * tracks.length);
  byId('sb-volume-value').textContent = level + '%';
  function syncPlayer() {
    const playing = !audio.paused && !audio.ended;
    play.innerHTML = icon(playing ? 'pause' : 'play');
    play.setAttribute('aria-label', playing ? 'Pause' : 'Play');
    mute.textContent = audio.muted ? 'Unmute' : 'Mute';
    mute.setAttribute('aria-pressed', String(audio.muted));
    shuffle.setAttribute('aria-pressed', String(shuffled));
    repeat.setAttribute('aria-pressed', String(repeating));
    byId('sb-player').classList.toggle('is-playing', playing);
    byId('sb-player-state').textContent = playing ? 'Playing' : 'Paused';
    byId('sb-mini-title').textContent = tracks[current].name;
    byId('sb-track-name').textContent = tracks[current].name;
    byId('sb-track-artist').textContent = tracks[current].artist;
    syncTime();
    Array.from(list.querySelectorAll('button')).forEach((button, i) => {
      if (i === current) button.setAttribute('aria-current', 'true');
      else button.removeAttribute('aria-current');
    });
  }
  function clearAutoplayRetry() {
    document.removeEventListener('pointerdown', retryAutoplay);
    document.removeEventListener('keydown', retryAutoplay);
  }
  function retryAutoplay(event) {
    if (!event.isTrusted || event.target.closest?.('#sb-player')) return;
    clearAutoplayRetry();
    start();
  }
  function start(autoplay = false) {
    if (!autoplay) clearAutoplayRetry();
    message.textContent = '';
    if (!audio.getAttribute('src')) audio.src = tracks[current].file;
    const result = audio.play();
    if (result && result.catch) result.catch(error => {
      if (autoplay && error.name === 'NotAllowedError') {
        message.textContent = 'Playback will start after your next interaction.';
        document.addEventListener('pointerdown', retryAutoplay);
        document.addEventListener('keydown', retryAutoplay);
      } else if (error.name !== 'AbortError') message.textContent = 'Playback could not start. Check that the local audio file is available.';
      syncPlayer();
    });
  }
  function selectTrack(index) {
    current = (index + tracks.length) % tracks.length;
    audio.src = tracks[current].file;
    syncPlayer();
    start();
  }
  function nextIndex(direction) {
    if (shuffled && tracks.length > 1) {
      return (current + 1 + Math.floor(Math.random() * (tracks.length - 1))) % tracks.length;
    }
    return (current + direction + tracks.length) % tracks.length;
  }
  tracks.forEach((track, index) => {
    const item = document.createElement('li'), button = document.createElement('button');
    button.type = 'button';
    const title = document.createElement('strong'), artist = document.createElement('span');
    title.textContent = track.name;
    artist.textContent = track.artist;
    button.append(title, artist);
    button.addEventListener('click', () => selectTrack(index));
    item.appendChild(button); list.appendChild(item);
  });
  play.addEventListener('click', () => { if (audio.paused) start(); else audio.pause(); });
  mute.addEventListener('click', () => { audio.muted = !audio.muted; writePref('savebench-music-muted', String(audio.muted)); syncPlayer(); });
  volume.addEventListener('input', () => {
    audio.volume = Number(volume.value) / 100;
    byId('sb-volume-value').textContent = volume.value + '%';
    writePref('savebench-music-volume', volume.value);
  });
  shuffle.addEventListener('click', () => {
    shuffled = !shuffled; writePref('savebench-music-shuffle', String(shuffled)); syncPlayer();
  });
  repeat.addEventListener('click', () => {
    repeating = !repeating; writePref('savebench-music-repeat', String(repeating)); syncPlayer();
  });
  seek.addEventListener('input', () => { seeking = true; syncTime(); });
  seek.addEventListener('change', () => {
    if (Number.isFinite(audio.duration)) audio.currentTime = Math.min(audio.duration, Number(seek.value));
    seeking = false; syncTime();
  });
  byId('sb-prev').addEventListener('click', () => {
    if (audio.currentTime > 3) { audio.currentTime = 0; syncTime(); }
    else selectTrack(nextIndex(-1));
  });
  byId('sb-next').addEventListener('click', () => selectTrack(nextIndex(1)));
  audio.addEventListener('ended', () => {
    if (repeating) { audio.currentTime = 0; start(); }
    else selectTrack(nextIndex(1));
  });
  audio.addEventListener('timeupdate', syncTime);
  audio.addEventListener('loadedmetadata', syncTime);
  audio.addEventListener('durationchange', syncTime);
  audio.addEventListener('play', syncPlayer);
  audio.addEventListener('pause', syncPlayer);
  audio.addEventListener('error', () => { message.textContent = 'This local track could not be loaded.'; syncPlayer(); });
  syncPlayer();
  start(true);

  const libraryMessage = byId('sb-library-message'), libraryList = byId('sb-library-list');
  const search = byId('sb-library-search'), sort = byId('sb-library-sort'), input = byId('sb-library-import');
  let database, records = [];
  function openDatabase() {
    if (!database) database = new Promise((resolve, reject) => {
      if (!window.indexedDB) { reject(new Error('Browser storage is unavailable.')); return; }
      const request = indexedDB.open('savebench-local-library', 1);
      request.onupgradeneeded = () => request.result.createObjectStore('files', {keyPath: 'id', autoIncrement: true});
      request.onsuccess = () => { request.result.onversionchange = () => request.result.close(); resolve(request.result); };
      request.onerror = () => reject(request.error || new Error('Could not open the library.'));
    }).catch(error => { database = null; throw error; });
    return database;
  }
  async function transact(mode, operation) {
    const db = await openDatabase();
    return new Promise((resolve, reject) => {
      const tx = db.transaction('files', mode);
      let result;
      try { result = operation(tx.objectStore('files')); }
      catch (error) { tx.abort(); reject(error); return; }
      tx.oncomplete = () => resolve(result && result.result);
      tx.onerror = tx.onabort = () => reject(tx.error || new Error('Library operation failed.'));
    });
  }
  function sizeLabel(bytes) {
    return bytes < 1024 ? bytes + ' B' : bytes < 1048576 ? (bytes / 1024).toFixed(1) + ' KB' : (bytes / 1048576).toFixed(1) + ' MB';
  }
  function showError(error) { libraryMessage.textContent = error.message || 'The library operation failed.'; }
  function renderLibrary() {
    const query = search.value.trim().toLowerCase();
    const shown = records.filter(r => (r.name + ' ' + r.filename).toLowerCase().includes(query)).sort((a, b) => {
      if (sort.value === 'name') return a.name.localeCompare(b.name);
      if (sort.value === 'size') return b.size - a.size;
      return b.added - a.added;
    });
    libraryList.replaceChildren();
    libraryMessage.textContent = shown.length + ' of ' + records.length + ' backups';
    shown.forEach(record => {
      const item = document.createElement('li'), name = document.createElement('div');
      name.className = 'sb-backup-name';
      name.textContent = record.name + ' · ' + sizeLabel(record.size) + ' · ' + new Date(record.added).toLocaleDateString();
      item.appendChild(name);
      const action = (label, fn) => {
        const button = document.createElement('button'); button.type = 'button'; button.textContent = label;
        button.addEventListener('click', () => Promise.resolve().then(fn).catch(showError)); item.appendChild(button);
      };
      action('Download', () => {
        const url = URL.createObjectURL(record.blob), link = document.createElement('a');
        link.href = url; link.download = record.filename; document.body.appendChild(link); link.click(); link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 4000);
      });
      action('Rename', async () => {
        const name = window.prompt('Backup name', record.name);
        if (!name || !name.trim()) return;
        await transact('readwrite', store => store.put({...record, name: name.trim().slice(0, 120)}));
        await reloadLibrary();
      });
      action('Delete', async () => {
        if (!window.confirm('Delete this browser backup?')) return;
        await transact('readwrite', store => store.delete(record.id)); await reloadLibrary();
      });
      libraryList.appendChild(item);
    });
  }
  async function reloadLibrary() {
    records = await transact('readonly', store => store.getAll()); renderLibrary();
  }
  byId('sb-library-open').addEventListener('click', () => reloadLibrary().catch(showError));
  search.addEventListener('input', renderLibrary);
  sort.addEventListener('change', renderLibrary);
  input.addEventListener('change', async () => {
    const files = Array.from(input.files || []);
    if (!files.length) return;
    try {
      await transact('readwrite', store => {
        files.forEach(file => store.add({name: file.name, filename: file.name, size: file.size, added: Date.now(), blob: file}));
      });
      await reloadLibrary();
    } catch (error) { showError(error); }
    finally { input.value = ''; }
  });
})();
