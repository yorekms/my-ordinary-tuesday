(function () {
  'use strict';

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  /* ========================================================================
     LOCAL STORAGE HELPERS (SURVIVED TRACKER & AUDIO POSITION RESUME)
     ======================================================================== */
  function getSurvivedSet() {
    try {
      const arr = JSON.parse(localStorage.getItem('ot_survived') || '[]');
      return new Set(Array.isArray(arr) ? arr : []);
    } catch (e) { return new Set(); }
  }
  function saveSurvivedSet(set) {
    try { localStorage.setItem('ot_survived', JSON.stringify(Array.from(set))); } catch (e) {}
  }
  function getAudioPosMap() {
    try {
      return JSON.parse(localStorage.getItem('ot_audio_pos') || '{}') || {};
    } catch (e) { return {}; }
  }
  function saveAudioPos(slug, sec) {
    try {
      const m = getAudioPosMap();
      if (sec > 5) m[slug] = Math.floor(sec);
      else delete m[slug];
      localStorage.setItem('ot_audio_pos', JSON.stringify(m));
    } catch (e) {}
  }

  /* ========================================================================
     DAILY 60-SECOND TRIAGE STATE & DATE SEEDING
     ======================================================================== */
  function getLocalDateKey(offsetDays) {
    const d = new Date();
    if (offsetDays) d.setDate(d.getDate() + offsetDays);
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return y + '-' + m + '-' + day;
  }
  function hashDateSeed(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }
  function getDailyTriageState() {
    const def = { lastDate: '', lastPick: -1, lastOk: false, streak: 0, solved: 0, wins: 0 };
    try {
      const raw = JSON.parse(localStorage.getItem('ot_daily_triage_v1') || '{}');
      return Object.assign(def, raw || {});
    } catch (e) { return def; }
  }
  function saveDailyTriageState(st) {
    try { localStorage.setItem('ot_daily_triage_v1', JSON.stringify(st)); } catch (e) {}
  }

  /* ========================================================================
     DATA LOADER (CATALOG + EXHIBITS + EPIDEMIOLOGY + LAZY STORIES / BUNDLE)
     ======================================================================== */
  function injectBundleScript() {
    if (window.OT_BUNDLE && window.OT_BUNDLE.catalog) return Promise.resolve(window.OT_BUNDLE);
    return new Promise(function (resolve, reject) {
      const sc = document.createElement('script');
      sc.src = 'data/bundle.js';
      sc.onload = function () {
        if (window.OT_BUNDLE && window.OT_BUNDLE.catalog) resolve(window.OT_BUNDLE);
        else reject(new Error('OT_BUNDLE missing after script load'));
      };
      sc.onerror = reject;
      document.body.appendChild(sc);
    });
  }

  async function loadData() {
    const emptyEx = { meta: {}, stories: {}, exam: [], starterPacks: [] };
    const emptyEpi = { meta: {}, domains: [], countries: {}, storyMap: {} };
    const emptyIdx = { previews: {}, search: {} };
    const isStoryPage = document.body.dataset.page === 'story';
    const bv = encodeURIComponent(document.body.getAttribute('data-build-v') || '1');

    if (location.protocol === 'file:') {
      const b = await injectBundleScript();
      return {
        catalog: b.catalog,
        stories: b.stories || {},
        exhibits: b.exhibits || emptyEx,
        epidemiology: b.epidemiology || emptyEpi,
        searchIndex: b.searchIndex || emptyIdx
      };
    }

    try {
      if (isStoryPage) {
        const [catRes, stoRes, exRes, epiRes] = await Promise.all([
          fetch('data/catalog.json?v=' + bv),
          fetch('data/stories.json?v=' + bv),
          fetch('data/exhibits.json?v=' + bv).catch(function () { return { ok: false }; }),
          fetch('data/epidemiology.json?v=' + bv).catch(function () { return { ok: false }; })
        ]);
        if (catRes.ok && stoRes.ok) {
          return {
            catalog: await catRes.json(),
            stories: await stoRes.json(),
            exhibits: exRes.ok ? await exRes.json() : emptyEx,
            epidemiology: epiRes.ok ? await epiRes.json() : emptyEpi,
            searchIndex: emptyIdx
          };
        }
      } else {
        const [catRes, exRes, idxRes, epiRes] = await Promise.all([
          fetch('data/catalog.json?v=' + bv),
          fetch('data/exhibits.json?v=' + bv).catch(function () { return { ok: false }; }),
          fetch('data/search_index.json?v=' + bv).catch(function () { return { ok: false }; }),
          fetch('data/epidemiology.json?v=' + bv).catch(function () { return { ok: false }; })
        ]);
        if (catRes.ok) {
          return {
            catalog: await catRes.json(),
            stories: {},
            exhibits: exRes.ok ? await exRes.json() : emptyEx,
            epidemiology: epiRes.ok ? await epiRes.json() : emptyEpi,
            searchIndex: idxRes.ok ? await idxRes.json() : emptyIdx
          };
        }
      }
    } catch (e) {}

    const b = await injectBundleScript();
    return {
      catalog: b.catalog,
      stories: b.stories || {},
      exhibits: b.exhibits || emptyEx,
      epidemiology: b.epidemiology || emptyEpi,
      searchIndex: b.searchIndex || emptyIdx
    };
  }

  /* ========================================================================
     SHARED VARIABLE-SPEED AUDIO PLAYER (WITH RESUME & iOS AUDIO SESSION)
     ======================================================================== */
  function initAudioPlayer(meta) {
    const dock = document.getElementById('ot-player');
    if (!dock) return { playCase: function () {} };

    const audioEl = document.getElementById('otp-audio');
    const titleEl = document.getElementById('otp-title');
    const statusEl = document.getElementById('otp-status');
    const playBtn = document.getElementById('otp-play');
    const rewBtn = document.getElementById('otp-rew');
    const fwdBtn = document.getElementById('otp-fwd');
    const seekEl = document.getElementById('otp-seek');
    const curEl = document.getElementById('otp-cur');
    const totEl = document.getElementById('otp-tot');
    const modeBtn = document.getElementById('otp-mode');
    const nativeWrap = document.getElementById('otp-native');
    const iframeWrap = document.getElementById('otp-iframe-wrap');
    const iframeEl = document.getElementById('otp-iframe');
    const closeBtn = document.getElementById('otp-close');
    const transLink = document.getElementById('otp-transcript');
    const studioLink = document.getElementById('otp-studio');
    const spdBtns = dock.querySelectorAll('.otp-spd');

    let currentCase = null;
    let usingFallback = false;
    let triedProxy = false;
    let savedRate = 1.0;
    let lastSaveTick = 0;

    try {
      const r = parseFloat(localStorage.getItem('ot_rate') || '1');
      if (!isNaN(r) && r >= 0.75 && r <= 2.5) savedRate = r;
    } catch (e) {}

    function fmt(sec) {
      if (!isFinite(sec) || sec < 0) return '0:00';
      sec = Math.floor(sec);
      const h = Math.floor(sec / 3600);
      const m = Math.floor((sec % 3600) / 60);
      const s = sec % 60;
      const ss = s < 10 ? '0' + s : '' + s;
      if (h > 0) return h + ':' + (m < 10 ? '0' + m : m) + ':' + ss;
      return m + ':' + ss;
    }

    function applyRate(r) {
      savedRate = r;
      try { localStorage.setItem('ot_rate', String(r)); } catch (e) {}
      audioEl.playbackRate = r;
      audioEl.defaultPlaybackRate = r;
      spdBtns.forEach(function (b) {
        b.classList.toggle('active', Math.abs(parseFloat(b.dataset.spd) - r) < 0.01);
      });
    }

    function enablePlaybackAudioSession() {
      try {
        if (navigator.audioSession) navigator.audioSession.type = 'playback';
      } catch (e) {}
    }

    function showFallback(reason) {
      if (!currentCase || !currentCase.audioDriveId) {
        statusEl.textContent = reason || 'Audio unavailable offline';
        return;
      }
      usingFallback = true;
      try { audioEl.pause(); audioEl.removeAttribute('src'); audioEl.load(); } catch (e) {}
      nativeWrap.style.display = 'none';
      iframeWrap.style.display = 'block';
      iframeEl.src = 'https://drive.google.com/file/d/' + currentCase.audioDriveId + '/preview';
      modeBtn.textContent = 'Speed Player';
      statusEl.textContent = reason || 'Google Drive Backup Stream';
    }

    function loadNative(c, preferProxy) {
      enablePlaybackAudioSession();
      usingFallback = false;
      iframeEl.src = 'about:blank';
      iframeWrap.style.display = 'none';
      nativeWrap.style.display = 'block';
      modeBtn.textContent = 'Backup Player';

      const proxyUrl = c.audioDriveId ? (meta.audioStreamProxyBase + encodeURIComponent(c.audioDriveId)) : '';
      const src = (!preferProxy && c.audioDirectUrl) ? c.audioDirectUrl : (proxyUrl || c.audioDirectUrl);
      if (!src) {
        showFallback('Opening Drive preview...');
        return;
      }
      statusEl.textContent = (!preferProxy && c.audioDirectUrl) ? 'Connecting direct 256 kbps stream...' : 'Connecting Drive proxy stream...';
      audioEl.src = src;
      audioEl.load();
      applyRate(savedRate);

      // Resume from saved position if available
      const savedSec = getAudioPosMap()[c.slug] || 0;
      if (savedSec > 5) {
        audioEl.addEventListener('loadedmetadata', function onMeta() {
          audioEl.removeEventListener('loadedmetadata', onMeta);
          if (isFinite(audioEl.duration) && savedSec < audioEl.duration - 15) {
            audioEl.currentTime = savedSec;
          }
        });
      }

      const p = audioEl.play();
      if (p && p.catch) {
        p.catch(function () {
          statusEl.textContent = 'Press ▶ to start playback';
        });
      }
    }

    audioEl.addEventListener('playing', function () {
      playBtn.textContent = '❚❚';
      statusEl.textContent = (currentCase ? (currentCase.ep + ' · ' + currentCase.duration) : 'Playing') + ' · ' + savedRate + '×';
    });
    audioEl.addEventListener('pause', function () {
      playBtn.textContent = '▶';
      if (currentCase && audioEl.currentTime > 5) saveAudioPos(currentCase.slug, audioEl.currentTime);
    });
    audioEl.addEventListener('timeupdate', function () {
      curEl.textContent = fmt(audioEl.currentTime);
      if (isFinite(audioEl.duration) && audioEl.duration > 0) {
        totEl.textContent = fmt(audioEl.duration);
        seekEl.value = String(Math.round((audioEl.currentTime / audioEl.duration) * 1000));
        const now = Date.now();
        if (currentCase && now - lastSaveTick > 5000) {
          lastSaveTick = now;
          saveAudioPos(currentCase.slug, audioEl.currentTime);
        }
      }
    });
    audioEl.addEventListener('ended', function () {
      if (currentCase) saveAudioPos(currentCase.slug, 0);
    });
    audioEl.addEventListener('error', function () {
      if (usingFallback || !currentCase) return;
      if (!triedProxy && currentCase.audioDriveId && currentCase.audioDirectUrl) {
        triedProxy = true;
        loadNative(currentCase, true);
      } else {
        showFallback('Switched to Google Drive backup player');
      }
    });

    playBtn.addEventListener('click', function () {
      enablePlaybackAudioSession();
      if (audioEl.paused) audioEl.play(); else audioEl.pause();
    });
    rewBtn.addEventListener('click', function () {
      audioEl.currentTime = Math.max(0, (audioEl.currentTime || 0) - 15);
    });
    fwdBtn.addEventListener('click', function () {
      if (isFinite(audioEl.duration)) audioEl.currentTime = Math.min(audioEl.duration, (audioEl.currentTime || 0) + 30);
    });
    seekEl.addEventListener('input', function () {
      if (isFinite(audioEl.duration) && audioEl.duration > 0) {
        audioEl.currentTime = (parseFloat(seekEl.value) / 1000) * audioEl.duration;
      }
    });
    spdBtns.forEach(function (b) {
      b.addEventListener('click', function () { applyRate(parseFloat(b.dataset.spd)); });
    });
    modeBtn.addEventListener('click', function () {
      if (!currentCase) return;
      if (usingFallback) { triedProxy = false; loadNative(currentCase, false); }
      else showFallback('Google Drive Backup Stream');
    });
    closeBtn.addEventListener('click', function () {
      try { audioEl.pause(); } catch (e) {}
      iframeEl.src = 'about:blank';
      dock.classList.remove('open');
    });

    applyRate(savedRate);

    function buildStudioUrl(base, c) {
      const root = (base || 'https://yorekms.github.io/deep-dive-podcasts/resonance').replace(/\/+$/, '');
      if (c && c.audioDriveId) {
        return root + '/?view=listen&driveId=' + encodeURIComponent(c.audioDriveId) + '&hub=forensic-medicine&title=' + encodeURIComponent(c.episodeTitle || c.title || '') + '&autoplay=1';
      }
      return root + '/?view=listen&hub=forensic-medicine';
    }

    return {
      playCase: function (c) {
        currentCase = c;
        triedProxy = false;
        dock.classList.add('open');
        titleEl.textContent = 'FILE № ' + c.fileNo + ' — ' + c.title + ' (' + c.ep + ')';
        transLink.href = c.transcriptUrl || '#';
        transLink.style.display = c.transcriptUrl ? 'inline-block' : 'none';
        studioLink.href = buildStudioUrl(meta.transcriptStudioUrl, c);
        loadNative(c, false);
      }
    };
  }

  /* ========================================================================
     STANDALONE 10-QUESTION "WOULD YOU SURVIVE TUESDAY?" EXAM MODAL
     ======================================================================== */
  function initExamModal(examItems) {
    const modal = document.getElementById('ot-exam-modal');
    const panel = document.getElementById('ot-exam-panel');
    if (!modal || !panel || !examItems || !examItems.length) return { open: function () {} };

    let deck = [];
    let idx = 0;
    let score = 0;
    let answered = false;

    function drawDeck() {
      const pool = examItems.slice();
      for (let i = pool.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        const tmp = pool[i]; pool[i] = pool[j]; pool[j] = tmp;
      }
      deck = pool.slice(0, Math.min(10, pool.length));
      idx = 0; score = 0; answered = false;
    }

    function getVerdict(sc, tot) {
      const pct = sc / tot;
      if (pct >= 0.9) return { title: 'Certified Ordinary Tuesday Survivor', sub: 'Physics tried hard. You read the fine print, killed the breaker, and asked for co-oximetry.' };
      if (pct >= 0.7) return { title: 'Survived Until Wednesday (Singed Eyebrows)', sub: 'Solid instincts—though one or two smug household appliances nearly got your name on a case report.' };
      if (pct >= 0.4) return { title: 'Frequent Flyer at Urgent Care', sub: 'You fell for a couple of “looks normal” traps. Recommend bookmarking the Lying Lab Test poster immediately.' };
      return { title: 'Featured Case at Friday Morbidity & Mortality Rounds', sub: 'Good news: you took this quiz instead of testing 15,000 volts on wet pine. Read a few more chapters!' };
    }

    function renderStep() {
      if (idx >= deck.length) {
        const v = getVerdict(score, deck.length);
        panel.innerHTML =
          '<div class="ot-exam-top"><span>TUESDAY SURVIVAL EXAM · OFFICIAL VERDICT</span><button type="button" class="ot-btn small" id="ot-exam-close">Close ×</button></div>' +
          '<div class="ot-exam-score-card">' +
            '<div class="ot-exam-score-num">' + score + ' / ' + deck.length + '</div>' +
            '<h3 class="ot-exam-verdict">' + esc(v.title) + '</h3>' +
            '<p style="color:var(--ink-soft);margin:0 0 20px;font-size:14.5px;line-height:1.55;">' + esc(v.sub) + '</p>' +
            '<div class="ot-btn-row" style="justify-content:center;">' +
              '<button type="button" class="ot-btn primary" id="ot-exam-share">Copy Score to Share</button>' +
              '<button type="button" class="ot-btn" id="ot-exam-retry">🎲 Draw 10 New Scenarios</button>' +
              '<a class="ot-btn" href="poster.html">Open Lying Lab Poster ↗</a>' +
            '</div>' +
          '</div>';
        document.getElementById('ot-exam-close').onclick = close;
        document.getElementById('ot-exam-retry').onclick = function () { drawDeck(); renderStep(); };
        document.getElementById('ot-exam-share').onclick = function () {
          const txt = 'I scored ' + score + '/' + deck.length + ' on the "How Not to Die on an Ordinary Tuesday" Survival Exam — Verdict: ' + v.title + '. Try it: https://yorekms.github.io/my-ordinary-tuesday/?exam=1';
          navigator.clipboard.writeText(txt).then(function () {
            const b = document.getElementById('ot-exam-share');
            if (b) b.textContent = '✓ Score Copied!';
          });
        };
        return;
      }

      answered = false;
      const item = deck[idx];
      panel.innerHTML =
        '<div class="ot-exam-top">' +
          '<span>QUESTION ' + (idx + 1) + ' OF ' + deck.length + ' (POOL: ' + examItems.length + ') · SCORE: ' + score + '</span>' +
          '<button type="button" class="ot-btn small" id="ot-exam-close">Close ×</button>' +
        '</div>' +
        '<div class="ot-quiz-prompt">' + esc(item.q) + '</div>' +
        '<div class="ot-quiz-opts">' +
          item.options.map(function (op, i) {
            return '<button type="button" class="ot-quiz-opt" data-ex-opt="' + i + '">' + esc(op.label) + '</button>';
          }).join('') +
        '</div>' +
        '<div class="ot-quiz-feedback" id="ot-exam-fb"></div>' +
        '<div class="ot-btn-row" id="ot-exam-next-row" style="display:none;margin-top:14px;justify-content:space-between;align-items:center;">' +
          '<a class="ot-btn small" href="story.html?case=' + encodeURIComponent(item.caseSlug) + '" target="_blank" rel="noopener">Read ' + esc(item.caseRef) + ' ↗</a>' +
          '<button type="button" class="ot-btn primary" id="ot-exam-next">' + (idx + 1 < deck.length ? 'Next Scenario →' : 'See Final Verdict →') + '</button>' +
        '</div>';

      document.getElementById('ot-exam-close').onclick = close;
      panel.querySelectorAll('[data-ex-opt]').forEach(function (btn) {
        btn.onclick = function () {
          if (answered) return;
          answered = true;
          const pick = parseInt(btn.getAttribute('data-ex-opt'), 10);
          const chosen = item.options[pick];
          if (chosen.ok) score++;
          panel.querySelectorAll('[data-ex-opt]').forEach(function (b, bi) {
            b.disabled = true;
            if (item.options[bi].ok) b.classList.add('correct');
            else if (bi === pick) b.classList.add('wrong');
          });
          const fb = document.getElementById('ot-exam-fb');
          fb.className = 'ot-quiz-feedback show ' + (chosen.ok ? 'ok' : 'bad');
          fb.textContent = (chosen.ok ? '✓ ' : '✕ ') + chosen.why;
          document.getElementById('ot-exam-next-row').style.display = 'flex';
          document.getElementById('ot-exam-next').onclick = function () { idx++; renderStep(); };
        };
      });
    }

    function open() {
      drawDeck();
      modal.classList.add('open');
      renderStep();
    }
    function close() {
      modal.classList.remove('open');
    }
    modal.addEventListener('click', function (e) {
      if (e.target === modal) close();
    });
    return { open: open, close: close };
  }

  /* ========================================================================
     CLIENT-SIDE CANVAS PNG SURVIVAL CARD EXPORTER (ALL 136 STORIES!)
     ======================================================================== */
  function downloadSurvivalCardPng(story) {
    const W = 1200;
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d');

    function wrapLines(text, maxW, font) {
      ctx.font = font;
      const words = String(text || '').split(/\s+/);
      const lines = [];
      let cur = '';
      words.forEach(function (w) {
        const test = cur ? cur + ' ' + w : w;
        if (ctx.measureText(test).width > maxW && cur) {
          lines.push(cur);
          cur = w;
        } else {
          cur = test;
        }
      });
      if (cur) lines.push(cur);
      return lines;
    }

    // First pass: measure dynamic height
    const titleLines = wrapLines(story.title, W - 120, 'bold 44px Georgia, serif');
    const subLines = wrapLines(story.survivalCard.subhead, W - 120, 'italic 23px Georgia, serif');
    const looksLines = wrapLines('LOOKS LIKE: ' + String(story.looksLike || ''), W - 176, 'bold 19px sans-serif');
    const actuallyLines = wrapLines('ACTUALLY IS: ' + String(story.actuallyIs || ''), W - 176, 'bold 19px sans-serif');
    const stripH = Math.max(72, 24 + (looksLines.length + actuallyLines.length) * 26 + 12);
    const stepBlocks = story.survivalCard.steps.map(function (st, i) {
      const aLines = wrapLines('0' + (i + 1) + ' · ' + st.action, W - 160, 'bold 21px monospace');
      const dLines = wrapLines(st.detail, W - 160, '21px sans-serif');
      return { aLines: aLines, dLines: dLines, h: aLines.length * 28 + dLines.length * 29 + 34 };
    });

    const totalStepH = stepBlocks.reduce(function (s, b) { return s + b.h + 16; }, 0);
    const H = 188 + stripH + titleLines.length * 52 + subLines.length * 32 + totalStepH + 115;
    canvas.width = W;
    canvas.height = H;

    // Background gallery ivory + dashed tear border
    ctx.fillStyle = '#181B20';
    ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#FAF9F6';
    ctx.fillRect(28, 28, W - 56, H - 56);

    // Crimson top accent bar
    ctx.fillStyle = '#B41C1C';
    ctx.fillRect(28, 28, W - 56, 12);

    // Dotted scissor frame
    ctx.strokeStyle = '#B41C1C';
    ctx.lineWidth = 2.5;
    ctx.setLineDash([10, 8]);
    ctx.strokeRect(44, 54, W - 88, H - 108);
    ctx.setLineDash([]);

    let y = 98;
    ctx.fillStyle = '#B41C1C';
    ctx.font = 'bold 19px monospace';
    ctx.fillText('✂ FIRST 60 SECONDS SURVIVAL CARD  ·  FILE № ' + story.fileNo, 68, y);

    y += 48;
    ctx.fillStyle = '#18181B';
    ctx.font = 'bold 44px Georgia, serif';
    titleLines.forEach(function (ln) { ctx.fillText(ln, 68, y); y += 52; });

    y += 4;
    ctx.fillStyle = '#44403C';
    ctx.font = 'italic 23px Georgia, serif';
    subLines.forEach(function (ln) { ctx.fillText(ln, 68, y); y += 32; });

    // Looks Like vs Actually Is strip
    y += 14;
    ctx.fillStyle = '#FDF2F2';
    ctx.fillRect(68, y, W - 136, stripH);
    ctx.fillStyle = '#B41C1C';
    ctx.fillRect(68, y, 6, stripH);
    let vy = y + 30;
    ctx.fillStyle = '#18181B';
    ctx.font = 'bold 19px sans-serif';
    looksLines.forEach(function (ln) { ctx.fillText(ln, 88, vy); vy += 26; });
    vy += 2;
    ctx.fillStyle = '#B41C1C';
    actuallyLines.forEach(function (ln) { ctx.fillText(ln, 88, vy); vy += 26; });
    y += stripH + 22;

    // Steps
    stepBlocks.forEach(function (blk) {
      ctx.fillStyle = '#FFFFFF';
      ctx.fillRect(68, y, W - 136, blk.h);
      ctx.strokeStyle = '#E4E0D8';
      ctx.lineWidth = 2;
      ctx.strokeRect(68, y, W - 136, blk.h);

      let sy = y + 32;
      ctx.fillStyle = '#B41C1C';
      ctx.font = 'bold 21px monospace';
      blk.aLines.forEach(function (ln) { ctx.fillText(ln, 90, sy); sy += 28; });

      ctx.fillStyle = '#292524';
      ctx.font = '21px sans-serif';
      blk.dLines.forEach(function (ln) { ctx.fillText(ln, 90, sy); sy += 29; });

      y += blk.h + 16;
    });

    // Footer watermark
    ctx.fillStyle = '#78716C';
    ctx.font = 'bold 18px monospace';
    ctx.fillText('HOW NOT TO DIE ON AN ORDINARY TUESDAY  ·  my-ordinary-tuesday.carrd.co', 68, H - 72);

    const a = document.createElement('a');
    a.download = 'Ordinary_Tuesday_Case_' + story.fileNo + '_' + story.slug + '.png';
    a.href = canvas.toDataURL('image/png');
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  /* ========================================================================
     INDEX PAGE RENDERER
     ======================================================================== */
  function renderIndex(data, player) {
    const catalog = data.catalog;
    const exhibits = data.exhibits || { stories: {}, exam: [], starterPacks: [] };
    const liveCases = catalog.cases.filter(function (c) { return c.status === 'live'; });
    const totalWords = catalog.cases.reduce(function (s, c) { return s + (c.spokenWords || 0); }, 0);
    const survivedSet = getSurvivedSet();
    const exam = initExamModal(exhibits.exam);

    const updatedEl = document.getElementById('meta-updated');
    if (updatedEl) updatedEl.textContent = 'UPDATED ' + catalog.meta.updated;

    const navCatLink = document.getElementById('nav-catalog-link');
    if (navCatLink) navCatLink.textContent = 'All ' + catalog.cases.length + ' Stories';
    const catHeading = document.getElementById('catalog-heading');
    if (catHeading) catHeading.textContent = 'All ' + catalog.cases.length + ' Stories — Browse by Danger Zone';

    const navExam = document.getElementById('nav-exam-link');
    if (navExam) {
      navExam.addEventListener('click', function (e) {
        e.preventDefault();
        exam.open();
      });
    }

    const statsEl = document.getElementById('masthead-stats');
    const bookPdfUrl = (catalog.meta && catalog.meta.bookPdfUrl) || 'https://github.com/yorekms/my-ordinary-tuesday/releases/download/latest-book/Ordinary_Tuesday_Book_Draft_Latest.pdf';
    const imageStockZipUrl = (catalog.meta && catalog.meta.imageStockZipUrl) || 'https://github.com/yorekms/my-ordinary-tuesday/releases/download/latest-book/Ordinary_Tuesday_Images_Stock_All_Exhibits.zip';
    if (statsEl) {
      const exStories = (exhibits.meta && exhibits.meta.ccByClinicalExhibitStories) || 0;
      statsEl.innerHTML =
        '<span class="ot-stat-chip crimson">' + liveCases.length + ' Stories Live</span>' +
        (exStories ? '<span class="ot-stat-chip">🩻 ' + exStories + ' Verified Exhibits</span>' : '') +
        '<span class="ot-stat-chip">📐 ' + liveCases.length + ' Illustrated</span>' +
        '<button type="button" class="ot-stat-chip clickable" id="survived-counter-chip" title="Open your Forensic Field Passport &amp; 6-Room Progress">🎖️ ' + survivedSet.size + ' / ' + liveCases.length + ' Survived</button>' +
        '<button type="button" class="ot-btn primary small" id="open-exam-btn" style="border-radius:999px;">🧪 Take Survival Exam</button>' +
        '<a class="ot-btn steel small" href="#book-editions" style="border-radius:999px;">📕 Full-Color Print Books</a>' +
        '<button type="button" class="ot-btn small" id="random-case-btn" style="border-radius:999px;">🎲 Random Case</button>' +
        '<a class="ot-btn small" href="cards.html" style="border-radius:999px;">🪪 Fridge 6-Pack</a>' +
        '<a class="ot-btn small" href="poster.html" style="border-radius:999px;">🖨 Lying Lab Poster</a>';

      const randBtn = document.getElementById('random-case-btn');
      if (randBtn && liveCases.length) {
        randBtn.addEventListener('click', function () {
          const pick = liveCases[Math.floor(Math.random() * liveCases.length)];
          location.href = 'story.html?case=' + encodeURIComponent(pick.slug);
        });
      }
      const examBtn = document.getElementById('open-exam-btn');
      if (examBtn) examBtn.addEventListener('click', function () { exam.open(); });
    }

    // 60-Second Daily Triage Challenge (Deterministic Daily Case + Unlimited Bonus Practice + 1-Click Share)
    const dailyRoot = document.getElementById('daily-triage');
    if (dailyRoot && exhibits.exam && exhibits.exam.length) {
      const examPool = exhibits.exam;
      const todayKey = getLocalDateKey(0);
      const yesterdayKey = getLocalDateKey(-1);
      const dailyIdx = hashDateSeed('ordinary-tuesday-' + todayKey) % examPool.length;
      let activeExamIdx = dailyIdx;
      let bonusMode = false;
      let bonusPick = -1;

      function renderDailyTriage() {
        const st = getDailyTriageState();
        const isOfficial = !bonusMode && activeExamIdx === dailyIdx;
        const item = examPool[activeExamIdx] || examPool[0];
        const linkedCase = catalog.cases.find(function (c) { return c.slug === item.caseSlug; });
        const alreadyToday = (st.lastDate === todayKey) && isOfficial;
        const pickedIdx = isOfficial ? (alreadyToday ? st.lastPick : -1) : bonusPick;
        const isAnswered = pickedIdx >= 0 && pickedIdx < item.options.length;
        const chosenOpt = isAnswered ? item.options[pickedIdx] : null;
        const rightOpt = item.options.find(function (o) { return o.ok; }) || item.options[0];
        const displayStreak = (st.lastDate === todayKey || st.lastDate === yesterdayKey) ? (st.streak || 0) : 0;
        const letters = ['A', 'B', 'C', 'D'];

        dailyRoot.innerHTML =
          '<div class="ot-daily-card">' +
            '<div class="ot-daily-top">' +
              '<span class="ot-daily-kicker"><span class="ot-live-dot"></span>' +
                (isOfficial ? ('⚡ TODAY’S 60-SECOND TRIAGE · ' + esc(todayKey)) : '🎲 BONUS PRACTICE TRIAGE · UNLIMITED DRILL') +
              '</span>' +
              '<div class="ot-daily-badges">' +
                '<span class="ot-daily-pill streak">🔥 Streak: ' + displayStreak + 'd</span>' +
                '<span class="ot-daily-pill">✓ First-Try Saves: ' + (st.wins || 0) + ' / ' + (st.solved || 0) + '</span>' +
                (bonusMode ? '<button type="button" class="ot-pbtn" id="dt-back-daily">↺ Today’s Official Case</button>' : '') +
                '<button type="button" class="ot-pbtn" id="dt-draw-bonus">🎲 Try Another Scenario</button>' +
              '</div>' +
            '</div>' +
            '<div class="ot-daily-body">' +
              '<div class="ot-daily-head-row">' +
                '<h2 class="ot-daily-title">Will You Make the Right Call in the First 60 Seconds?</h2>' +
                '<span class="ot-daily-sub">' + esc(item.caseRef || 'Peer-Reviewed Case') + (linkedCase ? ' · ' + esc(linkedCase.ep) : '') + '</span>' +
              '</div>' +
              '<p class="ot-daily-prompt">' + esc(item.q) + '</p>' +
              '<div class="ot-daily-opts">' +
                item.options.map(function (op, oi) {
                  let cls = 'ot-daily-opt';
                  if (isAnswered) {
                    if (op.ok) cls += ' correct';
                    else if (oi === pickedIdx) cls += ' wrong';
                  }
                  return (
                    '<button type="button" class="' + cls + '" data-dt-opt="' + oi + '"' + (isAnswered ? ' disabled' : '') + '>' +
                      '<span class="ot-daily-opt-key">' + letters[oi] + '</span>' +
                      '<span>' + esc(op.label) + '</span>' +
                    '</button>'
                  );
                }).join('') +
              '</div>' +
              (isAnswered ? (
                '<div class="ot-quiz-feedback show ' + (chosenOpt.ok ? 'ok' : 'bad') + '" style="margin-top:14px;">' +
                  '<strong>' + (chosenOpt.ok ? '✓ SURVIVED ON FIRST INSTINCT: ' : '✕ MORGUE LESSON — SEE THE 60-SECOND SAVE: ') + '</strong>' +
                  esc(chosenOpt.why) +
                  (!chosenOpt.ok && rightOpt && rightOpt !== chosenOpt ? (' <strong style="display:block;margin-top:6px;">Winning Move: ' + esc(rightOpt.label) + ' — ' + esc(rightOpt.why) + '</strong>') : '') +
                '</div>' +
                '<div class="ot-daily-actions">' +
                  '<div class="ot-btn-row" style="margin-top:0;">' +
                    '<button type="button" class="ot-btn primary small" id="dt-share-btn">📋 Share My Verdict</button>' +
                    '<a class="ot-btn small" href="story.html?case=' + encodeURIComponent(item.caseSlug) + '">📖 Read ' + esc(item.caseRef || 'Full Story') + ' →</a>' +
                    (linkedCase ? '<button type="button" class="ot-btn steel small" data-play-slug="' + esc(linkedCase.slug) + '">▶ Play Audio (' + esc(linkedCase.duration || 'Deep Dive') + ')</button>' : '') +
                  '</div>' +
                  '<button type="button" class="ot-btn small" id="dt-next-bonus">🎲 Next Bonus Triage →</button>' +
                '</div>'
              ) : '') +
            '</div>' +
          '</div>';

        dailyRoot.querySelectorAll('[data-dt-opt]').forEach(function (btn) {
          btn.onclick = function () {
            const pick = parseInt(btn.getAttribute('data-dt-opt'), 10);
            const ok = !!(item.options[pick] && item.options[pick].ok);
            if (isOfficial) {
              const cur = getDailyTriageState();
              if (cur.lastDate !== todayKey) {
                const cont = (cur.lastDate === yesterdayKey);
                cur.streak = ok ? ((cont ? (cur.streak || 0) : 0) + 1) : 0;
                cur.solved = (cur.solved || 0) + 1;
                if (ok) cur.wins = (cur.wins || 0) + 1;
                cur.lastDate = todayKey;
                cur.lastPick = pick;
                cur.lastOk = ok;
                saveDailyTriageState(cur);
              }
            } else {
              bonusPick = pick;
            }
            renderDailyTriage();
          };
        });

        const drawBtn = document.getElementById('dt-draw-bonus');
        const nextBonusBtn = document.getElementById('dt-next-bonus');
        function pickBonus() {
          if (examPool.length <= 1) return;
          let nxt = activeExamIdx;
          while (nxt === activeExamIdx) {
            nxt = Math.floor(Math.random() * examPool.length);
          }
          bonusMode = true;
          activeExamIdx = nxt;
          bonusPick = -1;
          renderDailyTriage();
        }
        if (drawBtn) drawBtn.onclick = pickBonus;
        if (nextBonusBtn) nextBonusBtn.onclick = pickBonus;

        const backBtn = document.getElementById('dt-back-daily');
        if (backBtn) {
          backBtn.onclick = function () {
            bonusMode = false;
            activeExamIdx = dailyIdx;
            bonusPick = -1;
            renderDailyTriage();
          };
        }

        const shareBtn = document.getElementById('dt-share-btn');
        if (shareBtn && chosenOpt) {
          shareBtn.onclick = function () {
            const cur = getDailyTriageState();
            const strk = (cur.lastDate === todayKey || cur.lastDate === yesterdayKey) ? (cur.streak || 0) : 0;
            const tag = isOfficial ? ('Daily 60s Triage (' + todayKey + ')') : 'Bonus 60s Triage';
            const badge = chosenOpt.ok ? '🟩 Survived on 1st Instinct' : '🟥 → 🟩 Learned at the Autopsy Table';
            const shareTxt =
              '🩺 Ordinary Tuesday — ' + tag + '\n' +
              (item.caseRef || 'Forensic Dispatch') + ': ' + badge + (strk > 0 ? ' (🔥 Streak: ' + strk + ')' : '') + '\n' +
              'Could you make the right call in the first 60 seconds?\n' +
              'https://my-ordinary-tuesday.carrd.co';
            navigator.clipboard.writeText(shareTxt).then(function () {
              shareBtn.textContent = '✓ Verdict Copied!';
              setTimeout(function () { shareBtn.textContent = '📋 Share My Verdict'; }, 2200);
            });
          };
        }
      }

      renderDailyTriage();
    }

    // Full-Color Print Bookstore & Free Open-Access Archive Shelf
    const bookShelfEl = document.getElementById('book-editions');
    if (bookShelfEl) {
      const em = exhibits.meta || {};
      const priN = em.primaryClinicalExhibitStories || 0;
      const refN = em.referenceClinicalExhibitStories || 0;
      const hazN = em.hazardFieldPhotoStories || 0;
      const totImgs = em.ccByClinicalExhibitImages || 0;
      const diagN = em.bespokeInfographics || 0;
      const totExStories = em.ccByClinicalExhibitStories || 0;
      const stockDetail = (refN || hazN)
        ? (priN + ' Primary Case · ' + refN + ' Peer-Reviewed Reference · ' + hazN + ' Verified Hazard Photos')
        : (totExStories + ' Primary Peer-Reviewed CC BY Case Exhibits');
      const printEds = (catalog.meta && catalog.meta.printEditions) || [];
      const flagEd = printEds.find(function (e) { return e.id === 'flagship'; });
      const volEds = printEds.filter(function (e) { return e.id !== 'flagship'; });

      function buyBtnHtml(ed, extraCls) {
        const priceStr = ed.suggestedRetailUsd ? ('$' + Number(ed.suggestedRetailUsd).toFixed(2)) : '';
        if (ed.amazonUrl) {
          return '<a class="ot-btn primary ' + (extraCls || '') + '" href="' + esc(ed.amazonUrl) + '" target="_blank" rel="noopener">📕 Buy on Amazon (' + priceStr + ') ↗</a>';
        }
        return '<button type="button" class="ot-btn primary ' + (extraCls || '') + '" data-order-edition="' + esc(ed.id) + '">📕 Order Full-Color Print (' + priceStr + ')</button>';
      }

      const flagshipHtml = flagEd ? (
        '<div class="ot-bookstore-flagship">' +
          '<div style="display:flex;justify-content:center;">' +
            '<img class="ot-book-cover-img" src="' + esc(flagEd.coverThumb) + '" alt="' + esc(flagEd.fullTitle) + '" loading="lazy" data-order-edition="' + esc(flagEd.id) + '" style="cursor:pointer;" />' +
          '</div>' +
          '<div>' +
            '<div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:6px;">' +
              '<span style="font-family:var(--font-mono);font-size:10.5px;font-weight:700;color:#FCA5A5;letter-spacing:0.08em;">★ RECOMMENDED SINGLE-VOLUME GIFT &amp; DESK EDITION · 6" × 9" FULL COLOR</span>' +
              '<span class="ot-vol-price">$' + Number(flagEd.suggestedRetailUsd || 27.95).toFixed(2) + '</span>' +
            '</div>' +
            '<h3 style="font-family:var(--font-serif);font-size:1.55rem;margin:0 0 6px;color:#FFF;line-height:1.15;">' + esc(flagEd.volumeTitle) + '</h3>' +
            '<p style="margin:0 0 10px;font-size:0.94rem;color:#CBD5E1;line-height:1.52;">' + esc(flagEd.subtitle) + ' — ' + flagEd.chapterCount + ' signature illustrated chapters (' + flagEd.pageCount + ' pages, full-color clinical &amp; hazard exhibits + bespoke vector blueprints).</p>' +
            '<div class="ot-btn-row">' +
              buyBtnHtml(flagEd, '') +
              '<a class="ot-btn" href="' + esc(flagEd.releaseInteriorUrl) + '" target="_blank" rel="noopener">⬇ Free 6"×9" Color PDF (' + flagEd.pageCount + ' pp) ↗</a>' +
            '</div>' +
          '</div>' +
        '</div>'
      ) : '';

      const volsHtml = volEds.length ? (
        '<div>' +
          '<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:8px;margin:6px 0 8px;">' +
            '<div style="font-family:var(--font-mono);font-size:11px;font-weight:700;letter-spacing:0.06em;color:var(--ink);">THE COMPLETE ' + liveCases.length + '-CHAPTER COLLECTOR’S SET · VOLUMES I–IV (6" × 9" FULL COLOR)</div>' +
            '<span style="font-family:var(--font-mono);font-size:10.5px;color:var(--ink-muted);">Buy any individual room volume or collect all four</span>' +
          '</div>' +
          '<div class="ot-bookstore-vols">' +
            volEds.map(function (v) {
              return (
                '<article class="ot-vol-card">' +
                  '<div class="ot-vol-card-top">' +
                    '<img src="' + esc(v.coverThumb) + '" alt="' + esc(v.fullTitle) + '" loading="lazy" data-order-edition="' + esc(v.id) + '" style="cursor:pointer;" />' +
                    '<div>' +
                      '<div style="font-family:var(--font-mono);font-size:9.5px;font-weight:700;color:var(--crimson);letter-spacing:0.05em;">' + esc(v.volumeLabel.replace('COMPLETE ARCHIVE · ', '')) + '</div>' +
                      '<h4 style="font-family:var(--font-serif);font-size:1.06rem;margin:2px 0 4px;line-height:1.18;">' + esc(v.volumeTitle) + '</h4>' +
                      '<div style="font-family:var(--font-mono);font-size:10px;color:var(--ink-muted);margin-bottom:5px;">' + v.chapterCount + ' Cases · ' + v.pageCount + ' pp · <span class="ot-vol-price">$' + Number(v.suggestedRetailUsd).toFixed(2) + '</span></div>' +
                      '<p style="margin:0;font-size:11.6px;line-height:1.42;color:var(--ink-soft);">' + esc(v.subtitle) + '</p>' +
                    '</div>' +
                  '</div>' +
                  '<div class="ot-btn-row" style="margin-top:0;">' +
                    buyBtnHtml(v, 'small') +
                    '<a class="ot-btn small" href="' + esc(v.releaseInteriorUrl) + '" target="_blank" rel="noopener">Free PDF ↗</a>' +
                  '</div>' +
                '</article>'
              );
            }).join('') +
          '</div>' +
        '</div>'
      ) : '';

      bookShelfEl.innerHTML =
        '<div class="ot-book-shelf">' +
          '<div class="ot-book-shelf-head">' +
            '<div>' +
              '<div class="ot-book-shelf-kicker">PRINT BOOKSTORE &amp; 100% OPEN-ACCESS DIGITAL EDITIONS</div>' +
              '<h2>Own the Full-Color 6" × 9" Print Books — Or Read Free Forever</h2>' +
              '<p class="ot-book-shelf-sub">Because a single 1,535-page volume exceeds physical paperback spines (and copy shops charge $300!), we typeset crisp 6" × 9" full-color print editions: grab the single-volume <strong>54-Case Flagship Edition</strong> or any volume of the <strong>Complete ' + liveCases.length + '-Chapter 4-Volume Collector’s Set</strong>—while every digital edition stays 100% free and ad-free.</p>' +
            '</div>' +
          '</div>' +
          flagshipHtml +
          volsHtml +
          '<div class="ot-book-metrics">' +
            '<div class="ot-book-metric"><strong>' + liveCases.length + ' Chapters</strong><span>Parts I–VI · Auto-Synced TOC</span></div>' +
            '<div class="ot-book-metric"><strong>' + totImgs + ' Verified Images</strong><span>' + esc(stockDetail) + '</span></div>' +
            '<div class="ot-book-metric"><strong>' + diagN + ' Vector SVGs</strong><span>Infinite-DPI Forensic Diagrams</span></div>' +
            '<div class="ot-book-metric"><strong>100% Cleared</strong><span>CC BY / CC0 / Public Domain Ledger</span></div>' +
          '</div>' +
          '<div class="ot-btn-row">' +
            '<a class="ot-btn steel" href="' + esc(bookPdfUrl) + '" target="_blank" rel="noopener">⬇ Master Single-File Omnibus PDF (' + liveCases.length + ' Ch · 1,535 pp) ↗</a>' +
            '<a class="ot-btn" href="book/Ordinary_Tuesday_Print.html" target="_blank" rel="noopener">📖 Browser Print Layout ↗</a>' +
            '<a class="ot-btn" href="' + esc(imageStockZipUrl) + '" target="_blank" rel="noopener">📦 Commercial Image Stock (.zip) ↗</a>' +
            '<a class="ot-btn" href="assets/exhibits/IMAGE_STOCK_MANIFEST.csv" target="_blank" rel="noopener">📋 License Ledger (.csv) ↗</a>' +
            '<a class="ot-btn" href="book/Ordinary_Tuesday_Manuscript.md" target="_blank" rel="noopener">📝 Markdown Manuscript ↗</a>' +
          '</div>' +
        '</div>';
    }

    // Featured Front-Page Spread
    const spreadEl = document.getElementById('featured-spread');
    if (spreadEl && liveCases.length) {
      function featureCard(c, isLead) {
        const st = data.stories && data.stories[c.slug];
        const pv = (data.searchIndex && data.searchIndex.previews && data.searchIndex.previews[c.slug]) || null;
        const p0 = (st && st.sections && st.sections[0] && st.sections[0].paragraphs && st.sections[0].paragraphs[0]) || (pv && pv.p0) || '';
        const p1 = (st && st.sections && st.sections[0] && st.sections[0].paragraphs && st.sections[0].paragraphs[1]) || (pv && pv.p1) || '';
        const causeTxt = (st && st.toeTag && st.toeTag.cause) || (pv && pv.cause) || '';
        const falseTxt = (st && st.toeTag && st.toeTag.falseReassurance) || (pv && pv.falseReassurance) || '';
        const ex = (exhibits.stories || {})[c.slug];
        const hasVis = ex && ((ex.clinicalFigures && ex.clinicalFigures.length) || ex.diagramId);
        const leadExcerpt = (isLead && p0)
          ? '<p class="ot-lead-excerpt" style="font-family:var(--font-serif);font-size:1.02rem;line-height:1.65;color:#2C2824;border-left:3px solid var(--crimson);padding-left:14px;margin:0 0 16px;">' + esc(p0) + '</p>' +
            (p1 ? '<p class="ot-lead-excerpt" style="font-family:var(--font-serif);font-size:0.98rem;line-height:1.62;color:var(--ink-soft);margin:0 0 16px;">' + esc(p1) + '</p>' : '')
          : '';
        const leadLedger = (isLead && causeTxt)
          ? '<div class="ot-toetag-grid" style="margin-bottom:16px;">' +
              '<div class="ot-toetag-cell"><strong>Cause</strong><span>' + esc(causeTxt) + '</span></div>' +
              '<div class="ot-toetag-cell"><strong>Fatal False Reassurance</strong><span>' + esc(falseTxt) + '</span></div>' +
            '</div>'
          : '';
        return (
          '<article class="ot-feature-card' + (isLead ? ' lead' : '') + '">' +
            '<div>' +
              '<div class="ot-tag-row">' +
                '<span class="ot-file-no"><span class="ot-rivet"></span>FILE № ' + esc(c.fileNo) + ' · ' + esc(c.ep) + '</span>' +
                '<span class="ot-stamp live">' + (hasVis ? '🔬 VISUAL · ' : 'LIVE · ') + esc(c.verdictBadge) + '</span>' +
              '</div>' +
              '<h3><a href="story.html?case=' + encodeURIComponent(c.slug) + '">' + esc(c.title) + '</a></h3>' +
              '<p class="ot-deck">' + esc(c.subtitle) + '</p>' +
              '<div class="ot-verdict-box">' +
                '<div class="ot-verdict-col"><span class="ot-verdict-lbl">Looks Like</span><span class="ot-verdict-val">' + esc(c.looksLike) + '</span></div>' +
                '<div class="ot-verdict-col danger"><span class="ot-verdict-lbl">Actually Is</span><span class="ot-verdict-val">' + esc(c.actuallyIs) + '</span></div>' +
              '</div>' +
              leadExcerpt +
              leadLedger +
              (isLead ? '<div class="ot-golden-strip"><strong>First 60 Seconds Rule</strong>' + esc(c.goldenRule) + '</div>' : '') +
            '</div>' +
            '<div class="ot-btn-row">' +
              '<a class="ot-btn primary" href="story.html?case=' + encodeURIComponent(c.slug) + '">Read ' + esc(c.readTime) + ' →</a>' +
              '<button type="button" class="ot-btn steel" data-play-slug="' + esc(c.slug) + '">▶ Listen (' + esc(c.duration || 'Audio') + ')</button>' +
            '</div>' +
          '</article>'
        );
      }
      const featuredSlugs = ['chocolate-brown-blood', 'pressure-washer-pinhole', 'fractal-wood-burning'];
      const newestSorted = liveCases.slice().sort(function (a, b) {
        return parseInt(b.fileNo || '0', 10) - parseInt(a.fileNo || '0', 10);
      });
      function renderFeaturedDeck(mode) {
        let show = [];
        if (mode === 'latest') {
          show = newestSorted.slice(0, 3);
        } else if (mode === 'random') {
          const pool = liveCases.slice();
          for (let i = pool.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            const tmp = pool[i]; pool[i] = pool[j]; pool[j] = tmp;
          }
          show = pool.slice(0, 3);
        } else {
          const picked = featuredSlugs
            .map(function (sl) { return liveCases.find(function (c) { return c.slug === sl; }); })
            .filter(Boolean);
          show = picked.length >= 3 ? picked : liveCases.slice(0, 3);
        }
        if (!show.length) return;
        spreadEl.innerHTML =
          featureCard(show[0], true) +
          '<div class="ot-spread-side">' + show.slice(1, 3).map(function (c) { return featureCard(c, false); }).join('') + '</div>';
      }
      renderFeaturedDeck('classic');
      const featTabs = document.getElementById('featured-tabs');
      if (featTabs) {
        featTabs.addEventListener('click', function (e) {
          const btn = e.target.closest('[data-feat-mode]');
          if (!btn) return;
          const mode = btn.getAttribute('data-feat-mode');
          featTabs.querySelectorAll('.ot-deck-tab').forEach(function (t) {
            t.classList.toggle('active', t === btn);
          });
          renderFeaturedDeck(mode);
        });
      }
    }

    // Room Counts, Survived Progress per Room & Interactive House Map
    const roomCounts = {};
    const roomSurvivedCounts = {};
    catalog.cases.forEach(function (c) {
      roomCounts[c.part] = (roomCounts[c.part] || 0) + 1;
      if (survivedSet.has(c.slug)) {
        roomSurvivedCounts[c.part] = (roomSurvivedCounts[c.part] || 0) + 1;
      }
    });

    const mapRoot = document.getElementById('house-map-root');
    function refreshHouseMap(actRoom) {
      if (mapRoot && typeof window.OT_RENDER_HOUSE_MAP === 'function') {
        mapRoot.innerHTML = window.OT_RENDER_HOUSE_MAP(roomCounts, roomSurvivedCounts, actRoom || 'all');
      }
    }
    refreshHouseMap('all');

    // Filter Pills, Starter Packs, Sort Modes, Epidemiology Atlas, and Deep Search
    const pillsEl = document.getElementById('filter-pills');
    const sortPillsEl = document.getElementById('sort-pills');
    const surpriseBtn = document.getElementById('surprise-room-btn');
    const searchEl = document.getElementById('search-input');
    const copySearchBtn = document.getElementById('copy-search-btn');
    const containerEl = document.getElementById('catalog-container');
    const countEl = document.getElementById('catalog-count-label');
    const packsRoot = document.getElementById('starter-packs-root');
    const epiRoot = document.getElementById('by-the-numbers');
    const epiData = data.epidemiology || { meta: {}, domains: [], countries: {}, storyMap: {} };
    const deepIdx = (data.searchIndex && data.searchIndex.search) || {};

    let activeFilter = 'all';
    let activePackId = '';
    let activeEpiDomain = '';
    let activeCountryIso = '';
    let sortMode = 'book';
    let atlasTab = 'domains';
    let domainsExpanded = false;
    let selectedCountryIso = 'USA';

    function fmtPop(n) {
      if (!n && n !== 0) return '—';
      if (n >= 1e9) return (n / 1e9).toFixed(2) + 'B';
      if (n >= 1e6) return (n / 1e6).toFixed(1) + 'M';
      if (n >= 1e3) return Math.round(n / 1e3) + 'K';
      return String(n);
    }

    function renderEpiAtlas() {
      if (!epiRoot || !epiData.domains || !epiData.domains.length) return;
      const countriesObj = epiData.countries || {};
      const wld = countriesObj.WLD || { metrics: {} };
      const cIsoList = Object.keys(countriesObj).filter(function (k) { return k !== 'WLD'; }).sort(function (a, b) {
        return (countriesObj[b].archiveCases || 0) - (countriesObj[a].archiveCases || 0);
      });
      if (!countriesObj[selectedCountryIso]) selectedCountryIso = cIsoList[0] || 'WLD';
      const curC = countriesObj[selectedCountryIso] || wld;
      const cm = curC.metrics || {};
      const wm = wld.metrics || {};
      function mVal(obj, k, suf) {
        return (obj[k] && obj[k].value != null) ? (obj[k].value + (suf || '')) : '—';
      }
      function mYr(obj, k) {
        return (obj[k] && obj[k].year) ? (' (' + obj[k].year + ')') : '';
      }

      let bodyHtml = '';
      if (atlasTab === 'domains') {
        const showAllDoms = domainsExpanded || !!activeEpiDomain;
        const visibleDoms = showAllDoms ? epiData.domains : epiData.domains.slice(0, 6);
        bodyHtml =
          '<div class="ot-epi-domain-grid">' +
            visibleDoms.map(function (d) {
              const isAct = activeEpiDomain === d.id;
              return (
                '<article class="ot-epi-card' + (isAct ? ' active' : '') + '">' +
                  '<div>' +
                    '<div class="ot-epi-card-top">' +
                      '<span>' + esc(d.icon) + ' ' + esc(d.shortTitle || d.title) + '</span>' +
                      '<span class="ot-stamp">' + (d.archiveCases || 0) + ' Cases</span>' +
                    '</div>' +
                    '<div class="ot-epi-big">' + esc(d.headlineNumber) + '</div>' +
                    '<div class="ot-epi-unit">' + esc(d.headlineUnit) + '</div>' +
                    '<p class="ot-epi-skew"><strong>Who gets caught:</strong> ' + esc(d.demographicSkew) + '</p>' +
                  '</div>' +
                  '<div class="ot-epi-card-foot">' +
                    '<a href="' + esc(d.sourceUrl) + '" target="_blank" rel="noopener" title="' + esc(d.sourceCitation) + '">📚 Open-Source Study / Agency ↗</a>' +
                    '<button type="button" class="ot-btn small' + (isAct ? ' primary' : '') + '" data-epi-filter="' + esc(d.id) + '">' + (isAct ? '✓ Filtering (' + d.archiveCases + ') ×' : 'Filter ' + d.archiveCases + ' Cases →') + '</button>' +
                  '</div>' +
                '</article>'
              );
            }).join('') +
          '</div>' +
          (epiData.domains.length > 6 ? (
            '<div style="text-align:center;margin-top:14px;">' +
              '<button type="button" class="ot-btn small" data-toggle-epi-expand="1">' +
                (showAllDoms ? '↑ Show Top 6 Domains Only' : ('↓ Expand All ' + epiData.domains.length + ' Epidemiological Domains')) +
              '</button>' +
            '</div>'
          ) : '');
      } else {
        const topPills = ['WLD'].concat(cIsoList.slice(0, 13));
        bodyHtml =
          '<div class="ot-country-bar">' +
            topPills.map(function (iso) {
              const co = countriesObj[iso];
              if (!co) return '';
              const cnt = co.archiveCases || 0;
              return '<button type="button" class="ot-pill' + (selectedCountryIso === iso ? ' active' : '') + '" data-pick-country="' + esc(iso) + '">' +
                esc(co.flag + ' ' + co.short) + (iso !== 'WLD' && cnt ? ' (' + cnt + ')' : '') + '</button>';
            }).join('') +
            '<select id="epi-country-select" style="padding:6px 10px;border-radius:999px;border:1px solid var(--rule-strong);background:#FFF;font-family:var(--font-mono);font-size:11px;">' +
              '<option value="WLD">🌍 All ' + cIsoList.length + ' Countries + Global Baseline...</option>' +
              cIsoList.map(function (iso) {
                const co = countriesObj[iso];
                return '<option value="' + esc(iso) + '"' + (selectedCountryIso === iso ? ' selected' : '') + '>' + esc(co.flag + ' ' + co.name + ' (' + (co.archiveCases || 0) + ' cases)') + '</option>';
              }).join('') +
            '</select>' +
          '</div>' +
          '<div class="ot-country-panel">' +
            '<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;">' +
              '<div>' +
                '<div style="font-family:var(--font-mono);font-size:10px;color:#FCA5A5;letter-spacing:0.08em;text-transform:uppercase;">WORLD BANK OPEN DATA DEMOGRAPHIC &amp; INJURY PROFILE · ' + esc(curC.region || '') + '</div>' +
                '<h3 style="font-family:var(--font-serif);font-size:1.5rem;margin:3px 0 0;color:#FFF;">' + esc(curC.flag + ' ' + curC.name) + ' <span style="font-family:var(--font-mono);font-size:12px;color:#94A3B8;font-weight:500;">· ' + (curC.archiveCases || 0) + ' Archive Cases</span></h3>' +
              '</div>' +
              '<div class="ot-btn-row">' +
                ((curC.archiveCases || 0) > 0 ? '<button type="button" class="ot-btn primary small" data-country-filter="' + esc(curC.iso3) + '">' + (activeCountryIso === curC.iso3 ? '✓ Showing ' + curC.archiveCases + ' Cases ×' : 'Filter ' + curC.archiveCases + ' Cases From ' + esc(curC.short) + ' →') + '</button>' : '') +
                '<a class="ot-btn small" href="' + esc(curC.wbSourceUrl || 'https://data.worldbank.org/') + '" target="_blank" rel="noopener">World Bank Data ↗</a>' +
              '</div>' +
            '</div>' +
            '<div class="ot-country-metrics">' +
              '<div class="ot-country-metric"><strong>' + (cm.population ? fmtPop(cm.population.value) : '—') + '</strong><span>POPULATION' + mYr(cm, 'population') + '</span><em>World: ' + (wm.population ? fmtPop(wm.population.value) : '8.22B') + '</em></div>' +
              '<div class="ot-country-metric"><strong>' + mVal(cm, 'lifeExpectancy', ' yrs') + '</strong><span>LIFE EXPECTANCY' + mYr(cm, 'lifeExpectancy') + '</span><em>World avg: ' + mVal(wm, 'lifeExpectancy', ' yrs') + '</em></div>' +
              '<div class="ot-country-metric"><strong>' + mVal(cm, 'pctAge65Plus', '%') + '</strong><span>ADULTS AGED ≥65' + mYr(cm, 'pctAge65Plus') + '</span><em>World avg: ' + mVal(wm, 'pctAge65Plus', '%') + ' (Polypharmacy / Falls)</em></div>' +
              '<div class="ot-country-metric"><strong>' + mVal(cm, 'pctRural', '%') + '</strong><span>RURAL POPULATION' + mYr(cm, 'pctRural') + '</span><em>World avg: ' + mVal(wm, 'pctRural', '%') + ' (EMS Distance / Zoonoses)</em></div>' +
              '<div class="ot-country-metric"><strong>' + mVal(cm, 'poisoningDeathsPer100k', '') + '</strong><span>UNINTENTIONAL POISONING / 100K' + mYr(cm, 'poisoningDeathsPer100k') + '</span><em>World avg: ' + mVal(wm, 'poisoningDeathsPer100k', ' / 100k') + '</em></div>' +
              '<div class="ot-country-metric"><strong>' + mVal(cm, 'trafficDeathsPer100k', '') + '</strong><span>ROAD TRAFFIC DEATHS / 100K' + mYr(cm, 'trafficDeathsPer100k') + '</span><em>World avg: ' + mVal(wm, 'trafficDeathsPer100k', ' / 100k') + '</em></div>' +
              '<div class="ot-country-metric"><strong>' + mVal(cm, 'physiciansPer1k', '') + '</strong><span>PHYSICIANS / 1,000 PEOPLE' + mYr(cm, 'physiciansPer1k') + '</span><em>World avg: ' + mVal(wm, 'physiciansPer1k', ' / 1k') + '</em></div>' +
            '</div>' +
            '<div style="font-size:12px;color:#CBD5E1;line-height:1.5;"><strong>Why demographics shape Tuesday emergencies:</strong> Older age structures (≥20% aged 65+, e.g. Japan, Italy, Germany) amplify narrow-index drug interactions, anticoagulated falls, and silent food-bolus choking; higher rurality and lower physician density amplify agricultural toxin, envenomation, and delayed-transfer sepsis lethality.</div>' +
          '</div>';
      }

      epiRoot.innerHTML =
        '<div class="ot-epi-atlas">' +
          '<div class="ot-epi-atlas-head">' +
            '<div>' +
              '<div class="ot-epi-kicker">BY THE NUMBERS · OPEN-SOURCE EPIDEMIOLOGY &amp; COUNTRY DEMOGRAPHICS</div>' +
              '<h2>Real-World Scale Behind the ' + catalog.cases.length + ' Case Files</h2>' +
              '<p class="ot-epi-atlas-sub">Individual case reports show <em>how</em> a trap works; open-source surveillance and country demographics show <em>how often</em> and <em>who</em> gets hit. Sourced from WHO, America’s Poison Centers NPDS, GBD <em>Lancet</em>, <em>NEJM</em>, <em>BMJ Quality &amp; Safety</em>, CARES, ASPCA APCC, and the World Bank Open Data API.</p>' +
            '</div>' +
            '<div class="ot-deck-tabs">' +
              '<button type="button" class="ot-deck-tab' + (atlasTab === 'domains' ? ' active' : '') + '" data-atlas-tab="domains">📊 16 Hazard Domains</button>' +
              '<button type="button" class="ot-deck-tab' + (atlasTab === 'countries' ? ' active' : '') + '" data-atlas-tab="countries">🌍 ' + ((epiData.meta && epiData.meta.namedCountriesRepresented) || 28) + ' Countries &amp; Demographics</button>' +
            '</div>' +
          '</div>' +
          bodyHtml +
        '</div>';

      const selEl = document.getElementById('epi-country-select');
      if (selEl) {
        selEl.onchange = function () {
          selectedCountryIso = selEl.value || 'WLD';
          renderEpiAtlas();
        };
      }
    }

    if (epiRoot) {
      epiRoot.addEventListener('click', function (e) {
        const expBtn = e.target.closest('[data-toggle-epi-expand]');
        if (expBtn) {
          domainsExpanded = !domainsExpanded;
          renderEpiAtlas();
          return;
        }
        const tabBtn = e.target.closest('[data-atlas-tab]');
        if (tabBtn) {
          atlasTab = tabBtn.getAttribute('data-atlas-tab') || 'domains';
          renderEpiAtlas();
          return;
        }
        const pickC = e.target.closest('[data-pick-country]');
        if (pickC) {
          selectedCountryIso = pickC.getAttribute('data-pick-country') || 'WLD';
          renderEpiAtlas();
          return;
        }
        const domBtn = e.target.closest('[data-epi-filter]');
        if (domBtn) {
          const did = domBtn.getAttribute('data-epi-filter');
          activeEpiDomain = (activeEpiDomain === did) ? '' : did;
          activeCountryIso = '';
          activePackId = '';
          activeFilter = 'all';
          renderEpiAtlas();
          renderStarterPacks();
          syncPillHighlight();
          renderGrid();
          if (activeEpiDomain) {
            const catEl = document.getElementById('catalog');
            if (catEl) catEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
          }
          return;
        }
        const coBtn = e.target.closest('[data-country-filter]');
        if (coBtn) {
          const ciso = coBtn.getAttribute('data-country-filter');
          activeCountryIso = (activeCountryIso === ciso) ? '' : ciso;
          activeEpiDomain = '';
          activePackId = '';
          activeFilter = 'all';
          renderEpiAtlas();
          renderStarterPacks();
          syncPillHighlight();
          renderGrid();
          if (activeCountryIso) {
            const catEl = document.getElementById('catalog');
            if (catEl) catEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
          }
        }
      });
    }
    renderEpiAtlas();

    const shortPart = {
      garage: 'Garage & Yard',
      kitchen: 'Kitchen',
      medicine: 'Med Cabinet',
      outdoors: 'Outdoors',
      hospital: 'ER Fakeouts',
      pets: 'Pets'
    };
    const pillDefs = [
      { id: 'all', label: 'All Rooms (' + catalog.cases.length + ')' }
    ].concat(catalog.parts.map(function (p) {
      return { id: p.id, label: (shortPart[p.id] || p.stamp) + ' (' + (roomCounts[p.id] || 0) + ')' };
    }));

    pillsEl.innerHTML = pillDefs.map(function (p) {
      return '<button type="button" class="ot-pill ' + (p.id === 'all' ? 'active' : '') + '" data-filter="' + esc(p.id) + '">' + esc(p.label) + '</button>';
    }).join('');

    function syncPillHighlight() {
      pillsEl.querySelectorAll('.ot-pill').forEach(function (b) {
        b.classList.toggle('active', !activePackId && !activeEpiDomain && !activeCountryIso && b.dataset.filter === activeFilter);
      });
      if (packsRoot) {
        packsRoot.querySelectorAll('.ot-pack-pill').forEach(function (b) {
          b.classList.toggle('active', b.dataset.pack === activePackId);
        });
      }
    }

    function renderStarterPacks() {
      if (!packsRoot || !exhibits.starterPacks || !exhibits.starterPacks.length) return;
      const activePack = exhibits.starterPacks.find(function (p) { return p.id === activePackId; });
      const activeDomObj = activeEpiDomain ? (epiData.domains || []).find(function (d) { return d.id === activeEpiDomain; }) : null;
      const activeCoObj = activeCountryIso ? (epiData.countries || {})[activeCountryIso] : null;
      const anySpecial = !!(activePack || activeDomObj || activeCoObj);
      packsRoot.innerHTML =
        '<div class="ot-packs-wrap">' +
          '<div class="ot-packs-label">' +
            '<span>CURATED STARTER PACKS &amp; DEEP-LINKABLE BUNDLES</span>' +
            (anySpecial ? '<button type="button" class="ot-btn small" id="clear-pack-btn">Show All ' + catalog.cases.length + ' ×</button>' : '<span>Click any pack to filter &amp; copy a direct link</span>') +
          '</div>' +
          '<div class="ot-packs-row">' +
            exhibits.starterPacks.map(function (pk) {
              return '<button type="button" class="ot-pack-pill' + (pk.id === activePackId ? ' active' : '') + '" data-pack="' + esc(pk.id) + '">' + esc(pk.label) + '</button>';
            }).join('') +
          '</div>' +
          (activePack ? (
            '<div class="ot-pack-banner">' +
              '<span><strong>' + esc(activePack.label) + ':</strong> ' + esc(activePack.tagline) + '</span>' +
              '<button type="button" class="ot-btn small" id="copy-pack-link-btn">Copy Direct Pack Link</button>' +
            '</div>'
          ) : '') +
          (activeDomObj ? (
            '<div class="ot-pack-banner">' +
              '<span><strong>' + esc(activeDomObj.icon + ' ' + activeDomObj.title) + ':</strong> ' + esc(activeDomObj.headlineNumber + ' ' + activeDomObj.headlineUnit + ' — ' + activeDomObj.secondaryStat) + '</span>' +
              '<button type="button" class="ot-btn small" id="copy-epi-link-btn">Copy Domain Link</button>' +
            '</div>'
          ) : '') +
          (activeCoObj ? (
            '<div class="ot-pack-banner">' +
              '<span><strong>' + esc(activeCoObj.flag + ' ' + activeCoObj.name) + ':</strong> Showing ' + (activeCoObj.archiveCases || 0) + ' chapters with documented clinical/geographic provenance in ' + esc(activeCoObj.short) + '.</span>' +
              '<button type="button" class="ot-btn small" id="copy-country-link-btn">Copy Country Link</button>' +
            '</div>'
          ) : '') +
        '</div>';

      const clearBtn = document.getElementById('clear-pack-btn');
      if (clearBtn) {
        clearBtn.onclick = function () {
          activePackId = '';
          activeEpiDomain = '';
          activeCountryIso = '';
          activeFilter = 'all';
          renderEpiAtlas();
          renderStarterPacks();
          syncPillHighlight();
          renderGrid();
        };
      }
      const copyPackBtn = document.getElementById('copy-pack-link-btn');
      if (copyPackBtn && activePack) {
        copyPackBtn.onclick = function () {
          const shareUrl = (catalog.meta.readerBaseUrl || (location.origin + location.pathname)) + '?pack=' + encodeURIComponent(activePack.id);
          navigator.clipboard.writeText(shareUrl).then(function () {
            copyPackBtn.textContent = '✓ Link Copied!';
            setTimeout(function () { copyPackBtn.textContent = 'Copy Direct Pack Link'; }, 2000);
          });
        };
      }
      const copyEpiBtn = document.getElementById('copy-epi-link-btn');
      if (copyEpiBtn && activeDomObj) {
        copyEpiBtn.onclick = function () {
          const shareUrl = (catalog.meta.readerBaseUrl || (location.origin + location.pathname)) + '?epi=' + encodeURIComponent(activeDomObj.id);
          navigator.clipboard.writeText(shareUrl).then(function () {
            copyEpiBtn.textContent = '✓ Link Copied!';
            setTimeout(function () { copyEpiBtn.textContent = 'Copy Domain Link'; }, 2000);
          });
        };
      }
      const copyCoBtn = document.getElementById('copy-country-link-btn');
      if (copyCoBtn && activeCoObj) {
        copyCoBtn.onclick = function () {
          const shareUrl = (catalog.meta.readerBaseUrl || (location.origin + location.pathname)) + '?country=' + encodeURIComponent(activeCoObj.iso3);
          navigator.clipboard.writeText(shareUrl).then(function () {
            copyCoBtn.textContent = '✓ Link Copied!';
            setTimeout(function () { copyCoBtn.textContent = 'Copy Country Link'; }, 2000);
          });
        };
      }
    }

    function renderGrid() {
      const qRaw = (searchEl.value || '').trim();
      const q = qRaw.toLowerCase();
      const qTokens = q ? q.split(/\s+/).filter(Boolean) : [];
      if (copySearchBtn) {
        copySearchBtn.style.display = qRaw ? 'inline-flex' : 'none';
      }
      const activePack = activePackId ? (exhibits.starterPacks || []).find(function (p) { return p.id === activePackId; }) : null;
      const packSlugSet = (activePack && activePack.slugs) ? new Set(activePack.slugs) : null;
      const storyMap = epiData.storyMap || {};

      const filtered = catalog.cases.filter(function (c) {
        if (activePack) {
          if (packSlugSet && !packSlugSet.has(c.slug)) return false;
          if (activePack.partFilter && c.part !== activePack.partFilter) return false;
        } else if (activeEpiDomain) {
          if (!storyMap[c.slug] || storyMap[c.slug].domainId !== activeEpiDomain) return false;
        } else if (activeCountryIso) {
          if (!storyMap[c.slug] || storyMap[c.slug].countryIso3 !== activeCountryIso) return false;
        } else if (activeFilter !== 'all' && c.part !== activeFilter) {
          return false;
        }
        if (qTokens.length) {
          const hay = (
            c.fileNo + ' ' + c.title + ' ' + c.subtitle + ' ' + c.abstract + ' ' +
            c.ep + ' ' + c.looksLike + ' ' + c.actuallyIs + ' ' + c.goldenRule + ' ' +
            (deepIdx[c.slug] || '')
          ).toLowerCase();
          for (let ti = 0; ti < qTokens.length; ti++) {
            if (hay.indexOf(qTokens[ti]) === -1) return false;
          }
        }
        return true;
      });

      countEl.textContent = 'Showing ' + filtered.length + ' of ' + catalog.cases.length + ' Case Files' + (sortMode === 'newest' ? ' · Sorted Newest First' : (sortMode === 'unread' ? ' · Unread First' : ''));

      if (!filtered.length) {
        containerEl.innerHTML = '<div style="padding:30px;text-align:center;font-family:var(--font-mono);border:1px dashed var(--rule);">No case files match that query. (Honestly, good for your odds of surviving Tuesday.)</div>';
        return;
      }

      function renderCaseCard(c) {
        const isLive = c.status === 'live';
        const isSurv = survivedSet.has(c.slug);
        const ex = (exhibits.stories || {})[c.slug];
        const hasFig = ex && ex.clinicalFigures && ex.clinicalFigures.length;
        const figTier = hasFig ? (ex.clinicalFigures[0].tier || 'primary') : '';
        const hasDiag = ex && ex.diagramId;
        const figLabel = figTier === 'reference'
          ? '🔬 Reference Exhibit'
          : (figTier === 'hazard' ? '📸 Hazard Photo' : '🩻 Clinical Exhibit');
        const pillCls = figTier === 'reference' ? ' ref' : (figTier === 'hazard' ? ' haz' : '');
        const visTag = (hasFig || hasDiag)
          ? '<span class="ot-exhibit-pill' + pillCls + '">' + (hasFig && hasDiag ? (figTier === 'primary' ? '🔬 Photo + Diagram' : figLabel + ' + Diagram') : (hasFig ? figLabel : '📐 Forensic Diagram')) + '</span>'
          : '';
        return (
          '<article class="ot-card' + (isLive ? ' is-live' : '') + '">' +
            '<div class="ot-tag-row">' +
              '<span class="ot-file-no"><span class="ot-rivet"></span>CASE ' + esc(c.fileNo) + '</span>' +
              '<span class="ot-stamp ' + (isLive ? 'live' : 'dark') + '">' + esc(c.verdictBadge || 'Live Story') + '</span>' +
            '</div>' +
            ((visTag || isSurv) ? '<div style="display:flex;flex-wrap:wrap;gap:5px;margin-top:-2px;">' + visTag + (isSurv ? '<span class="ot-survived-badge">✓ SURVIVED</span>' : '') + '</div>' : '') +
            '<h4><a href="story.html?case=' + encodeURIComponent(c.slug) + '">' + esc(c.title) + '</a></h4>' +
            '<div class="ot-card-mini-verdict">' +
              '<div><strong>Looks like:</strong> ' + esc(c.looksLike) + '</div>' +
              '<div><span class="red">Actually is:</span> ' + esc(c.actuallyIs) + '</div>' +
            '</div>' +
            '<p class="ot-card-abs">' + esc(c.abstract) + '</p>' +
            '<div class="ot-golden-strip" style="margin-bottom:4px;"><strong>60-Second Rule</strong>' + esc(c.goldenRule) + '</div>' +
            '<div class="ot-card-meta">' +
              '<span>' + esc(c.ep) + '</span> · ' +
              '<span>' + esc(c.duration || 'Audio') + '</span> · ' +
              '<span>Avoidability: ' + esc(c.avoidability) + '</span>' +
            '</div>' +
            '<div class="ot-btn-row">' +
              '<a class="ot-btn primary small" href="story.html?case=' + encodeURIComponent(c.slug) + '">Read Story →</a>' +
              '<button type="button" class="ot-btn steel small" data-play-slug="' + esc(c.slug) + '">▶ Audio</button>' +
              (c.transcriptUrl ? '<a class="ot-btn small" href="' + esc(c.transcriptUrl) + '" target="_blank" rel="noopener">Transcript ↗</a>' : '') +
            '</div>' +
          '</article>'
        );
      }

      if (sortMode === 'newest') {
        const chron = filtered.slice().sort(function (a, b) {
          return parseInt(b.fileNo || '0', 10) - parseInt(a.fileNo || '0', 10);
        });
        containerEl.innerHTML =
          '<div class="ot-part-block">' +
            '<div class="ot-part-banner">' +
              '<h3><span class="roman">NEW</span>Latest Forensic Dispatches First</h3>' +
              '<p>Sorted newest-to-oldest by Case File № so returning readers can jump straight into fresh drops.</p>' +
            '</div>' +
            '<div class="ot-grid">' + chron.map(renderCaseCard).join('') + '</div>' +
          '</div>';
        return;
      }

      const htmlParts = [];
      catalog.parts.forEach(function (part) {
        let partCases = filtered.filter(function (c) { return c.part === part.id; });
        if (!partCases.length) return;
        if (sortMode === 'unread') {
          partCases = partCases.slice().sort(function (a, b) {
            const sa = survivedSet.has(a.slug) ? 1 : 0;
            const sb = survivedSet.has(b.slug) ? 1 : 0;
            if (sa !== sb) return sa - sb;
            return parseInt(a.fileNo || '0', 10) - parseInt(b.fileNo || '0', 10);
          });
        }
        htmlParts.push(
          '<div class="ot-part-block">' +
            '<div class="ot-part-banner">' +
              '<h3><span class="roman">' + esc(part.roman) + '</span>' + esc(part.title) + '</h3>' +
              '<p>' + esc(part.tagline) + '</p>' +
            '</div>' +
            '<div class="ot-grid">' + partCases.map(renderCaseCard).join('') + '</div>' +
          '</div>'
        );
      });
      containerEl.innerHTML = htmlParts.join('');
    }

    function activateRoom(roomId, shouldScroll) {
      activePackId = '';
      activeEpiDomain = '';
      activeCountryIso = '';
      activeFilter = roomId || 'all';
      refreshHouseMap(activeFilter);
      renderEpiAtlas();
      renderStarterPacks();
      syncPillHighlight();
      renderGrid();
      if (shouldScroll) {
        const catEl = document.getElementById('catalog');
        if (catEl) catEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }

    // Wire House Map room clicks
    if (mapRoot) {
      mapRoot.addEventListener('click', function (e) {
        const g = e.target.closest('[data-room]');
        if (!g) return;
        activateRoom(g.getAttribute('data-room'), true);
      });
      mapRoot.addEventListener('keydown', function (e) {
        if (e.key !== 'Enter' && e.key !== ' ') return;
        const g = e.target.closest('[data-room]');
        if (!g) return;
        e.preventDefault();
        activateRoom(g.getAttribute('data-room'), true);
      });
    }

    // Wire Starter Packs clicks
    if (packsRoot) {
      packsRoot.addEventListener('click', function (e) {
        const btn = e.target.closest('.ot-pack-pill');
        if (!btn) return;
        const pid = btn.getAttribute('data-pack');
        activePackId = (activePackId === pid) ? '' : pid;
        if (!activePackId) activeFilter = 'all';
        renderStarterPacks();
        syncPillHighlight();
        renderGrid();
      });
    }

    pillsEl.addEventListener('click', function (e) {
      const btn = e.target.closest('.ot-pill');
      if (!btn) return;
      activateRoom(btn.dataset.filter, false);
    });
    if (sortPillsEl) {
      sortPillsEl.addEventListener('click', function (e) {
        const btn = e.target.closest('[data-sort]');
        if (!btn) return;
        sortMode = btn.getAttribute('data-sort') || 'book';
        sortPillsEl.querySelectorAll('.ot-sort-pill').forEach(function (b) {
          b.classList.toggle('active', b === btn);
        });
        renderGrid();
      });
    }
    if (surpriseBtn) {
      surpriseBtn.addEventListener('click', function () {
        const activePack = activePackId ? (exhibits.starterPacks || []).find(function (p) { return p.id === activePackId; }) : null;
        const packSet = (activePack && activePack.slugs && activePack.slugs.length) ? new Set(activePack.slugs) : null;
        let pool = liveCases.filter(function (c) {
          if (activePack) {
            if (packSet && !packSet.has(c.slug)) return false;
            if (activePack.partFilter && c.part !== activePack.partFilter) return false;
          } else if (activeFilter !== 'all' && c.part !== activeFilter) {
            return false;
          }
          return true;
        });
        if (!pool.length) pool = liveCases;
        const unread = pool.filter(function (c) { return !survivedSet.has(c.slug); });
        const targetPool = unread.length ? unread : pool;
        const pick = targetPool[Math.floor(Math.random() * targetPool.length)];
        if (pick) location.href = 'story.html?case=' + encodeURIComponent(pick.slug);
      });
    }
    searchEl.addEventListener('input', function () {
      renderGrid();
      if (history.replaceState) {
        const u = new URL(location.href);
        const val = (searchEl.value || '').trim();
        if (val) u.searchParams.set('q', val);
        else u.searchParams.delete('q');
        history.replaceState(null, '', u.pathname + (u.search ? u.search : '') + u.hash);
      }
    });
    if (copySearchBtn) {
      copySearchBtn.addEventListener('click', function () {
        const val = (searchEl.value || '').trim();
        const shareUrl = (catalog.meta.readerBaseUrl || (location.origin + location.pathname)) + (val ? ('?q=' + encodeURIComponent(val)) : '');
        navigator.clipboard.writeText(shareUrl).then(function () {
          copySearchBtn.textContent = '✓ Search Link Copied!';
          setTimeout(function () { copySearchBtn.textContent = '🔗 Share Search'; }, 2000);
        });
      });
    }

    // Apply URL query deep-links (?pack=..., ?room=..., ?epi=..., ?country=..., ?q=..., ?sort=..., ?exam=1)
    const qParams = new URLSearchParams(location.search);
    if (qParams.get('pack')) {
      activePackId = qParams.get('pack');
    } else if (qParams.get('epi')) {
      activeEpiDomain = qParams.get('epi');
      renderEpiAtlas();
    } else if (qParams.get('country')) {
      activeCountryIso = qParams.get('country').toUpperCase();
      selectedCountryIso = activeCountryIso;
      atlasTab = 'countries';
      renderEpiAtlas();
    } else if (qParams.get('room')) {
      activeFilter = qParams.get('room');
      refreshHouseMap(activeFilter);
    }
    if (qParams.get('q')) {
      searchEl.value = qParams.get('q');
    }
    if (qParams.get('sort') && ['book', 'newest', 'unread'].indexOf(qParams.get('sort')) !== -1) {
      sortMode = qParams.get('sort');
      if (sortPillsEl) {
        sortPillsEl.querySelectorAll('.ot-sort-pill').forEach(function (b) {
          b.classList.toggle('active', b.getAttribute('data-sort') === sortMode);
        });
      }
    }
    renderStarterPacks();
    syncPillHighlight();
    renderGrid();

    if (qParams.get('pack') || qParams.get('room') || qParams.get('epi') || qParams.get('country') || qParams.get('q') || qParams.get('sort')) {
      setTimeout(function () {
        const catEl = document.getElementById('catalog');
        if (catEl) catEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 120);
    }
    if (qParams.get('exam') === '1') {
      setTimeout(function () { exam.open(); }, 180);
    }

    // Fresh Off the Slab — Showcase the 6 Newest Live Forensic Dispatches!
    const watchEl = document.getElementById('watchlist-container');
    if (watchEl && liveCases.length) {
      const latestSix = liveCases.slice().sort(function (a, b) {
        return parseInt(b.fileNo || '0', 10) - parseInt(a.fileNo || '0', 10);
      }).slice(0, 6);
      const watchKicker = document.getElementById('watchlist-kicker');
      if (watchKicker && latestSix.length) {
        watchKicker.textContent = 'Cases #' + latestSix[latestSix.length - 1].fileNo + '–#' + latestSix[0].fileNo + ' · Direct Story & 256 kbps Audio';
      }
      watchEl.innerHTML = latestSix.map(function (c) {
        return (
          '<div class="ot-watch-row">' +
            '<div class="ot-watch-batch">CASE № ' + esc(c.fileNo) + ' · ' + esc(c.ep) + '<br /><span style="color:var(--ink-muted);font-weight:500;">' + esc(shortPart[c.part] || c.part) + '</span></div>' +
            '<div><strong><a href="story.html?case=' + encodeURIComponent(c.slug) + '" style="color:inherit;text-decoration:none;">' + esc(c.title) + '</a></strong> — ' + esc(c.subtitle) +
              '<div style="font-family:var(--font-mono);font-size:10.5px;color:var(--crimson);margin-top:3px;">60s Rule: ' + esc(c.goldenRule) + '</div>' +
            '</div>' +
            '<div style="display:flex;gap:6px;flex-wrap:wrap;"><a class="ot-btn primary small" href="story.html?case=' + encodeURIComponent(c.slug) + '">Read →</a><button type="button" class="ot-btn steel small" data-play-slug="' + esc(c.slug) + '">▶ Audio</button></div>' +
          '</div>'
        );
      }).join('');
    }

    // Play audio clicks (delegated)
    document.body.addEventListener('click', function (e) {
      const btn = e.target.closest('[data-play-slug]');
      if (!btn) return;
      const slug = btn.dataset.playSlug;
      const found = catalog.cases.find(function (c) { return c.slug === slug; });
      if (found) player.playCase(found);
    });
  }

  /* ========================================================================
     STORY READER PAGE RENDERER (TRACKS 1–4 INTEGRATED)
     ======================================================================== */
  function renderStory(data, player) {
    const params = new URLSearchParams(location.search);
    const reqSlug = params.get('case') || 'fractal-wood-burning';
    const story = data.stories[reqSlug] || data.stories['fractal-wood-burning'];
    const catCase = data.catalog.cases.find(function (c) { return c.slug === story.slug; }) || data.catalog.cases[0];
    const ex = ((data.exhibits && data.exhibits.stories) || {})[story.slug] || {};
    const survivedSet = getSurvivedSet();
    const isSurvived = survivedSet.has(story.slug);

    document.title = story.title + ' — How Not to Die on an Ordinary Tuesday';
    const metaDescEl = document.querySelector('meta[name="description"]');
    if (metaDescEl && story.deck) metaDescEl.setAttribute('content', story.deck);

    const topAllLink = document.getElementById('story-top-all-link');
    if (topAllLink) topAllLink.textContent = '← All ' + data.catalog.cases.length + ' Case Files';

    // Track 2: Bespoke Forensic SVG Diagram (20 hand-crafted signature infographics + dynamic blueprint for all remaining stories!)
    let diagObj = null;
    if (window.OT_DIAGRAMS && (window.OT_DIAGRAMS[ex.diagramId] || window.OT_DIAGRAMS[story.slug])) {
      diagObj = window.OT_DIAGRAMS[ex.diagramId] || window.OT_DIAGRAMS[story.slug];
    } else if (typeof window.OT_RENDER_CASE_BLUEPRINT === 'function') {
      diagObj = window.OT_RENDER_CASE_BLUEPRINT(story, catCase);
    }
    const diagramHtml = diagObj ? (
      '<figure class="ot-diagram-card">' +
        '<div class="ot-diagram-badge">' + esc(diagObj.badge) + '</div>' +
        '<h3>' + esc(diagObj.title) + '</h3>' +
        '<div class="ot-diagram-svg-wrap">' + (diagObj.html || diagObj.svg) + '</div>' +
        '<figcaption class="ot-diagram-cap">' + esc(diagObj.caption) + '</figcaption>' +
      '</figure>'
    ) : '';

    // Track 1: Verified Commercial-Safe Exhibits HTML (Tier 1 Primary / Tier 2 Peer-Reviewed Reference / Tier 3 Hazard Field Photo)
    const exhibitsHtml = (ex.clinicalFigures && ex.clinicalFigures.length) ? (
      '<div class="ot-exhibits-stack">' +
        ex.clinicalFigures.map(function (fig, fi) {
          const blur = !!fig.blurredByDefault;
          const tier = fig.tier || 'primary';
          const headText = tier === 'reference'
            ? esc(fig.exhibitCode || ('REFERENCE EXHIBIT ' + (fi + 1))) + ' · PEER-REVIEWED REFERENCE CASE'
            : (tier === 'hazard'
              ? 'HAZARD REFERENCE · VERIFIED FIELD PHOTO'
              : esc(fig.exhibitCode || ('EXHIBIT ' + (fi + 1))) + ' · PRIMARY PEER-REVIEWED EVIDENCE');
          const disclosureHtml = tier === 'reference'
            ? '<div class="ot-exhibit-disclosure"><strong>ILLUSTRATIVE REFERENCE EXHIBIT:</strong> Verified CC BY diagnostic imaging from a separate peer-reviewed publication showing the same clinical mechanism (not the index patient).</div>'
            : (tier === 'hazard'
              ? '<div class="ot-exhibit-disclosure"><strong>VERIFIED HAZARD REFERENCE PHOTO:</strong> Commercial-cleared Public Domain / CC BY photograph of the organism or physical hazard discussed (illustrative; not the index scene).</div>'
              : '');
          const srcLabel = tier === 'hazard'
            ? 'Verify Photo &amp; License Source ↗'
            : (tier === 'reference'
              ? 'Open Reference Article on PMC ↗'
              : ((fig.sourceUrl || '').indexOf('pmc.ncbi') !== -1 ? 'Open Primary Article on PMC ↗' : 'Open Primary Source ↗'));
          return (
            '<figure class="ot-exhibit-card tier-' + esc(tier) + '" data-exhibit-idx="' + fi + '">' +
              '<div class="ot-exhibit-head">' +
                '<span>' + headText + '</span>' +
                '<span class="ot-exhibit-head-right">' +
                  '<button type="button" class="ot-zoom-btn ot-no-print" data-zoom-btn="' + fi + '" title="Inspect full-resolution exhibit">🔍 Zoom</button>' +
                  '<a class="ot-lic-pill" href="' + esc(fig.licenseUrl || '#') + '" target="_blank" rel="noopener">✓ ' + esc(fig.license || 'CC BY') + '</a>' +
                '</span>' +
              '</div>' +
              '<div class="ot-exhibit-media">' +
                '<img src="' + esc(fig.src) + '" alt="' + esc(fig.caption) + '" loading="lazy" class="' + (blur ? 'is-blurred' : '') + '" />' +
                (blur ? (
                  '<div class="ot-unseal-overlay">' +
                    '<button type="button" class="ot-unseal-stamp" data-unseal-btn>[ UNSEAL CLINICAL EXHIBIT ]</button>' +
                    '<div class="ot-unseal-note">' + esc(fig.spoilerNote || 'Contains real medical photography from a peer-reviewed journal report.') + '</div>' +
                  '</div>' +
                  '<button type="button" class="ot-reseal-btn" data-reseal-btn style="display:none;">Re-Seal</button>'
                ) : '') +
              '</div>' +
              '<figcaption class="ot-exhibit-foot">' +
                disclosureHtml +
                '<p class="ot-exhibit-caption">' + esc(fig.caption) + '</p>' +
                '<div class="ot-exhibit-cite">' +
                  '<span>' + esc(fig.citation) + '</span>' +
                  '<a href="' + esc(fig.sourceUrl) + '" target="_blank" rel="noopener">' + srcLabel + '</a>' +
                '</div>' +
              '</figcaption>' +
            '</figure>'
          );
        }).join('') +
      '</div>'
    ) : '';

    // Track 1 (Copyright Firewall): External NC-ND / Restricted Figure Link-Outs
    const extFigHtml = (ex.externalFigureLinks && ex.externalFigureLinks.length) ? (
      '<section class="ot-ext-fig-bar ot-no-print">' +
        '<div class="ot-ext-fig-kicker">EXTERNAL CLINICAL EVIDENCE LOCKER · NON-COMMERCIAL JOURNAL FIGURES (LINK-OUT ONLY)</div>' +
        '<div class="ot-ext-fig-links">' +
          ex.externalFigureLinks.map(function (lf) {
            return '<a href="' + esc(lf.url) + '" target="_blank" rel="noopener"><span>🩻 ' + esc(lf.label) + '</span><span>↗</span></a>';
          }).join('') +
        '</div>' +
      '</section>'
    ) : '';

    // Track 3: Per-Story 1-Question "Before You Peek" Gut-Check Quiz
    const quizHtml = ex.quiz ? (
      '<section class="ot-quiz-box ot-no-print" id="story-quiz">' +
        '<div class="ot-quiz-kicker">BEFORE YOU PEEK · 60-SECOND GUT CHECK</div>' +
        '<div class="ot-quiz-prompt">' + esc(ex.quiz.prompt) + '</div>' +
        '<div class="ot-quiz-opts">' +
          ex.quiz.options.map(function (op, oi) {
            return '<button type="button" class="ot-quiz-opt" data-sq-opt="' + oi + '">' + esc(op.label) + '</button>';
          }).join('') +
        '</div>' +
        '<div class="ot-quiz-feedback" id="story-quiz-fb"></div>' +
      '</section>'
    ) : '';

    // Interleave Diagram after section 0 and Clinical Exhibits after section 1 for editorial magazine pacing!
    const proseSectionsHtml = story.sections.map(function (sec, idx) {
      let block =
        '<section class="ot-prose-section">' +
          (sec.kicker ? '<div class="ot-prose-kicker">' + esc(sec.kicker) + '</div>' : '') +
          '<h2>' + esc(sec.heading) + '</h2>' +
          (sec.paragraphs ? sec.paragraphs.map(function (p) { return '<p>' + esc(p) + '</p>'; }).join('') : '') +
          (sec.bullets ? '<ul class="ot-redflag-list">' + sec.bullets.map(function (b) { return '<li>' + esc(b) + '</li>'; }).join('') + '</ul>' : '') +
        '</section>';
      if (idx === 0 && diagramHtml) block += diagramHtml;
      if (idx === 1 && exhibitsHtml) block += exhibitsHtml;
      return block;
    }).join('');
    // Fallback if a story has fewer than 2 sections
    const trailingExhibits = (story.sections.length < 2 && exhibitsHtml) ? exhibitsHtml : '';

    const root = document.getElementById('story-root');
    const catIdx = data.catalog.cases.findIndex(function (c) { return c.slug === story.slug; });
    const prevCase = catIdx > 0 ? data.catalog.cases[catIdx - 1] : null;
    const nextCase = (catIdx >= 0 && catIdx < data.catalog.cases.length - 1) ? data.catalog.cases[catIdx + 1] : null;
    const seqNavHtml =
      '<nav class="ot-no-print" style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px;margin:28px 0 8px;padding-top:18px;border-top:1px solid var(--rule);">' +
        (prevCase && data.stories[prevCase.slug]
          ? '<a class="ot-btn" href="story.html?case=' + encodeURIComponent(prevCase.slug) + '">← Case ' + esc(prevCase.fileNo) + ': ' + esc(prevCase.title) + '</a>'
          : '<span></span>') +
        (nextCase && data.stories[nextCase.slug]
          ? '<a class="ot-btn primary" href="story.html?case=' + encodeURIComponent(nextCase.slug) + '">Next: Case ' + esc(nextCase.fileNo) + ': ' + esc(nextCase.title) + ' →</a>'
          : '') +
      '</nav>';

    const relatedHtml = (story.relatedSlugs || []).map(function (rslug) {
      const rc = data.catalog.cases.find(function (c) { return c.slug === rslug; });
      if (!rc) return '';
      return (
        '<article class="ot-card is-live">' +
          '<div class="ot-tag-row">' +
            '<span class="ot-file-no"><span class="ot-rivet"></span>CASE ' + esc(rc.fileNo) + '</span>' +
            '<span class="ot-stamp live">' + esc(rc.verdictBadge || 'Live Story') + '</span>' +
          '</div>' +
          '<h4><a href="story.html?case=' + encodeURIComponent(rc.slug) + '">' + esc(rc.title) + '</a></h4>' +
          '<p class="ot-card-abs">' + esc(rc.subtitle) + '</p>' +
          '<div class="ot-btn-row"><a class="ot-btn primary small" href="story.html?case=' + encodeURIComponent(rc.slug) + '">Read Story →</a></div>' +
        '</article>'
      );
    }).join('');

    root.innerHTML =
      '<div class="ot-back-bar">' +
        '<a href="index.html">← Back to The Morgue Gazette (' + data.catalog.cases.length + ' Case Files)</a>' +
        '<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">' +
          '<button type="button" class="ot-btn small ot-no-print" id="share-story-btn">🔗 Share Case</button>' +
          '<button type="button" class="ot-survive-toggle' + (isSurvived ? ' done' : '') + '" id="survive-toggle-btn">' + (isSurvived ? '✓ SURVIVED TUESDAY' : '○ Mark Case Survived') + '</button>' +
          '<span>FILE № ' + esc(story.fileNo) + ' · ' + esc(story.readTime) + '</span>' +
        '</div>' +
      '</div>' +

      '<header class="ot-article-header">' +
        '<div class="ot-article-kicker">' +
          '<span>' + esc(story.partLabel) + '</span>' +
          '<span class="ot-stamp live">AVOIDABILITY: ' + esc(story.toeTag.avoidability) + '</span>' +
        '</div>' +
        '<h1>' + esc(story.title) + '</h1>' +
        '<p class="ot-article-deck">' + esc(story.deck) + '</p>' +
        '<div class="ot-article-byline">' + esc(story.byline) + '</div>' +
      '</header>' +

      '<section class="ot-inline-audio ot-no-print">' +
        '<div class="ot-inline-audio-top">' +
          '<div>' +
            '<div class="ot-inline-audio-label">Companion Deep Dive Podcast Audio</div>' +
            '<div class="ot-inline-audio-title">' + esc(catCase.ep) + ': ' + esc(catCase.episodeTitle || catCase.title) + '</div>' +
            '<div class="ot-inline-audio-meta">' + esc(catCase.duration) + ' · ' + (catCase.spokenWords ? catCase.spokenWords.toLocaleString() + ' spoken words' : '') + ' · 1.0×–2.0× Speed + Auto-Resume</div>' +
          '</div>' +
          '<div class="ot-btn-row">' +
            '<button type="button" class="ot-btn primary" id="story-play-audio">▶ Play Episode Audio</button>' +
            (catCase.transcriptUrl ? '<a class="ot-btn" href="' + esc(catCase.transcriptUrl) + '" target="_blank" rel="noopener">Full Transcript ↗</a>' : '') +
            '<a class="ot-btn" href="' + esc(
              (data.catalog.meta.transcriptStudioUrl || 'https://yorekms.github.io/deep-dive-podcasts/resonance').replace(/\/+$/, '') +
              '/?view=listen' + (catCase.audioDriveId ? '&driveId=' + encodeURIComponent(catCase.audioDriveId) : '') +
              '&hub=forensic-medicine&title=' + encodeURIComponent(catCase.episodeTitle || catCase.title || '') + '&autoplay=1'
            ) + '" target="_blank" rel="noopener" title="Open this episode in the Deep Dive Pocket App (Resonance) with offline downloads &amp; synced transcripts">Pocket App ↗</a>' +
          '</div>' +
        '</div>' +
      '</section>' +

      '<div class="ot-verdict-box">' +
        '<div class="ot-verdict-col"><span class="ot-verdict-lbl">Looks Like on Tuesday</span><span class="ot-verdict-val">' + esc(story.looksLike) + '</span></div>' +
        '<div class="ot-verdict-col danger"><span class="ot-verdict-lbl">Actually Is Under the Microscope</span><span class="ot-verdict-val">' + esc(story.actuallyIs) + '</span></div>' +
      '</div>' +

      '<div class="ot-toetag-grid">' +
        '<div class="ot-toetag-cell"><strong>Cause</strong><span>' + esc(story.toeTag.cause) + '</span></div>' +
        '<div class="ot-toetag-cell"><strong>Mechanism</strong><span>' + esc(story.toeTag.mechanism) + '</span></div>' +
        '<div class="ot-toetag-cell"><strong>Manner / Outcome</strong><span>' + esc(story.toeTag.manner) + '</span></div>' +
        '<div class="ot-toetag-cell"><strong>Fatal False Reassurance</strong><span>' + esc(story.toeTag.falseReassurance) + '</span></div>' +
      '</div>' +

      '<article class="ot-prose">' + proseSectionsHtml + trailingExhibits + '</article>' +

      quizHtml +

      '<section class="ot-survival-card" id="survival-card">' +
        '<div class="ot-scissor-line">' +
          '<span>✂ TEAR ALONG DOTTED LINE — OR DOWNLOAD AS PNG CARD</span>' +
          '<span>FILE № ' + esc(story.fileNo) + '</span>' +
        '</div>' +
        '<h3>' + esc(story.survivalCard.headline) + '</h3>' +
        '<p class="ot-survival-sub">' + esc(story.survivalCard.subhead) + '</p>' +
        '<div class="ot-survival-steps">' +
          story.survivalCard.steps.map(function (st, idx) {
            return (
              '<div class="ot-step">' +
                '<div class="ot-step-num">STEP 0' + (idx + 1) + '</div>' +
                '<div class="ot-step-action">' + esc(st.action) + '</div>' +
                '<div class="ot-step-detail">' + esc(st.detail) + '</div>' +
              '</div>'
            );
          }).join('') +
        '</div>' +
        '<div class="ot-btn-row ot-no-print">' +
          '<button type="button" class="ot-btn primary" id="png-card-btn">⬇ Download PNG Card</button>' +
          '<button type="button" class="ot-btn" id="copy-card-btn">Copy Survival Checklist</button>' +
          '<button type="button" class="ot-btn" id="print-card-btn">Print / Save PDF</button>' +
        '</div>' +
      '</section>' +

      (function () {
        const epi = data.epidemiology || {};
        const sm = (epi.storyMap || {})[story.slug];
        if (!sm) return '';
        const dom = (epi.domains || []).find(function (d) { return d.id === sm.domainId; });
        const co = (epi.countries || {})[sm.countryIso3] || (epi.countries || {}).WLD;
        const wld = (epi.countries || {}).WLD || { metrics: {} };
        if (!dom) return '';
        const cm = (co && co.metrics) || {};
        const wm = wld.metrics || {};
        function fmtP(n) {
          if (!n) return '';
          if (n >= 1e9) return (n / 1e9).toFixed(2) + 'B';
          if (n >= 1e6) return (n / 1e6).toFixed(1) + 'M';
          return Math.round(n / 1e3) + 'K';
        }
        const demBits = [];
        if (cm.population) demBits.push('Pop. ' + fmtP(cm.population.value) + ' (' + cm.population.year + ')');
        if (cm.lifeExpectancy) demBits.push('Life expectancy ' + cm.lifeExpectancy.value + ' yrs');
        if (cm.pctAge65Plus) demBits.push('Age ≥65: ' + cm.pctAge65Plus.value + '%' + (wm.pctAge65Plus && co.iso3 !== 'WLD' ? ' (World ' + wm.pctAge65Plus.value + '%)' : ''));
        if (cm.pctRural) demBits.push('Rural: ' + cm.pctRural.value + '%');
        if (cm.poisoningDeathsPer100k) demBits.push('Unintentional poisoning: ' + cm.poisoningDeathsPer100k.value + ' / 100k');
        if (cm.physiciansPer1k) demBits.push('Physicians: ' + cm.physiciansPer1k.value + ' / 1k');
        const hasChEpi = !!(sm.hazardLabel && sm.headlineStat && sm.summary);
        const primaryCite = hasChEpi ? (sm.sourceCitation || dom.sourceCitation) : dom.sourceCitation;
        const primaryUrl = hasChEpi ? (sm.sourceUrl || dom.sourceUrl) : dom.sourceUrl;
        return (
          '<section class="ot-story-epi-box">' +
            '<div class="ot-epi-kicker">📊 POPULATION SCALE &amp; DEMOGRAPHIC REALITY CHECK · ' + esc(hasChEpi ? sm.hazardLabel : dom.shortTitle.toUpperCase()) + '</div>' +
            '<h3 style="font-family:var(--font-serif);font-size:1.25rem;margin:2px 0 6px;">' + esc(dom.icon + ' ' + (hasChEpi ? sm.headlineStat : dom.title)) + '</h3>' +
            '<div class="ot-story-epi-grid">' +
              (hasChEpi ? (
                '<div class="ot-story-epi-cell">' +
                  '<strong>Hazard-Specific Surveillance (' + esc(sm.hazardLabel) + ')</strong>' +
                  '<div class="big-stat" style="font-size:1.18rem;line-height:1.25;">' + esc(sm.headlineStat) + '</div>' +
                  '<p>' + esc(sm.summary) + '</p>' +
                '</div>' +
                '<div class="ot-story-epi-cell">' +
                  '<strong>Broader Domain Baseline · ' + esc(dom.shortTitle) + '</strong>' +
                  '<p style="margin-top:0;"><strong>' + esc(dom.headlineNumber + ' ' + dom.headlineUnit) + '</strong> — ' + esc(dom.secondaryStat) + '</p>' +
                '</div>'
              ) : (
                '<div class="ot-story-epi-cell">' +
                  '<strong>Open-Source Surveillance Benchmark</strong>' +
                  '<div class="big-stat">' + esc(dom.headlineNumber) + '</div>' +
                  '<p><strong>' + esc(dom.headlineUnit) + '</strong> — ' + esc(dom.secondaryStat) + '</p>' +
                '</div>' +
                '<div class="ot-story-epi-cell">' +
                  '<strong>Demographic Risk Skew</strong>' +
                  '<p style="margin-top:0;">' + esc(dom.demographicSkew) + '</p>' +
                '</div>'
              )) +
              (co ? (
                '<div class="ot-story-epi-cell">' +
                  '<strong>' + (co.iso3 === 'WLD' ? 'Global Demographic Baseline (World Bank)' : 'Case Country Demographics · ' + esc(co.flag + ' ' + co.name)) + '</strong>' +
                  '<p style="margin-top:0;">' + esc(demBits.join(' · ')) + '</p>' +
                '</div>'
              ) : '') +
            '</div>' +
            '<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;font-family:var(--font-mono);font-size:11px;color:var(--ink-muted);padding-top:6px;border-top:1px dashed var(--rule);">' +
              '<span>Source: ' + esc(primaryCite) + '</span>' +
              '<div style="display:flex;flex-wrap:wrap;gap:8px;">' +
                '<a href="' + esc(primaryUrl) + '" target="_blank" rel="noopener" style="color:var(--crimson);font-weight:700;text-decoration:none;">Verify Primary Data ↗</a>' +
                '<a href="index.html?epi=' + encodeURIComponent(dom.id) + '" style="color:var(--ink);font-weight:700;text-decoration:none;">Browse All ' + (dom.archiveCases || '') + ' Domain Cases →</a>' +
              '</div>' +
            '</div>' +
          '</section>'
        );
      })() +

      '<section class="ot-ledger-box">' +
        '<h3>The Autopsy &amp; Clinical Proof Ledger (Verbatim Facts Only)</h3>' +
        '<table class="ot-ledger-table"><tbody>' +
          story.ledger.map(function (row) {
            return '<tr><td>' + esc(row.label) + '</td><td>' + esc(row.value) + '</td></tr>';
          }).join('') +
        '</tbody></table>' +
      '</section>' +

      extFigHtml +

      '<section class="ot-sources-box" id="sources">' +
        '<h3>Primary Peer-Reviewed Sources, Official Guidance &amp; Audio Links</h3>' +
        '<div class="ot-source-list">' +
          story.sources.map(function (s) {
            return (
              '<a class="ot-source-item" href="' + esc(s.url) + '" target="_blank" rel="noopener">' +
                '<span class="ot-source-type">' + esc(s.type) + '</span>' +
                '<span class="ot-source-label">' + esc(s.label) + '</span>' +
                '<span style="font-family:var(--font-mono);font-size:12px;">↗</span>' +
              '</a>'
            );
          }).join('') +
        '</div>' +
      '</section>' +

      seqNavHtml +

      (function () {
        const printEds = (data.catalog.meta && data.catalog.meta.printEditions) || [];
        const partToVol = { garage: 'vol1', kitchen: 'vol1', medicine: 'vol2', outdoors: 'vol2', hospital: 'vol3', pets: 'vol4' };
        const volId = partToVol[catCase.part] || 'flagship';
        const volEd = printEds.find(function (e) { return e.id === volId; }) || printEds[0];
        const flagEd = printEds.find(function (e) { return e.id === 'flagship'; });
        if (!volEd) return '';
        const vPrice = '$' + Number(volEd.suggestedRetailUsd || 29.95).toFixed(2);
        const primaryBtn = volEd.amazonUrl
          ? '<a class="ot-btn primary small" href="' + esc(volEd.amazonUrl) + '" target="_blank" rel="noopener">📕 Buy ' + esc(volEd.id.toUpperCase()) + ' on Amazon (' + vPrice + ') ↗</a>'
          : '<button type="button" class="ot-btn primary small" data-order-edition="' + esc(volEd.id) + '">📕 Order Full-Color Print (' + vPrice + ')</button>';
        return (
          '<section class="ot-story-book-banner ot-no-print">' +
            '<img src="' + esc(volEd.coverThumb) + '" alt="' + esc(volEd.fullTitle) + '" loading="lazy" data-order-edition="' + esc(volEd.id) + '" style="cursor:pointer;" />' +
            '<div>' +
              '<div style="font-family:var(--font-mono);font-size:10px;font-weight:700;color:#FCA5A5;letter-spacing:0.08em;text-transform:uppercase;">OWN THIS CHAPTER IN 6" × 9" FULL-COLOR PRINT · ' + esc(volEd.volumeLabel) + '</div>' +
              '<h3 style="font-family:var(--font-serif);font-size:1.22rem;margin:3px 0 5px;color:#FFF;">' + esc(volEd.volumeTitle) + ' <span style="font-family:var(--font-mono);font-size:11px;color:#94A3B8;font-weight:500;">(' + volEd.chapterCount + ' Cases · ' + volEd.pageCount + ' pp)</span></h3>' +
              '<p style="margin:0 0 10px;font-size:12.6px;color:#CBD5E1;line-height:1.45;">Typeset with full-color clinical/hazard exhibits, vector mechanism blueprints, and tear-out First 60 Seconds cards—or grab the single-volume 54-Case Flagship Edition.</p>' +
              '<div class="ot-btn-row">' +
                primaryBtn +
                (flagEd && flagEd.id !== volEd.id ? '<button type="button" class="ot-btn small" data-order-edition="flagship">★ 54-Case Flagship ($' + Number(flagEd.suggestedRetailUsd || 27.95).toFixed(2) + ')</button>' : '') +
                '<a class="ot-btn small" href="' + esc(volEd.releaseInteriorUrl) + '" target="_blank" rel="noopener">⬇ Free Volume PDF ↗</a>' +
                '<a class="ot-btn small" href="index.html#book-editions">All 5 Print Editions →</a>' +
              '</div>' +
            '</div>' +
          '</section>'
        );
      })() +

      (relatedHtml ? (
        '<section class="ot-no-print" style="margin-top:26px;">' +
          '<div class="ot-section-head"><h2>More From This Room</h2><span class="ot-section-kicker">Continue Reading</span></div>' +
          '<div class="ot-related-grid">' + relatedHtml + '</div>' +
        '</section>'
      ) : '');

    // Wire Unseal / Re-Seal Clinical Exhibit Blur Shields + Darkroom Full-Res Lightbox
    function openExhibitLightbox(fig) {
      let lb = document.getElementById('ot-lightbox');
      if (!lb) {
        lb = document.createElement('div');
        lb.id = 'ot-lightbox';
        lb.className = 'ot-lightbox ot-no-print';
        lb.setAttribute('role', 'dialog');
        lb.setAttribute('aria-modal', 'true');
        lb.innerHTML =
          '<div class="ot-lightbox-inner">' +
            '<div class="ot-lightbox-top"><span id="ot-lb-code"></span><button type="button" class="ot-zoom-btn" id="ot-lb-close">Close × (Esc)</button></div>' +
            '<div class="ot-lightbox-body"><img id="ot-lb-img" src="" alt="" /></div>' +
            '<div class="ot-lightbox-foot"><div id="ot-lb-cap"></div><div class="ot-lightbox-cite"><span id="ot-lb-cite"></span><a id="ot-lb-src" href="#" target="_blank" rel="noopener">Open Primary Article on PMC ↗</a></div></div>' +
          '</div>';
        document.body.appendChild(lb);
        lb.addEventListener('click', function (ev) { if (ev.target === lb) lb.classList.remove('open'); });
        document.getElementById('ot-lb-close').addEventListener('click', function () { lb.classList.remove('open'); });
        document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape') lb.classList.remove('open'); });
      }
      document.getElementById('ot-lb-code').textContent = (fig.exhibitCode || 'CLINICAL EXHIBIT') + ' · ' + (fig.license || 'CC BY');
      const lbImg = document.getElementById('ot-lb-img');
      lbImg.src = fig.src;
      lbImg.alt = fig.caption || '';
      document.getElementById('ot-lb-cap').textContent = fig.caption || '';
      document.getElementById('ot-lb-cite').textContent = fig.citation || '';
      const lbSrc = document.getElementById('ot-lb-src');
      lbSrc.href = fig.sourceUrl || '#';
      const lbTier = fig.tier || 'primary';
      lbSrc.textContent = lbTier === 'hazard'
        ? 'Verify Photo & License Source ↗'
        : (lbTier === 'reference' ? 'Open Reference Article on PMC ↗' : 'Open Primary Source ↗');
      lb.classList.add('open');
    }

    root.querySelectorAll('.ot-exhibit-card').forEach(function (card) {
      const idx = parseInt(card.getAttribute('data-exhibit-idx'), 10);
      const figObj = (ex.clinicalFigures || [])[idx];
      const img = card.querySelector('img');
      const overlay = card.querySelector('.ot-unseal-overlay');
      const unsealBtn = card.querySelector('[data-unseal-btn]');
      const resealBtn = card.querySelector('[data-reseal-btn]');
      const zoomBtn = card.querySelector('[data-zoom-btn]');
      if (unsealBtn && img && overlay) {
        unsealBtn.addEventListener('click', function () {
          img.classList.remove('is-blurred');
          overlay.style.display = 'none';
          if (resealBtn) resealBtn.style.display = 'inline-block';
        });
      }
      if (resealBtn && img && overlay) {
        resealBtn.addEventListener('click', function () {
          img.classList.add('is-blurred');
          overlay.style.display = 'flex';
          resealBtn.style.display = 'none';
        });
      }
      if (img && figObj) {
        img.addEventListener('click', function () {
          if (!img.classList.contains('is-blurred')) openExhibitLightbox(figObj);
        });
      }
      if (zoomBtn && figObj) {
        zoomBtn.addEventListener('click', function () {
          if (img && img.classList.contains('is-blurred')) {
            img.classList.remove('is-blurred');
            if (overlay) overlay.style.display = 'none';
            if (resealBtn) resealBtn.style.display = 'inline-block';
          }
          openExhibitLightbox(figObj);
        });
      }
    });

    // Wire Per-Story Gut-Check Quiz + Post-Quiz Next-Read Hook
    if (ex.quiz) {
      let sqDone = false;
      root.querySelectorAll('[data-sq-opt]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          if (sqDone) return;
          sqDone = true;
          const pick = parseInt(btn.getAttribute('data-sq-opt'), 10);
          const chosen = ex.quiz.options[pick];
          root.querySelectorAll('[data-sq-opt]').forEach(function (b, bi) {
            b.disabled = true;
            if (ex.quiz.options[bi].correct) b.classList.add('correct');
            else if (bi === pick) b.classList.add('wrong');
          });
          const fb = document.getElementById('story-quiz-fb');
          if (fb) {
            fb.className = 'ot-quiz-feedback show ' + (chosen.correct ? 'ok' : 'bad');
            fb.innerHTML =
              '<div>' + (chosen.correct ? '✓ ' : '✕ ') + esc(chosen.feedback) + '</div>' +
              '<div class="ot-btn-row" style="margin-top:10px;">' +
                '<button type="button" class="ot-btn primary small" id="sq-mark-surv">' + (getSurvivedSet().has(story.slug) ? '✓ Marked Survived' : '✓ Stamp Case Survived') + '</button>' +
                '<button type="button" class="ot-btn small" id="sq-share-btn">📋 Share Case Challenge</button>' +
                '<button type="button" class="ot-btn small" id="sq-rand-next">🎲 Random Unread Case →</button>' +
              '</div>';
            const msBtn = document.getElementById('sq-mark-surv');
            if (msBtn) {
              msBtn.onclick = function () {
                const set = getSurvivedSet();
                set.add(story.slug);
                saveSurvivedSet(set);
                msBtn.textContent = '✓ Marked Survived (' + set.size + ' total)';
                const topSurv = document.getElementById('survive-toggle-btn');
                if (topSurv) {
                  topSurv.classList.add('done');
                  topSurv.textContent = '✓ SURVIVED TUESDAY';
                }
              };
            }
            const shBtn = document.getElementById('sq-share-btn');
            if (shBtn) {
              shBtn.onclick = function () {
                const url = (data.catalog.meta.readerBaseUrl || 'https://yorekms.github.io/my-ordinary-tuesday/') + 'story.html?case=' + encodeURIComponent(story.slug);
                const txt = '🩺 Ordinary Tuesday — Case № ' + story.fileNo + ': "' + story.title + '"\n' +
                  (chosen.correct ? '🟩 Nailed the 60-Second Gut Check!' : '🟥 → 🟩 Learned the 60-Second Rule!') + '\n' +
                  'Read & test your instincts: ' + url;
                navigator.clipboard.writeText(txt).then(function () {
                  shBtn.textContent = '✓ Challenge Copied!';
                  setTimeout(function () { shBtn.textContent = '📋 Share Case Challenge'; }, 2200);
                });
              };
            }
            const rnBtn = document.getElementById('sq-rand-next');
            if (rnBtn) {
              rnBtn.onclick = function () {
                const liveAll = data.catalog.cases.filter(function (c) { return c.status === 'live' && c.slug !== story.slug; });
                const sSet = getSurvivedSet();
                const unread = liveAll.filter(function (c) { return !sSet.has(c.slug); });
                const pool = unread.length ? unread : liveAll;
                if (pool.length) {
                  const nxt = pool[Math.floor(Math.random() * pool.length)];
                  location.href = 'story.html?case=' + encodeURIComponent(nxt.slug);
                }
              };
            }
          }
        });
      });
    }

    // Wire Survived Toggle Stamp
    const survBtn = document.getElementById('survive-toggle-btn');
    if (survBtn) {
      survBtn.addEventListener('click', function () {
        const set = getSurvivedSet();
        if (set.has(story.slug)) {
          set.delete(story.slug);
          survBtn.classList.remove('done');
          survBtn.textContent = '○ Mark Case Survived';
        } else {
          set.add(story.slug);
          survBtn.classList.add('done');
          survBtn.textContent = '✓ SURVIVED TUESDAY';
        }
        saveSurvivedSet(set);
      });
    }

    // Wire audio, PNG card, copy, and print
    const playStoryBtn = document.getElementById('story-play-audio');
    if (playStoryBtn) {
      playStoryBtn.addEventListener('click', function () { player.playCase(catCase); });
    }
    const pngBtn = document.getElementById('png-card-btn');
    if (pngBtn) {
      pngBtn.addEventListener('click', function () {
        downloadSurvivalCardPng(story);
        pngBtn.textContent = '✓ PNG Downloaded';
        setTimeout(function () { pngBtn.textContent = '⬇ Download PNG Card'; }, 2200);
      });
    }
    const copyBtn = document.getElementById('copy-card-btn');
    if (copyBtn) {
      copyBtn.addEventListener('click', function () {
        const lines = [
          story.survivalCard.headline + ' (' + story.title + ')',
          story.survivalCard.subhead,
          ''
        ].concat(story.survivalCard.steps.map(function (st, i) {
          return (i + 1) + '. ' + st.action + ': ' + st.detail;
        })).concat(['', 'From: How Not to Die on an Ordinary Tuesday (my-ordinary-tuesday.carrd.co)']);
        navigator.clipboard.writeText(lines.join('\n')).then(function () {
          copyBtn.textContent = '✓ Copied to Clipboard';
          setTimeout(function () { copyBtn.textContent = 'Copy Survival Checklist'; }, 2200);
        });
      });
    }
    const printBtn = document.getElementById('print-card-btn');
    if (printBtn) {
      printBtn.addEventListener('click', function () { window.print(); });
    }
  }

  /* ========================================================================
     INDEPENDENT OPEN-SCIENCE LAB BAR, MODAL & FORENSIC FIELD PASSPORT
     ======================================================================== */
  function getSurvivorRank(count, total) {
    if (count >= total && total > 0) return { badge: '🏆 CHIEF MEDICAL EXAMINER OF TUESDAY', next: 'Every single danger zone cleared!' };
    if (count >= 150) return { badge: '🔬 SENIOR FORENSIC INVESTIGATOR', next: (total - count) + ' cases to Chief Medical Examiner' };
    if (count >= 75) return { badge: '🕵️ SIX-ROOM HAZARD INSPECTOR', next: (150 - count) + ' cases to Senior Investigator' };
    if (count >= 30) return { badge: '🩺 ER FAKEOUT SPOTTER', next: (75 - count) + ' cases to Hazard Inspector' };
    if (count >= 10) return { badge: '⚡ 60-SECOND FIRST RESPONDER', next: (30 - count) + ' cases to ER Fakeout Spotter' };
    if (count >= 1) return { badge: '📋 JUNIOR TRIAGE OBSERVER', next: (10 - count) + ' cases to 60-Second Responder' };
    return { badge: '🚶 UNINITIATED TUESDAY PEDESTRIAN', next: 'Stamp your first story survived to earn rank!' };
  }

  function initOpenScienceLab(catalog) {
    const barEl = document.getElementById('open-science-bar');
    const modal = document.getElementById('ot-lab-modal');
    const panel = document.getElementById('ot-lab-panel');
    const lab = (catalog && catalog.meta && catalog.meta.openScienceLab) || {};
    const name = lab.researcherName || 'Matthew S. Yorek, M.S.';
    const orcid = lab.orcid || '0000-0002-4737-9367';
    const orcidUrl = lab.orcidUrl || ('https://orcid.org/' + orcid);
    const pubmedUrl = lab.pubmedUrl || 'https://www.ncbi.nlm.nih.gov/myncbi/1XAQAfuLLOMkz/bibliography/public/';
    const cvUrl = lab.scientistCvUrl || 'https://my-scientist.carrd.co';
    const email = lab.email || 'yorekms@gmail.com';
    const netEps = lab.networkEpisodes || 1951;
    const netWords = lab.transcribedWords || '15.19M';
    const liveTotal = (catalog && catalog.cases) ? catalog.cases.length : 295;
    const bookPdfUrl = (catalog && catalog.meta && catalog.meta.bookPdfUrl) || 'https://github.com/yorekms/my-ordinary-tuesday/releases/download/latest-book/Ordinary_Tuesday_Book_Draft_Latest.pdf';
    const portals = lab.portals || [];

    function openModal() {
      if (!modal || !panel) return;
      const checkoutBtns = [];
      if (lab.githubSponsorsUrl) {
        checkoutBtns.push('<a class="ot-btn primary" href="' + esc(lab.githubSponsorsUrl) + '" target="_blank" rel="noopener">💚 GitHub Sponsors (0% Fee) ↗</a>');
      }
      if (lab.kofiUrl) {
        checkoutBtns.push('<a class="ot-btn primary" href="' + esc(lab.kofiUrl) + '" target="_blank" rel="noopener">☕ Support Lab Compute / Tip ↗</a>');
      }
      if (lab.stripeOneTimeUrl) {
        checkoutBtns.push('<a class="ot-btn primary" href="' + esc(lab.stripeOneTimeUrl) + '" target="_blank" rel="noopener">⚡ One-Time Research Contribution ↗</a>');
      }
      if (lab.stripeMonthlyUrl) {
        checkoutBtns.push('<a class="ot-btn" href="' + esc(lab.stripeMonthlyUrl) + '" target="_blank" rel="noopener">🔁 Monthly Open-Science Patron ↗</a>');
      }
      if (lab.fiscalSponsorUrl) {
        checkoutBtns.push('<a class="ot-btn" href="' + esc(lab.fiscalSponsorUrl) + '" target="_blank" rel="noopener">🏛️ Tax-Deductible Research Grant ↗</a>');
      }

      const mailHref = 'mailto:' + encodeURIComponent(email) + '?subject=' + encodeURIComponent('Independent Open-Science Research Support / Grant Inquiry');

      panel.innerHTML =
        '<div class="ot-exam-top">' +
          '<span>INDEPENDENT OPEN-SCIENCE LAB · 100% AD-FREE &amp; PAYWALL-FREE</span>' +
          '<button type="button" class="ot-btn small" id="ot-lab-close">Close ×</button>' +
        '</div>' +
        '<div class="ot-lab-hero">' +
          '<h3>' + esc(name) + '</h3>' +
          '<p>' + esc(lab.credentials || 'Biomedical Electrophysiology, Condensate Pharmacology & Open Science') + '. Every survival guide, verbatim transcript, interactive simulator, and long-form audio treatise across this network is built independently without pharmaceutical ads, pop-ups, or paywalls.</p>' +
        '</div>' +
        '<div class="ot-lab-metrics">' +
          '<div class="ot-lab-metric"><strong>' + liveTotal + ' Chapters</strong><span>Illustrated Survival Book</span></div>' +
          '<div class="ot-lab-metric"><strong>' + netEps.toLocaleString() + ' Episodes</strong><span>Commercial-Free Deep Dives</span></div>' +
          '<div class="ot-lab-metric"><strong>' + esc(netWords) + ' Words</strong><span>Open Verbatim Archive</span></div>' +
          '<div class="ot-lab-metric"><strong>ORCID Verified</strong><span>' + esc(orcid) + '</span></div>' +
        '</div>' +
        (portals.length ? (
          '<div style="font-family:var(--font-mono);font-size:10.5px;font-weight:700;color:var(--ink-muted);text-transform:uppercase;letter-spacing:0.06em;margin-bottom:8px;">Explore Open Computational &amp; Translational Research Portals</div>' +
          '<div class="ot-lab-grid">' +
            portals.map(function (pt) {
              return '<a class="ot-lab-portal" href="' + esc(pt.url) + '" target="_blank" rel="noopener">' +
                '<div class="ot-lab-portal-kicker">' + esc(pt.kicker || 'Open Portal') + ' ↗</div>' +
                '<div class="ot-lab-portal-title">' + esc(pt.title) + '</div>' +
              '</a>';
            }).join('') +
          '</div>'
        ) : '') +
        '<div class="ot-lab-support-box">' +
          '<h4>Support Independent Research, Compute &amp; Open Public Health</h4>' +
          '<p>Reader patronage, compute sponsorships, and collaborative research grants keep all ' + liveTotal + ' illustrated chapters, ' + netEps.toLocaleString() + ' long-form podcasts, and open biomedical workbenches free for students, clinicians, and families worldwide.</p>' +
          '<div class="ot-btn-row">' +
            checkoutBtns.join('') +
            '<a class="ot-btn ' + (checkoutBtns.length ? '' : 'primary') + '" href="' + mailHref + '">✉️ Research Grant / Sponsorship Inquiry</a>' +
            '<button type="button" class="ot-btn" id="ot-lab-copy-email">📋 Copy ' + esc(email) + '</button>' +
            '<a class="ot-btn" href="' + esc(bookPdfUrl) + '" target="_blank" rel="noopener">📖 Free ' + liveTotal + '-Ch Book PDF ↗</a>' +
            '<button type="button" class="ot-btn" id="ot-lab-share-net">📣 Share With a Friend</button>' +
          '</div>' +
        '</div>';

      document.getElementById('ot-lab-close').onclick = function () { modal.classList.remove('open'); };
      const cpBtn = document.getElementById('ot-lab-copy-email');
      if (cpBtn) {
        cpBtn.onclick = function () {
          navigator.clipboard.writeText(email).then(function () {
            cpBtn.textContent = '✓ Email Copied!';
            setTimeout(function () { cpBtn.textContent = '📋 Copy ' + email; }, 2000);
          });
        };
      }
      const shBtn = document.getElementById('ot-lab-share-net');
      if (shBtn) {
        shBtn.onclick = function () {
          const msg = 'How Not to Die on an Ordinary Tuesday — ' + liveTotal + ' peer-reviewed forensic & ER survival stories + 60-second daily triage + free illustrated book (100% ad-free open science by ' + name + '): https://my-ordinary-tuesday.carrd.co';
          navigator.clipboard.writeText(msg).then(function () {
            shBtn.textContent = '✓ Share Blurb Copied!';
            setTimeout(function () { shBtn.textContent = '📣 Share With a Friend'; }, 2200);
          });
        };
      }
      modal.classList.add('open');
    }

    if (modal) {
      modal.addEventListener('click', function (e) { if (e.target === modal) modal.classList.remove('open'); });
    }

    if (barEl) {
      barEl.innerHTML =
        '<div class="ot-lab-bar">' +
          '<div class="ot-lab-bar-left">' +
            '<span class="ot-lab-bar-name">' + esc(name) + '</span>' +
            '<span class="ot-lab-bar-tag">100% AD-FREE OPEN SCIENCE</span>' +
            '<span>' + liveTotal + ' Survival Chapters · ' + netEps.toLocaleString() + ' Deep Dives · ' + esc(netWords) + ' Words</span>' +
          '</div>' +
          '<div class="ot-lab-bar-actions">' +
            '<button type="button" class="ot-lab-pill primary" id="open-lab-modal-btn">🔬 Open-Science Lab &amp; Support</button>' +
            (lab.githubSponsorsUrl ? '<a class="ot-lab-pill" href="' + esc(lab.githubSponsorsUrl) + '" target="_blank" rel="noopener">♡ Sponsor on GitHub ↗</a>' : '') +
            (lab.kofiUrl ? '<a class="ot-lab-pill" href="' + esc(lab.kofiUrl) + '" target="_blank" rel="noopener">☕ Support on Ko-fi ↗</a>' : '') +
            '<a class="ot-lab-pill" href="' + esc(cvUrl) + '" target="_blank" rel="noopener">🧬 Scientist CV ↗</a>' +
            '<a class="ot-lab-pill" href="' + esc(pubmedUrl) + '" target="_blank" rel="noopener">📚 PubMed ↗</a>' +
            '<a class="ot-lab-pill orcid" href="' + esc(orcidUrl) + '" target="_blank" rel="noopener"><span class="ot-orcid-dot">iD</span> ORCID ↗</a>' +
          '</div>' +
        '</div>';
      const btn = document.getElementById('open-lab-modal-btn');
      if (btn) btn.onclick = openModal;
    }

    const qp = new URLSearchParams(location.search);
    if (qp.get('support') === '1' || location.hash === '#support') {
      setTimeout(openModal, 180);
    }
    return { open: openModal };
  }

  function initPassportModal(catalog) {
    const modal = document.getElementById('ot-passport-modal');
    const panel = document.getElementById('ot-passport-panel');
    if (!modal || !panel || !catalog || !catalog.cases) return { open: function () {} };

    const shortRoom = {
      garage: 'Part I · Garage & Yard',
      kitchen: 'Part II · Kitchen & Table',
      medicine: 'Part III · Med Cabinet',
      outdoors: 'Part IV · Gym & Trail',
      hospital: 'Part V · ER Fakeouts',
      pets: 'Part VI · Pets (One Medicine)'
    };

    function openPassport() {
      const sSet = getSurvivedSet();
      const dt = getDailyTriageState();
      const total = catalog.cases.length;
      const done = catalog.cases.filter(function (c) { return sSet.has(c.slug); }).length;
      const rk = getSurvivorRank(done, total);

      panel.innerHTML =
        '<div class="ot-exam-top">' +
          '<span>FORENSIC FIELD PASSPORT · SIX-ROOM SURVIVAL RECORD</span>' +
          '<button type="button" class="ot-btn small" id="ot-pass-close">Close ×</button>' +
        '</div>' +
        '<div class="ot-pass-rank-box">' +
          '<div>' +
            '<div style="font-family:var(--font-mono);font-size:10px;color:#FCA5A5;letter-spacing:0.07em;">CURRENT CORONER FIELD RANK</div>' +
            '<div style="font-family:var(--font-serif);font-size:1.35rem;font-weight:700;margin:2px 0;">' + esc(rk.badge) + '</div>' +
            '<div style="font-size:12px;color:#CBD5E1;">' + done + ' of ' + total + ' chapters stamped survived · ' + esc(rk.next) + '</div>' +
          '</div>' +
          '<div style="font-family:var(--font-mono);font-size:11px;text-align:right;color:#E7E5E4;">' +
            '<div>🔥 Daily Streak: <strong>' + (dt.streak || 0) + 'd</strong></div>' +
            '<div>✓ 1st-Try Triage Saves: <strong>' + (dt.wins || 0) + '</strong></div>' +
          '</div>' +
        '</div>' +
        '<div class="ot-pass-rooms">' +
          catalog.parts.map(function (p) {
            const rCases = catalog.cases.filter(function (c) { return c.part === p.id; });
            const rDone = rCases.filter(function (c) { return sSet.has(c.slug); }).length;
            const pct = rCases.length ? Math.round((rDone / rCases.length) * 100) : 0;
            const nextUnread = rCases.find(function (c) { return !sSet.has(c.slug); });
            return '<div class="ot-pass-room">' +
              '<div class="ot-pass-room-top"><span>' + esc(shortRoom[p.id] || p.stamp) + '</span><span style="font-family:var(--font-mono);font-size:11px;color:var(--crimson);">' + rDone + '/' + rCases.length + '</span></div>' +
              '<div class="ot-pass-bar-track"><div class="ot-pass-bar-fill" style="width:' + pct + '%;"></div></div>' +
              (nextUnread
                ? '<a class="ot-btn small" style="width:100%;justify-content:center;" href="story.html?case=' + encodeURIComponent(nextUnread.slug) + '">Next Unread: Case ' + esc(nextUnread.fileNo) + ' →</a>'
                : '<span style="font-family:var(--font-mono);font-size:10.5px;color:#059669;font-weight:700;">✓ ROOM 100% CLEARED</span>') +
            '</div>';
          }).join('') +
        '</div>' +
        '<div class="ot-btn-row" style="justify-content:space-between;">' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap;">' +
            '<button type="button" class="ot-btn primary small" id="ot-pass-share">📋 Share My Field Rank</button>' +
            '<button type="button" class="ot-btn small" id="ot-pass-export">💾 Copy Progress Sync Code</button>' +
            '<button type="button" class="ot-btn small" id="ot-pass-import">📥 Restore Sync Code</button>' +
          '</div>' +
        '</div>';

      document.getElementById('ot-pass-close').onclick = function () { modal.classList.remove('open'); };
      document.getElementById('ot-pass-share').onclick = function () {
        const b = document.getElementById('ot-pass-share');
        const txt = '🎖️ My Ordinary Tuesday Field Rank: ' + rk.badge + ' (' + done + '/' + total + ' survival chapters cleared · 🔥 ' + (dt.streak || 0) + 'd triage streak).\nTest your 60-second instincts: https://my-ordinary-tuesday.carrd.co';
        navigator.clipboard.writeText(txt).then(function () {
          b.textContent = '✓ Rank Copied!';
          setTimeout(function () { b.textContent = '📋 Share My Field Rank'; }, 2000);
        });
      };
      document.getElementById('ot-pass-export').onclick = function () {
        const b = document.getElementById('ot-pass-export');
        const payload = btoa(unescape(encodeURIComponent(JSON.stringify({ s: Array.from(sSet), d: dt }))));
        navigator.clipboard.writeText('OTSYNC:' + payload).then(function () {
          b.textContent = '✓ Sync Code Copied!';
          setTimeout(function () { b.textContent = '💾 Copy Progress Sync Code'; }, 2200);
        });
      };
      document.getElementById('ot-pass-import').onclick = function () {
        const raw = window.prompt('Paste your OTSYNC:... progress backup code to restore survived chapters and streak:');
        if (!raw) return;
        try {
          const clean = raw.trim().replace(/^OTSYNC:/, '');
          const parsed = JSON.parse(decodeURIComponent(escape(atob(clean))));
          if (parsed && Array.isArray(parsed.s)) {
            const merged = getSurvivedSet();
            parsed.s.forEach(function (sl) { merged.add(sl); });
            saveSurvivedSet(merged);
          }
          if (parsed && parsed.d && typeof parsed.d === 'object') {
            saveDailyTriageState(Object.assign(getDailyTriageState(), parsed.d));
          }
          openPassport();
        } catch (err) {
          window.alert('Invalid sync code format.');
        }
      };
      modal.classList.add('open');
    }

    modal.addEventListener('click', function (e) { if (e.target === modal) modal.classList.remove('open'); });
    const chip = document.getElementById('survived-counter-chip');
    if (chip) chip.addEventListener('click', openPassport);
    return { open: openPassport };
  }

  /* ========================================================================
     CROSS-SITE DEEP DIVE AUDIO NETWORK STRIP (index.html + story.html)
     ======================================================================== */
  function renderNetworkStrip(catalog) {
    const el = document.getElementById('network-strip');
    const hubs = (catalog && catalog.meta && catalog.meta.networkHubs) || [];
    const portal = (catalog && catalog.meta && catalog.meta.networkPortalUrl) || '';
    if (!el || !hubs.length) return;
    el.innerHTML =
      '<div class="ot-network-strip">' +
        '<div class="ot-network-head">' +
          '<span class="ot-network-kicker">EXPLORE THE DEEP DIVE AUDIO NETWORK · 16 COMPANION CARRD HUBS</span>' +
          (portal ? '<a class="ot-network-portal" href="' + esc(portal) + '" target="_blank" rel="noopener">All Hubs &amp; RSS Feeds ↗</a>' : '') +
        '</div>' +
        '<div class="ot-network-pills">' +
          hubs.map(function (h) {
            return '<a class="ot-network-pill' + (h.tier === 'primary' ? ' primary' : '') + '" href="' + esc(h.url) + '" target="_blank" rel="noopener">' + esc(h.label) + ' ↗</a>';
          }).join('') +
        '</div>' +
      '</div>';
  }

  /* ========================================================================
     FULL-COLOR PRINT EDITION ORDER & PREVIEW MODAL + GLOBAL UX SHORTCUTS
     ======================================================================== */
  function initPrintOrderModal(catalog) {
    const modal = document.getElementById('ot-print-modal');
    const panel = document.getElementById('ot-print-panel');
    const eds = (catalog && catalog.meta && catalog.meta.printEditions) || [];
    const lab = (catalog && catalog.meta && catalog.meta.openScienceLab) || {};
    if (!modal || !panel || !eds.length) return;

    function openForEdition(edId) {
      const ed = eds.find(function (e) { return e.id === edId; }) || eds[0];
      if (!ed) return;
      if (ed.amazonUrl) {
        window.open(ed.amazonUrl, '_blank', 'noopener');
        return;
      }
      const rEmail = lab.email || 'yorekms@gmail.com';
      const price = '$' + Number(ed.suggestedRetailUsd || 29.95).toFixed(2);
      const mailSub = encodeURIComponent('Print Edition Order / Amazon Launch Alert: ' + ed.fullTitle);
      const mailBody = encodeURIComponent(
        'Hi Matthew,\n\nPlease notify me as soon as the 6"x9" full-color paperback of "' + ed.fullTitle + '" (' + price + ') is live on Amazon (or let me know how to order an author/institutional copy directly).\n\nQuantity interested in: 1\nNotes:\n'
      );
      panel.innerHTML =
        '<div class="ot-exam-top">' +
          '<span>6" × 9" FULL-COLOR PRINT EDITION · ' + esc(ed.volumeLabel) + '</span>' +
          '<button type="button" class="ot-btn small" id="ot-print-close">Close ×</button>' +
        '</div>' +
        '<div style="display:grid;grid-template-columns:140px 1fr;gap:18px;align-items:start;margin:10px 0 16px;">' +
          '<img src="' + esc(ed.coverThumb) + '" alt="' + esc(ed.fullTitle) + '" style="width:140px;aspect-ratio:2/3;object-fit:cover;border-radius:6px;box-shadow:-4px 8px 20px rgba(0,0,0,0.28);" />' +
          '<div>' +
            '<h3 style="font-family:var(--font-serif);font-size:1.38rem;margin:0 0 6px;line-height:1.18;">' + esc(ed.fullTitle) + '</h3>' +
            '<p style="margin:0 0 10px;font-size:13px;color:var(--ink-soft);line-height:1.5;">' + esc(ed.subtitle) + '</p>' +
            '<div style="display:flex;flex-wrap:wrap;gap:6px;font-family:var(--font-mono);font-size:10.5px;margin-bottom:10px;">' +
              '<span class="ot-stat-chip crimson">Retail: ' + price + '</span>' +
              '<span class="ot-stat-chip">' + ed.chapterCount + ' Illustrated Chapters</span>' +
              '<span class="ot-stat-chip">' + ed.pageCount + ' Pages · 6" × 9" Color</span>' +
              '<span class="ot-stat-chip">Spine: ' + ed.spineWidthIn + '"</span>' +
            '</div>' +
            '<p style="margin:0;font-size:12.4px;color:var(--ink-soft);line-height:1.48;"><strong>Print Rollout Status:</strong> Press-ready 6" × 9" full-color interior &amp; wraparound cover files are complete for Amazon KDP &amp; university-press review. Reserve an instant launch alert / signed author copy below—or download the exact 6" × 9" color interior PDF free right now!</p>' +
          '</div>' +
        '</div>' +
        '<div class="ot-lab-support-box">' +
          '<h4>Order Print Copy, Institutional Desk Set, or Free 6" × 9" Color PDF</h4>' +
          '<p>Every dollar from print sales and patronage keeps the online 295-chapter forensic archive and 1,951-episode audio network 100% free and ad-free worldwide.</p>' +
          '<div class="ot-btn-row">' +
            '<a class="ot-btn primary" href="mailto:' + esc(rEmail) + '?subject=' + mailSub + '&amp;body=' + mailBody + '">✉️ Request Print Copy / Amazon Alert</a>' +
            (lab.kofiUrl ? '<a class="ot-btn" href="' + esc(lab.kofiUrl) + '" target="_blank" rel="noopener">☕ Pre-Support Print Run (Ko-fi) ↗</a>' : '') +
            '<a class="ot-btn" href="' + esc(ed.releaseInteriorUrl) + '" target="_blank" rel="noopener">⬇ Download 6"×9" Color PDF (' + ed.pageCount + ' pp) ↗</a>' +
          '</div>' +
        '</div>';
      document.getElementById('ot-print-close').onclick = function () { modal.classList.remove('open'); };
      modal.classList.add('open');
    }

    modal.addEventListener('click', function (ev) { if (ev.target === modal) modal.classList.remove('open'); });
    document.body.addEventListener('click', function (ev) {
      const trigger = ev.target.closest('[data-order-edition]');
      if (!trigger) return;
      ev.preventDefault();
      openForEdition(trigger.getAttribute('data-order-edition'));
    });
  }

  function initUXEnhancements(catalog) {
    // 1. Reading progress bar + share button + arrow-key chapter nav on story.html
    const prog = document.getElementById('ot-read-progress');
    if (prog) {
      window.addEventListener('scroll', function () {
        const docH = document.documentElement.scrollHeight - window.innerHeight;
        const pct = docH > 0 ? Math.min(100, Math.max(0, (window.scrollY / docH) * 100)) : 0;
        prog.style.width = pct.toFixed(1) + '%';
      }, { passive: true });
    }
    const shareStoryBtn = document.getElementById('share-story-btn');
    if (shareStoryBtn) {
      shareStoryBtn.addEventListener('click', function () {
        if (navigator.share) {
          navigator.share({ title: document.title, url: location.href }).catch(function () {});
        } else if (navigator.clipboard) {
          navigator.clipboard.writeText(location.href).then(function () {
            shareStoryBtn.textContent = '✓ Link Copied!';
            setTimeout(function () { shareStoryBtn.textContent = '🔗 Share Case'; }, 2000);
          });
        }
      });
    }
    // 2. Keyboard shortcuts: '/' focuses search on index; ArrowLeft/ArrowRight switches case on story
    document.addEventListener('keydown', function (ev) {
      const tag = (ev.target && ev.target.tagName) ? ev.target.tagName.toLowerCase() : '';
      if (tag === 'input' || tag === 'textarea' || tag === 'select' || ev.metaKey || ev.ctrlKey || ev.altKey) return;
      if (document.querySelector('.ot-exam-modal.open') || document.querySelector('.ot-lightbox.open')) {
        if (ev.key === 'Escape') {
          document.querySelectorAll('.ot-exam-modal.open').forEach(function (m) { m.classList.remove('open'); });
        }
        return;
      }
      if (ev.key === '/' && document.body.dataset.page === 'index') {
        const sEl = document.getElementById('search-input');
        if (sEl) { ev.preventDefault(); sEl.focus(); sEl.select(); }
      } else if (document.body.dataset.page === 'story' && (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight')) {
        const curSlug = new URLSearchParams(location.search).get('case') || 'fractal-wood-burning';
        const idx = catalog.cases.findIndex(function (c) { return c.slug === curSlug; });
        if (ev.key === 'ArrowLeft' && idx > 0) {
          location.href = 'story.html?case=' + encodeURIComponent(catalog.cases[idx - 1].slug);
        } else if (ev.key === 'ArrowRight' && idx >= 0 && idx < catalog.cases.length - 1) {
          location.href = 'story.html?case=' + encodeURIComponent(catalog.cases[idx + 1].slug);
        }
      }
    });
  }

  /* ========================================================================
     BOOTSTRAP
     ======================================================================== */
  loadData().then(function (data) {
    const player = initAudioPlayer(data.catalog.meta);
    if (document.body.dataset.page === 'story') {
      renderStory(data, player);
    } else {
      renderIndex(data, player);
    }
    initOpenScienceLab(data.catalog);
    initPassportModal(data.catalog);
    initPrintOrderModal(data.catalog);
    initUXEnhancements(data.catalog);
    renderNetworkStrip(data.catalog);
  }).catch(function (err) {
    console.error('Failed to load Ordinary Tuesday bundle:', err);
  });
})();
