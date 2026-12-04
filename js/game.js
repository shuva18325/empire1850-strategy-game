/* =====================================================================
 * THE OBSERVATION WING — main engine
 * boot · state · simulation · anomalies · rendering · UI
 * ===================================================================== */
(function () {
  'use strict';

  const C = CONFIG;
  const $ = (s) => document.querySelector(s);

  /* ----------------------------- DOM ----------------------------- */
  const monitor = $('#monitor');
  const mctx = monitor.getContext('2d');
  const MW = monitor.width, MH = monitor.height;

  const el = {
    clock: $('#clock'), shiftFill: $('#shiftFill'), nightChip: $('#nightChip'),
    tmfState: $('#tmfState'),
    osdCam: $('#osdCam'), osdName: $('#osdName'), osdLoc: $('#osdLoc'), osdState: $('#osdState'),
    breachText: $('#breachText'), monFrame: $('#monitor-frame'),
    roster: $('#rosterList'), strip: $('#cam-strip'),
    vLights: $('#vLights'), vAudio: $('#vAudio'), vVents: $('#vVents'), vTMF: $('#vTMF'),
    btnLights: $('#btnLights'), btnAudio: $('#btnAudio'), btnVents: $('#btnVents'),
    btnLog: $('#btnLog'), btnTMF: $('#btnTMF'), btnHandbook: $('#btnHandbook'),
    btnPanic: $('#btnPanic'), vPanic: $('#vPanic'),
    logFeed: $('#logFeed'),
    app: $('#app'), flash: $('#flash'), soundToggle: $('#soundToggle'),
    oBoot: $('#overlay-boot'), bootText: $('#bootText'),
    oTitle: $('#overlay-title'), oBook: $('#overlay-handbook'), oEnd: $('#overlay-end'),
    handbookText: $('#handbookText'),
    nightChips: $('#nightChips'), diffChips: $('#diffChips'), diffDesc: $('#diffDesc'),
    endTitle: $('#endTitle'), endMsg: $('#endMsg'), endStats: $('#endStats'), endImg: $('#endImg'),
    lineup: $('#lineup'), dossierGrid: $('#dossierGrid'),
    btnNextNight: $('#btnNextNight'), btnRestart: $('#btnRestart'), btnToTitle: $('#btnToTitle'),
  };

  /* ----------------------------- assets ----------------------------- */
  function loadImg(src) { const i = new Image(); i.src = src; return i; }
  function ready(img) { return img && img.complete && img.naturalWidth > 0; }

  // Three frames per entity: calm, shifted pose, agitated.
  const images = {};
  MONSTERS.forEach((m) => {
    const f = ART.frames(m.id);
    images[m.id] = { calm: loadImg(f.calm), alt: loadImg(f.alt), agit: loadImg(f.agit) };
  });
  const artImg = { tmf: loadImg(ART.tmf), manager: loadImg(ART.manager) };

  // Precomputed static-noise tiles (cheap to blit).
  const NW = 320, NH = 240;
  const NOISE = [];
  (function makeNoise() {
    for (let n = 0; n < 6; n++) {
      const c = document.createElement('canvas');
      c.width = NW; c.height = NH;
      const x = c.getContext('2d');
      const im = x.createImageData(NW, NH);
      for (let i = 0; i < im.data.length; i += 4) {
        const v = Math.random() * 255;
        im.data[i] = im.data[i + 1] = im.data[i + 2] = v;
        im.data[i + 3] = Math.random() * 255;
      }
      x.putImageData(im, 0, 0);
      NOISE.push(c);
    }
  })();

  /* ----------------------------- helpers ----------------------------- */
  function rand(a, b) { return a + Math.random() * (b - a); }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function pick(arr) { return arr[(Math.random() * arr.length) | 0]; }

  /* ----------------------------- session selection ----------------------------- */
  let selectedNight = 1;
  let selectedDiff = 'manager';
  let maxUnlocked = 1;

  /* ----------------------------- state ----------------------------- */
  let G = null;
  function now() { return G.elapsed; }

  function freshEntities() {
    return MONSTERS.map((def) => ({
      def, agit: rand(6, 16), ctrl: rand(78, 95),
      contained: false, state: 'DORMANT', flags: {},
      pose: 0, poseShifted: false,
    }));
  }

  function newGame(night, diff) {
    const N = NIGHTS[night], D = DIFFICULTIES[diff];
    G = {
      phase: 'playing', paused: false,
      night, diff,
      shift: D.shift,
      aggroMul: D.aggro * N.aggro,
      decayMul: D.decay,
      anomalyMul: D.anomaly * N.anomaly,
      elapsed: 0,
      controls: { lights: 'bright', audio: 'high', vents: false },
      activeIdx: 0,
      entities: freshEntities(),
      unseen: {}, onCam: {}, sinceLog: {},
      switchTimes: [],
      flicker: { active: false, t: 0, next: rand(5, 11) },
      beepUntil: -1, sirenUntil: -1,
      alarm: false,
      tmf: { state: 'ready', cd: 0 },
      panic: { state: 'ready', cd: 0 },
      anomalyTimer: rand(9, 14),
      outage: null,
      cutscene: null,
      tension: 0,
      result: null,
      driftSeed: Math.random() * 1000,
    };
    MONSTERS.forEach((m) => { G.unseen[m.id] = 0; G.onCam[m.id] = 0; G.sinceLog[m.id] = 999; });
    buildRoster();
    buildStrip();
    syncControlLabels();
    el.nightChip.textContent = 'NIGHT ' + night;
    el.breachText.style.opacity = '0';
    el.logFeed.innerHTML = '';
    sysLog(`${N.label}  ·  ${D.label} CLEARANCE.`, 'sys');
    sysLog(N.note, 'sys');
    sysLog('Shift started. Hold the wing until 06:00.', 'sys');
  }

  /* ----------------------------- environment ----------------------------- */
  function buildEnv(dt) {
    let viewedId = G.entities[G.activeIdx].def.id;
    // A blacked-out active camera means you are effectively watching nothing.
    if (G.outage && G.outage.idx === G.activeIdx) viewedId = null;

    MONSTERS.forEach((m, i) => {
      if (m.id === viewedId) { G.onCam[m.id] += dt; G.unseen[m.id] = 0; }
      else { G.onCam[m.id] = 0; G.unseen[m.id] += dt; }
      G.sinceLog[m.id] += dt;
    });

    const t = now();
    G.switchTimes = G.switchTimes.filter((s) => t - s < 4);

    return {
      lights: G.controls.lights,
      audio: G.controls.audio,
      vents: G.controls.vents,
      flicker: G.flicker.active,
      beep: t < G.beepUntil,
      alarm: G.alarm || t < G.sirenUntil,
      viewedId,
      switchRate: G.switchTimes.length / 4,
      unseen: G.unseen, onCam: G.onCam, sinceLog: G.sinceLog,
      ramp: (1 + (G.elapsed / G.shift) * C.LEARN_RAMP) * G.aggroMul,
    };
  }

  /* ----------------------------- anomalies ----------------------------- */
  function fireAnomaly() {
    const live = G.entities.map((e, i) => ({ e, i })).filter((o) => !o.e.contained);
    const roll = Math.random();
    if (roll < 0.28) {
      // POWER SURGE — forces the lighting grid to flicker
      G.flicker.active = true; G.flicker.t = rand(2.0, 3.2);
      sysLog('⚡ POWER SURGE — lighting grid unstable. Stabilize to protect the Locust.', 'bad');
      AUDIO.thud(140);
    } else if (roll < 0.5 && live.length) {
      // CAMERA OUTAGE — a feed drops
      const tgt = pick(live);
      G.outage = { idx: tgt.i, t: C.OUTAGE_TIME };
      sysLog(`▦ SIGNAL LOST on ${tgt.e.def.cam} (${tgt.e.def.name}). Feed restoring…`, 'bad');
    } else if (roll < 0.72) {
      // AUDIO FEEDBACK — a burst of noise draws the Listener
      G.sirenUntil = now() + 3.0;
      sysLog('))) AUDIO FEEDBACK across the wing. The Listener hears it. Mute and ride it out.', 'bad');
      AUDIO.beep();
    } else {
      // CORRUPTED TRANSMISSION
      pushLine(pick(CORRUPT_MESSAGES), 'corrupt');
      AUDIO.thud(70);
    }
  }

  /* ----------------------------- simulation ----------------------------- */
  function simulate(dt) {
    G.elapsed += dt;

    // light-flicker scheduler
    const fl = G.flicker;
    if (fl.active) { fl.t -= dt; if (fl.t <= 0) { fl.active = false; fl.next = rand(6, 14); } }
    else { fl.next -= dt; if (fl.next <= 0) { fl.active = true; fl.t = rand(0.8, 1.8); } }

    // camera outage timer
    if (G.outage) {
      G.outage.t -= dt;
      if (G.outage.t <= 0) {
        sysLog(`${G.entities[G.outage.idx].def.cam} feed restored.`, 'sys');
        G.outage = null;
      }
    }

    // anomaly scheduler
    G.anomalyTimer -= dt;
    if (G.anomalyTimer <= 0) {
      fireAnomaly();
      G.anomalyTimer = rand(C.ANOMALY_MIN, C.ANOMALY_MAX) * G.anomalyMul;
    }

    const env = buildEnv(dt);
    let anyCritical = false, aliveThreats = 0, containedCount = 0;

    for (const e of G.entities) {
      if (e.contained) { containedCount++; continue; }
      aliveThreats++;
      const r = RULES[e.def.id](e, env, C);

      let agitRate = r.agit;
      if (agitRate > 0) agitRate *= env.ramp;
      e.agit = clamp(e.agit + agitRate * dt, 0, 100);

      let ctrlRate = r.ctrl;
      if (ctrlRate < 0) ctrlRate *= G.decayMul;
      e.ctrl = clamp(e.ctrl + ctrlRate * dt, 0, 100);

      if (e.agit > C.HIGH_AGIT) e.ctrl = clamp(e.ctrl - ((e.agit - C.HIGH_AGIT) / 30) * 2 * dt, 0, 100);

      e.state = r.state; e.flags = r.flags;

      // Do not trust stillness: entities shift pose while unobserved.
      // Doctor Insane always does; the others only sometimes.
      const unseen = G.unseen[e.def.id];
      if (unseen === 0) e.poseShifted = false;
      else if (unseen > 3.5 && !e.poseShifted) {
        e.poseShifted = true;
        if (e.def.id === 'doctor_insane' || Math.random() < 0.55) e.pose = 1 - e.pose;
      }

      if (e.agit >= C.CRITICAL_AGIT) anyCritical = true;
      if (e.agit >= C.BREACH_AT) { breach(e); return; }
    }

    if (anyCritical !== G.alarm) {
      G.alarm = anyCritical;
      AUDIO.setAlarm(anyCritical);
      if (anyCritical) sysLog('⚠ FACILITY ALARM — an entity is approaching breach.', 'bad');
    }

    if (G.tmf.state === 'cooldown') {
      G.tmf.cd -= dt;
      if (G.tmf.cd <= 0) { G.tmf.state = 'ready'; sysLog('TMF re-armed and standing by.', 'sys'); }
    }
    if (G.panic.state === 'cooldown') {
      G.panic.cd -= dt;
      if (G.panic.cd <= 0) { G.panic.state = 'ready'; }
    }

    const maxAgit = Math.max(0, ...G.entities.filter((e) => !e.contained).map((e) => e.agit));
    G.tension = maxAgit / 100;
    AUDIO.setTension(G.tension);

    if (aliveThreats === 0 && containedCount === MONSTERS.length) { winGame('secured'); return; }
    if (G.elapsed >= G.shift) { winGame('survived'); return; }
  }

  /* ----------------------------- rendering ----------------------------- */
  function drawStatic(ctx, w, h, alpha) {
    if (alpha <= 0) return;
    ctx.globalAlpha = alpha;
    ctx.drawImage(pick(NOISE), (Math.random() * 40) | 0, (Math.random() * 30) | 0, 280, 210, 0, 0, w, h);
    ctx.globalAlpha = 1;
  }

  function vignette(ctx, w, h, a) {
    const g = ctx.createRadialGradient(w / 2, h / 2, h * 0.2, w / 2, h / 2, h * 0.78);
    g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, `rgba(0,0,0,${a})`);
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  }

  function hud(ctx, text, x, y, size, color, align) {
    ctx.font = `${size}px VT323, "Courier New", monospace`;
    ctx.textAlign = align || 'left'; ctx.textBaseline = 'top';
    ctx.fillStyle = 'rgba(0,0,0,0.7)'; ctx.fillText(text, x + 2, y + 2);
    ctx.fillStyle = color; ctx.fillText(text, x, y);
    ctx.textAlign = 'left';
  }

  function drawSignalLost(ctx, w, h, label) {
    ctx.fillStyle = '#000'; ctx.fillRect(0, 0, w, h);
    for (let k = 0; k < 3; k++) {
      ctx.globalAlpha = 0.5;
      ctx.drawImage(pick(NOISE), 0, 0, NW, NH, 0, 0, w, h);
    }
    ctx.globalAlpha = 1;
    if (label) {
      ctx.fillStyle = 'rgba(0,0,0,0.55)'; ctx.fillRect(0, h / 2 - 16, w, 32);
      ctx.fillStyle = '#e2483c';
      ctx.font = `bold ${Math.round(h / 14)}px "Courier New", monospace`;
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(label, w / 2, h / 2);
      ctx.textAlign = 'left';
    }
  }

  function drawFeed(ctx, w, h, e, opts) {
    opts = opts || {};
    const set = images[e.def.id];
    const agit = e.contained ? 0 : e.agit / 100;
    const sc = w / 640;
    ctx.imageSmoothingEnabled = false;
    ctx.globalAlpha = 1;
    ctx.fillStyle = '#000'; ctx.fillRect(0, 0, w, h);

    const base = e.pose ? set.alt : set.calm;
    if (ready(base)) {
      const iw = base.naturalWidth, ih = base.naturalHeight;
      const f = e.flags || {};
      const z = 1 + (f.approach ? 0.16 * agit : 0) + (f.staring ? 0.14 * agit : 0);
      const sw = iw / z, sh = ih / z;
      const sx = (iw - sw) / 2;
      const sy = (ih - sh) / 2 * (f.staring ? 0.3 : 1);
      const driftX = f.move ? Math.sin((now() + G.driftSeed) * 0.6) * w * 0.02 : 0;
      const j = agit * (opts.thumb ? 2 : 5);
      const jx = (Math.random() - 0.5) * j + driftX;
      const jy = (Math.random() - 0.5) * j;
      const blit = (img, dx, dy, a) => {
        ctx.globalAlpha = a;
        ctx.drawImage(img, sx, sy, sw, sh, jx + dx, jy + dy, w, h);
      };

      if (f.halluc) blit(base, -12 * agit * sc, 0, 0.3 + 0.25 * agit);
      blit(base, 0, 0, 1);
      // Crossfade into the agitated frame as the entity destabilises,
      // plus rare one-frame subliminal flashes of it on the main monitor.
      const k = clamp((e.agit - 45) / 35, 0, 1) * (e.contained ? 0 : 1);
      const subliminal = !opts.thumb && !e.contained && e.agit > 25 && Math.random() < 0.003;
      if (ready(set.agit) && (k > 0 || subliminal)) blit(set.agit, 0, 0, subliminal ? 0.9 : k);
      if (f.split && ready(set.agit)) {
        blit(set.agit, -18 * agit * sc, 6 * sc, 0.28);
        blit(set.agit, 18 * agit * sc, -6 * sc, 0.28);
      }
      ctx.globalAlpha = 1;

      // Glass Man "tap" — torn slice copied from this same feed
      if (f.approach && agit > 0.55 && Math.random() < 0.35) {
        const sy2 = Math.random() * h * 0.8, sh2 = (8 + Math.random() * 18) * sc;
        ctx.globalAlpha = 0.6;
        ctx.drawImage(ctx.canvas, 0, sy2, w, sh2, (Math.random() - 0.5) * 30 * sc, sy2, w, sh2);
        ctx.globalAlpha = 1;
      }
    }

    // lighting tint
    const lights = G.controls.lights;
    if (lights === 'dim') paintRect(ctx, w, h, 'rgba(0,0,0,0.45)');
    else if (lights === 'stable') paintRect(ctx, w, h, 'rgba(10,20,30,0.12)');
    if (G.flicker.active && lights !== 'stable') {
      paintRect(ctx, w, h, Math.random() < 0.5 ? 'rgba(0,0,0,0.5)' : 'rgba(255,255,255,0.08)');
    }

    // static
    const amt = clamp(0.03 + agit * 0.22 + ((e.flags && e.flags.staticBoost) ? 0.08 : 0), 0, 0.5);
    drawStatic(ctx, w, h, amt);
    if (!opts.thumb) vignette(ctx, w, h, 0.45);
    if (e.contained) paintRect(ctx, w, h, 'rgba(0,30,15,0.35)');
  }

  function paintRect(ctx, w, h, color) { ctx.fillStyle = color; ctx.fillRect(0, 0, w, h); }

  /* --- TMF helmet-cam cutscene, shown on the main monitor --- */
  function drawCutscene(ctx, w, h) {
    const cs = G.cutscene, t = cs.t;
    const target = G.entities[cs.idx];
    const sq = artImg.tmf;
    ctx.imageSmoothingEnabled = false;
    ctx.globalAlpha = 1;
    ctx.fillStyle = '#000'; ctx.fillRect(0, 0, w, h);
    const u = t < cs.hit ? t / cs.hit : (t - cs.hit) / (cs.dur - cs.hit);

    if (t < cs.hit) {
      // advance: slow push-in, walking bob, weapon lights flickering
      if (ready(sq)) {
        const z = 1 + u * 0.12, iw = sq.naturalWidth, ih = sq.naturalHeight;
        const sw = iw / z, sh = ih / z, bob = Math.sin(t * 10) * 4;
        ctx.drawImage(sq, (iw - sw) / 2 + Math.sin(t * 5) * 2, (ih - sh) / 2, sw, sh, 0, bob, w, h);
      }
      if (Math.random() < 0.05) paintRect(ctx, w, h, 'rgba(0,0,0,0.55)');
      drawStatic(ctx, w, h, 0.10);
      hud(ctx, `EN ROUTE ▸ ${target.def.cam} · ${target.def.name.toUpperCase()}`, 22, h - 64, 30, '#9ff0c4');
      ctx.fillStyle = 'rgba(0,0,0,0.6)'; ctx.fillRect(22, h - 30, w - 44, 10);
      ctx.fillStyle = '#4fd08a'; ctx.fillRect(22, h - 30, (w - 44) * u, 10);
    } else if (cs.success) {
      // contact: target under weapon-light strobe, washing out to green
      const fr = images[target.def.id].agit;
      if (ready(fr)) ctx.drawImage(fr, (Math.random() - 0.5) * 10, (Math.random() - 0.5) * 10, w, h);
      if (u < 0.6 && Math.random() < 0.4) paintRect(ctx, w, h, 'rgba(255,255,235,0.55)');
      paintRect(ctx, w, h, `rgba(0,70,35,${clamp(u * 0.8, 0, 0.6)})`);
      drawStatic(ctx, w, h, 0.18);
      if (u > 0.3) hud(ctx, 'CONTACT ▸ SUBJECT SUBDUED', w / 2, h * 0.16, 40, '#7dffb6', 'center');
    } else {
      // squad lost: violent shake, red wash, swallowed by static
      if (ready(sq)) ctx.drawImage(sq, (Math.random() - 0.5) * 30, (Math.random() - 0.5) * 30, w, h);
      paintRect(ctx, w, h, 'rgba(130,0,0,0.45)');
      drawStatic(ctx, w, h, clamp(0.3 + u * 0.8, 0, 1));
      if (u > 0.25) hud(ctx, 'SQUAD LOST — SIGNAL TERMINATED', w / 2, h * 0.16, 40, '#ff6a5c', 'center');
    }
    hud(ctx, 'T.M.F. // LANTERN-1 HELMET CAM', 22, 18, 26, '#c8ffe0');
    if ((t * 2 | 0) % 2 === 0) hud(ctx, '● REC', w - 22, 18, 26, '#ff5a4c', 'right');
    vignette(ctx, w, h, 0.55);
  }

  function render() {
    if (!G) return;
    const e = G.entities[G.activeIdx];
    const activeOut = G.outage && G.outage.idx === G.activeIdx;

    el.monFrame.classList.toggle('cutscene', !!G.cutscene);
    if (G.cutscene) drawCutscene(mctx, MW, MH);
    else if (activeOut) drawSignalLost(mctx, MW, MH, 'SIGNAL LOST');
    else drawFeed(mctx, MW, MH, e, {});

    el.osdCam.textContent = G.cutscene ? 'TMF-1' : e.def.cam;
    el.osdName.textContent = G.cutscene ? 'TACTICAL MOBILE FORCE' : e.def.name.toUpperCase();
    el.osdLoc.textContent = G.cutscene ? 'IN TRANSIT' : e.def.location;
    el.osdState.textContent = G.cutscene ? 'OPERATION LIVE'
      : activeOut ? 'SIGNAL LOST' : (e.contained ? 'RE-CONTAINED' : e.state);

    // thumbnails
    G.entities.forEach((ent, i) => {
      const t = thumbs[i];
      if (G.outage && G.outage.idx === i) drawSignalLost(t.ctx, t.c.width, t.c.height, null);
      else drawFeed(t.ctx, t.c.width, t.c.height, ent, { thumb: true });
      const lvl = ent.contained ? 'safe' : ent.agit > C.CRITICAL_AGIT ? 'hot' : ent.agit > 45 ? 'mid' : 'ok';
      t.dot.className = 'dot' + (lvl === 'hot' ? ' hot' : lvl === 'mid' ? ' mid' : '');
      t.btn.classList.toggle('warn', !ent.contained && ent.agit > C.CRITICAL_AGIT);
      t.btn.classList.toggle('active', i === G.activeIdx);
      t.btn.classList.toggle('contained', ent.contained);
    });

    // roster
    G.entities.forEach((ent, i) => {
      const r = rosterRows[i];
      r.agit.style.width = ent.agit.toFixed(0) + '%';
      r.ctrl.style.width = ent.ctrl.toFixed(0) + '%';
      r.agitN.textContent = ent.agit.toFixed(0) + '%';
      r.ctrlN.textContent = ent.ctrl.toFixed(0) + '%';
      r.row.classList.toggle('active', i === G.activeIdx);
      r.row.classList.toggle('warn', !ent.contained && ent.agit > C.CRITICAL_AGIT);
      r.row.classList.toggle('contained', ent.contained);
      let tag = '';
      if (ent.contained) tag = 'RE-CONTAINED';
      else if (ent.ctrl <= C.TMF_THRESHOLD) tag = '◈ TMF-READY TARGET';
      else if (ent.agit > C.CRITICAL_AGIT) tag = '⚠ NEAR BREACH';
      r.tag.textContent = tag;
    });

    // header clock
    const mins = (G.elapsed / G.shift) * C.IN_GAME_HOURS * 60;
    el.clock.textContent = String(Math.floor(mins / 60)).padStart(2, '0') + ':' +
      String(Math.floor(mins % 60)).padStart(2, '0');
    el.shiftFill.style.width = clamp((G.elapsed / G.shift) * 100, 0, 100) + '%';

    // TMF
    const target = G.entities[G.activeIdx];
    const canTMF = G.tmf.state === 'ready' && !target.contained;
    if (G.tmf.state === 'cooldown') {
      el.tmfState.textContent = Math.ceil(G.tmf.cd) + 's'; el.tmfState.className = 'tmf-state cooldown';
      el.vTMF.textContent = 'COOLDOWN';
    } else {
      el.tmfState.textContent = 'READY'; el.tmfState.className = 'tmf-state ready';
      el.vTMF.textContent = canTMF && target.ctrl <= C.TMF_THRESHOLD ? '◈ TARGET' : '— ARMED';
    }
    el.btnTMF.classList.toggle('armed', canTMF && target.ctrl <= C.TMF_THRESHOLD);
    el.btnTMF.disabled = G.tmf.state !== 'ready';

    // Panic
    if (G.panic.state === 'cooldown') {
      el.btnPanic.classList.add('cooldown'); el.vPanic.textContent = Math.ceil(G.panic.cd) + 's';
    } else { el.btnPanic.classList.remove('cooldown'); el.vPanic.textContent = 'ARMED'; }

    el.app.style.boxShadow = G.alarm ? 'inset 0 0 60px rgba(180,30,20,0.18)' : 'none';
  }

  /* ----------------------------- UI build ----------------------------- */
  const thumbs = [];
  const rosterRows = [];

  function buildStrip() {
    el.strip.innerHTML = ''; thumbs.length = 0;
    G.entities.forEach((ent, i) => {
      const btn = document.createElement('button'); btn.className = 'cam-thumb';
      const c = document.createElement('canvas'); c.width = 160; c.height = 120;
      const label = document.createElement('span'); label.className = 'tlabel';
      label.innerHTML = `${ent.def.cam} <b>${ent.def.name.toUpperCase()}</b>`;
      const dot = document.createElement('span'); dot.className = 'dot';
      btn.append(c, label, dot);
      btn.addEventListener('click', () => setCam(i));
      el.strip.appendChild(btn);
      thumbs.push({ btn, c, ctx: c.getContext('2d'), dot });
    });
  }

  function buildRoster() {
    el.roster.innerHTML = ''; rosterRows.length = 0;
    G.entities.forEach((ent) => {
      const row = document.createElement('div'); row.className = 'ent';
      row.innerHTML =
        `<div class="ent-top"><span class="ent-name">${ent.def.name}</span>` +
        `<span class="ent-cam">${ent.def.cam} · ${ent.def.dangerLabel}</span></div>` +
        `<div class="meter"><div class="meter-label"><span>AGITATION</span><span class="agN">0%</span></div>` +
        `<div class="bar agit"><i></i></div></div>` +
        `<div class="meter"><div class="meter-label"><span>CONTROL</span><span class="ctN">0%</span></div>` +
        `<div class="bar ctl"><i></i></div></div>` +
        `<div class="ent-tag"></div>`;
      const idx = rosterRows.length;
      row.addEventListener('click', () => setCam(idx));
      el.roster.appendChild(row);
      rosterRows.push({
        row,
        agit: row.querySelector('.bar.agit > i'), ctrl: row.querySelector('.bar.ctl > i'),
        agitN: row.querySelector('.agN'), ctrlN: row.querySelector('.ctN'),
        tag: row.querySelector('.ent-tag'),
      });
    });
  }

  /* ----------------------------- actions ----------------------------- */
  function canAct() { return !!G && G.phase === 'playing' && !G.cutscene; }

  function setCam(i) {
    if (!canAct() || i === G.activeIdx) return;
    G.activeIdx = i;
    G.switchTimes.push(now());
    AUDIO.beep(); noiseBlip();
  }

  function cycleLights() {
    const order = ['bright', 'dim', 'stable'];
    G.controls.lights = order[(order.indexOf(G.controls.lights) + 1) % order.length];
    onControlChange(); syncControlLabels();
  }
  function cycleAudio() {
    const order = ['high', 'low', 'mute'];
    G.controls.audio = order[(order.indexOf(G.controls.audio) + 1) % order.length];
    AUDIO.setAudioMode(G.controls.audio); onControlChange(); syncControlLabels();
  }
  function toggleVents() { G.controls.vents = !G.controls.vents; onControlChange(); syncControlLabels(); }
  function onControlChange() { noiseBlip(); AUDIO.beep(); }
  function noiseBlip() { G.beepUntil = now() + 1.6; }

  function syncControlLabels() {
    el.vLights.textContent = G.controls.lights.toUpperCase();
    el.vAudio.textContent = G.controls.audio.toUpperCase();
    el.vVents.textContent = G.controls.vents ? 'OPEN' : 'CLOSED';
    el.btnVents.classList.toggle('act', G.controls.vents);
  }

  function doLog() {
    const e = G.entities[G.activeIdx];
    if (G.outage && G.outage.idx === G.activeIdx) { sysLog('Cannot log — that feed is down.', 'sys'); return; }
    if (e.contained) { sysLog(`${e.def.name} is re-contained. Nothing to record.`, 'sys'); return; }
    G.sinceLog[e.def.id] = 0;
    e.ctrl = clamp(e.ctrl + 6, 0, 100);
    AUDIO.beep(); noiseBlip();
    entityLog(e);
  }

  // Dispatch plays a short helmet-cam cutscene (simulation frozen), and the
  // outcome — decided by the target's control at the moment of dispatch —
  // lands at the moment of contact.
  function deployTMF() {
    if (G.tmf.state !== 'ready' || G.cutscene) return;
    const e = G.entities[G.activeIdx];
    if (e.contained) { sysLog(`${e.def.name} is already re-contained.`, 'sys'); return; }
    G.tmf.state = 'cooldown'; G.tmf.cd = C.TMF_COOLDOWN; AUDIO.thud(160);
    G.cutscene = { t: 0, hit: 1.9, dur: 3.4, idx: G.activeIdx, success: e.ctrl <= C.TMF_THRESHOLD, resolved: false };
    sysLog(`TMF "LANTERN" dispatched to ${e.def.cam} (${e.def.name}). Control at dispatch: ${e.ctrl.toFixed(0)}%.`, 'sys');
  }

  function updateCutscene(dt) {
    const cs = G.cutscene;
    cs.t += dt;
    if (!cs.resolved && cs.t >= cs.hit) { cs.resolved = true; resolveTMF(cs); }
    if (cs.t >= cs.dur) G.cutscene = null;
  }

  function resolveTMF(cs) {
    const e = G.entities[cs.idx];
    if (cs.success) {
      e.contained = true; e.agit = 6; e.ctrl = 88;
      bigFlash('TARGET NEUTRALIZED', true);
      sysLog(`TMF deployed on ${e.def.name}. Operation succeeded. Entity re-contained.`, 'good');
      if (G.alarm && !G.entities.some((x) => !x.contained && x.agit >= C.CRITICAL_AGIT)) { G.alarm = false; AUDIO.setAlarm(false); }
    } else {
      bigFlash('OPERATION FAILED', false); AUDIO.thud(90);
      sysLog(`TMF deployed on ${e.def.name} at ${e.ctrl.toFixed(0)}% control. Too aware. Force wiped out. "Operation Failed."`, 'bad');
      e.agit = clamp(e.agit + 14, 0, 100);
    }
  }

  function deployPanic() {
    if (G.panic.state !== 'ready') return;
    G.panic.state = 'cooldown'; G.panic.cd = C.PANIC_COOLDOWN;
    G.sirenUntil = now() + C.PANIC_NOISE;     // the siren is LOUD — the Listener hears it
    AUDIO.thud(200); AUDIO.beep();
    let calmed = 0;
    for (const e of G.entities) {
      if (e.contained) continue;
      e.agit = clamp(e.agit - C.PANIC_RELIEF, 0, 100);
      e.ctrl = clamp(e.ctrl - C.PANIC_CTRL_COST, 0, 100);
      calmed++;
    }
    bigFlash('EMERGENCY STABILIZATION', true);
    sysLog(`PANIC: wing-wide stabilization pulse. ${calmed} entities forced down −${C.PANIC_RELIEF} agitation, −${C.PANIC_CTRL_COST} control. The siren has woken the Listener.`, 'bad');
  }

  /* ----------------------------- logging ----------------------------- */
  function stamp() {
    const mins = (G.elapsed / G.shift) * C.IN_GAME_HOURS * 60;
    return String(Math.floor(mins / 60)).padStart(2, '0') + ':' + String(Math.floor(mins % 60)).padStart(2, '0');
  }
  function pushLine(text, cls) {
    const d = document.createElement('div');
    d.className = 'l' + (cls ? ' ' + cls : '');
    d.innerHTML = `<span class="t">[${G ? stamp() : '00:00'}]</span> ${text}`;
    el.logFeed.appendChild(d);
    while (el.logFeed.childNodes.length > 60) el.logFeed.removeChild(el.logFeed.firstChild);
    el.logFeed.scrollTop = el.logFeed.scrollHeight;
  }
  function sysLog(t, cls) { pushLine(t, cls || 'sys'); }

  const LOGTEXT = {
    doctor_insane: {
      calm: ['Subject motionless in the corner. Cone tilted away from the lens.', 'Posture relaxed. Limbs folded. No interference on the feed.'],
      stir: ['Subject has shifted posture between frames. Static blooming on CAM-01.', 'Camera switching is agitating it. Cone now oriented toward the lens.'],
      hot: ['IT IS STARING INTO THE CAMERA. Dim the lights. Stop switching feeds.'],
    },
    glass_man: {
      calm: ['Mask-figure still against the wallpaper. Audio quiet.', 'No tapping. Limbs at rest.'],
      stir: ['Sharp audio spike logged. Figure drifting toward the lens.', 'Screen tapping detected — UI distortion rising.'],
      hot: ['IT IS AT THE GLASS. Cut the audio gain. Stop staring at it.'],
    },
    sad_guy: {
      calm: ['Subject inert in the washroom. Ribs unmoving.', 'Looking away has settled it. No advance.'],
      stir: ['Continuous observation is disturbing it. It has taken a step.', 'Agitation climbing under direct watch. Look away.'],
      hot: ['IT IS ALMOST AT THE DRAIN BENEATH THE LENS. Look away NOW.'],
    },
    guilt: {
      calm: ['Silhouette acknowledged. Static settling within the outline.', 'It mirrors my cursor calmly. Acknowledged.'],
      stir: ['Being ignored. The outline is filling with crawling static.', 'Hallucination overlay forming. It wants to be seen.'],
      hot: ['THE FEED IS BLEEDING. Acknowledge it before it forgets containment.'],
    },
    locust: {
      calm: ['Swarm settled in the vent shaft. Lights stable, vents drawing air.', 'Insect-shadows dormant. Airflow holding them down.'],
      stir: ['Swarm splitting. Light instability is feeding it. Stabilize and vent.', 'Crawling mass spreading across the frame.'],
      hot: ['SWARM FLOODING THE FEED. Stabilize lights and OPEN the vents NOW.'],
    },
    listener: {
      calm: ['Subject blind in the dark. No sound, no movement.', 'Total silence. It cannot find its bearing.'],
      stir: ['It hears the wing. Mute non-essential audio. Close the vents.', 'Drawn by noise — alarms and beeps. Silence the floor.'],
      hot: ['IT IS TRACKING THE NOISE TO THE LENS. KILL ALL SOUND.'],
    },
  };
  function entityLog(e) {
    const set = LOGTEXT[e.def.id];
    let bucket = 'calm', cls = 'good';
    if (e.agit > C.CRITICAL_AGIT) { bucket = 'hot'; cls = 'bad'; }
    else if (e.agit > 40) { bucket = 'stir'; cls = ''; }
    pushLine(`<b>${e.def.cam} ${e.def.name}:</b> ${pick(set[bucket])}`, cls);
  }

  /* ----------------------------- end states ----------------------------- */
  function bigFlash(text, good) {
    el.flash.textContent = text;
    el.flash.className = 'flash show' + (good ? ' good' : '');
    el.flash.addEventListener('animationend', () => { el.flash.className = 'flash'; }, { once: true });
  }

  function breach(e) {
    G.phase = 'ended'; G.paused = true; G.result = 'lost';
    AUDIO.setAlarm(false); AUDIO.thud(70); AUDIO.setTension(1);
    el.app.classList.add('shake'); setTimeout(() => el.app.classList.remove('shake'), 600);
    el.breachText.textContent = 'CONTAINMENT BREACH'; el.breachText.style.opacity = '1';
    sysLog(`✖ ${e.def.name} BREACHED CONTAINMENT.`, 'bad');
    setTimeout(() => endScreen(false, e), 1400);
  }

  function winGame(kind) {
    G.phase = 'ended'; G.paused = true; G.result = 'won';
    AUDIO.setAlarm(false);
    if (G.night < MAX_NIGHT) maxUnlocked = Math.max(maxUnlocked, G.night + 1);
    endScreen(true, null, kind);
  }

  function endScreen(won, e, kind) {
    const campaignDone = won && G.night >= MAX_NIGHT;
    el.endTitle.textContent = won ? (campaignDone ? 'WING SECURED — CAMPAIGN CLEAR' : 'NIGHT CLEARED') : 'FACILITY LOST';
    el.endTitle.className = won ? 'win' : 'lost';
    if (won) {
      el.endMsg.textContent = campaignDone
        ? 'Three nights held. Every entity still answers to you. For now.'
        : (kind === 'secured' ? 'Every entity re-contained. The wing is yours.' : 'You held the wing until 06:00. Shift complete.');
    } else {
      el.endMsg.textContent = 'You were overrun. Facility lost.';
    }
    const contained = G.entities.filter((x) => x.contained).length;
    const survivedMin = Math.floor((G.elapsed / G.shift) * C.IN_GAME_HOURS * 60);
    const stable = G.entities.filter((x) => !x.contained && x.agit < 40).length;
    el.endStats.innerHTML =
      `<li>Night: <b>${G.night}</b> · Clearance: <b>${DIFFICULTIES[G.diff].label}</b></li>` +
      `<li>Time held: <b>${Math.floor(survivedMin / 60)}h ${survivedMin % 60}m</b> of the shift</li>` +
      `<li>Entities re-contained by TMF: <b>${contained} / ${MONSTERS.length}</b></li>` +
      (won ? `<li>Entities still stable at clock-out: <b>${stable}</b></li>`
           : `<li>Lost to: <b>${e ? e.def.name : 'containment breach'}</b></li>`);

    // end-screen art: the control room at dawn, or bathed in red with the
    // entity that broke out shown on the card
    el.oEnd.classList.toggle('won', won);
    el.oEnd.classList.toggle('lost', !won);
    el.endImg.src = won ? ART.manager : (e ? ART.frames(e.def.id).agit : ART.breach);
    el.endImg.alt = won ? 'The Manager' : (e ? e.def.name : 'Containment breach');

    // next-night button
    if (won && !campaignDone) {
      el.btnNextNight.style.display = '';
      el.btnNextNight.textContent = `PROCEED TO ${NIGHTS[G.night + 1].label} ▸`;
    } else {
      el.btnNextNight.style.display = 'none';
    }
    el.oEnd.classList.add('show');
  }

  /* ----------------------------- loop ----------------------------- */
  let last = performance.now();
  function frame(t) {
    const dt = Math.min((t - last) / 1000, 0.1);
    last = t;
    if (G && G.phase === 'playing') {
      if (G.cutscene) updateCutscene(dt);
      else if (!G.paused) simulate(dt);
    }
    if (G) render();
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);

  /* ----------------------------- title chips ----------------------------- */
  function buildTitleChips() {
    el.nightChips.innerHTML = '';
    for (let n = 1; n <= MAX_NIGHT; n++) {
      const locked = n > maxUnlocked;
      const c = document.createElement('button');
      c.className = 'chip' + (n === selectedNight ? ' sel' : '') + (locked ? ' locked' : '');
      c.textContent = locked ? `NIGHT ${n} 🔒` : `NIGHT ${n}`;
      if (!locked) c.addEventListener('click', () => { selectedNight = n; buildTitleChips(); });
      el.nightChips.appendChild(c);
    }
    el.diffChips.innerHTML = '';
    Object.values(DIFFICULTIES).forEach((d) => {
      const c = document.createElement('button');
      c.className = 'chip' + (d.key === selectedDiff ? ' sel' : '');
      c.textContent = d.label;
      c.addEventListener('click', () => { selectedDiff = d.key; buildTitleChips(); });
      el.diffChips.appendChild(c);
    });
    el.diffDesc.textContent = DIFFICULTIES[selectedDiff].desc;
  }

  function showTitle() {
    el.oEnd.classList.remove('show');
    buildTitleChips();
    el.oTitle.classList.add('show');
  }

  /* ----------------------------- lineup / case files ----------------------------- */
  function portrait(m, cls) {
    const f = ART.frames(m.id);
    return `<div class="${cls}"><img class="px" src="${f.calm}" alt="${m.name}" loading="lazy">` +
      `<img class="px agit" src="${f.agit}" alt="" loading="lazy"></div>`;
  }

  function buildLineup() {
    el.lineup.innerHTML = '';
    MONSTERS.forEach((m) => {
      const d = document.createElement('button');
      d.className = 'lcard';
      d.title = `${m.name} — open dossier`;
      d.innerHTML = portrait(m, 'limg') + `<div class="lname">${m.name}<span>${m.dangerLabel}</span></div>`;
      d.addEventListener('click', () => openFiles('dossier'));
      el.lineup.appendChild(d);
    });
  }

  function buildDossiers() {
    el.dossierGrid.innerHTML = '';
    MONSTERS.forEach((m) => {
      const d = document.createElement('div');
      d.className = 'dcard';
      d.innerHTML = portrait(m, 'dimg') +
        `<div class="dinfo"><div class="dname">${m.name}</div>` +
        `<div class="dmeta">${m.cam} · ${m.location} · DANGER ${m.dangerLabel}</div>` +
        `<p>${m.blurb}</p><div class="dcalm">▸ CALM: ${m.calming}</div></div>`;
      el.dossierGrid.appendChild(d);
    });
  }

  function selectTab(name) {
    document.querySelectorAll('.tab').forEach((b) => b.classList.toggle('sel', b.dataset.tab === name));
    document.querySelectorAll('.tab-body').forEach((b) => b.classList.toggle('hidden', b.dataset.body !== name));
  }

  function openFiles(tab) {
    if (G && G.phase === 'playing') G.paused = true;
    selectTab(tab || 'book');
    el.oBook.classList.add('show');
  }

  /* ----------------------------- boot ----------------------------- */
  let bootTimer = null, bootDone = false;
  function runBoot() {
    let i = 0, txt = '';
    const step = () => {
      if (bootDone) return;
      if (i < BOOT_LINES.length) {
        txt += BOOT_LINES[i] + '\n';
        el.bootText.textContent = txt;
        const blank = BOOT_LINES[i] === '';
        i++;
        bootTimer = setTimeout(step, blank ? 110 : rand(70, 150));
      } else {
        bootTimer = setTimeout(finishBoot, 650);
      }
    };
    step();
  }
  function finishBoot() {
    if (bootDone) return;
    bootDone = true;
    if (bootTimer) clearTimeout(bootTimer);
    el.oBoot.classList.remove('show');
    showTitle();
  }

  /* ----------------------------- wiring ----------------------------- */
  function start() {
    AUDIO.init(); AUDIO.setMuted(AUDIO.muted);
    newGame(selectedNight, selectedDiff);
    AUDIO.setAudioMode(G.controls.audio);
    el.oTitle.classList.remove('show');
  }

  el.handbookText.textContent = HANDBOOK;
  buildLineup();
  buildDossiers();
  el.oBoot.addEventListener('click', finishBoot);

  $('#btnStart').addEventListener('click', start);
  $('#btnReadFirst').addEventListener('click', () => openFiles('dossier'));
  $('#btnCloseBook').addEventListener('click', () => {
    el.oBook.classList.remove('show');
    if (G && G.phase === 'playing') G.paused = false;
  });
  document.querySelectorAll('.tab').forEach((b) => b.addEventListener('click', () => selectTab(b.dataset.tab)));
  el.btnHandbook.addEventListener('click', () => canAct() && openFiles('book'));

  el.btnRestart.addEventListener('click', () => { el.oEnd.classList.remove('show'); newGame(G.night, G.diff); AUDIO.setAudioMode(G.controls.audio); });
  el.btnNextNight.addEventListener('click', () => { const n = G.night + 1; el.oEnd.classList.remove('show'); newGame(n, G.diff); AUDIO.setAudioMode(G.controls.audio); });
  el.btnToTitle.addEventListener('click', () => { G = null; showTitle(); });

  el.btnLights.addEventListener('click', () => canAct() && cycleLights());
  el.btnAudio.addEventListener('click', () => canAct() && cycleAudio());
  el.btnVents.addEventListener('click', () => canAct() && toggleVents());
  el.btnLog.addEventListener('click', () => canAct() && doLog());
  el.btnTMF.addEventListener('click', () => canAct() && deployTMF());
  el.btnPanic.addEventListener('click', () => canAct() && deployPanic());

  el.soundToggle.addEventListener('click', () => {
    AUDIO.init(); AUDIO.setMuted(!AUDIO.muted);
    el.soundToggle.textContent = AUDIO.muted ? '🔇' : '🔊';
  });

  window.addEventListener('keydown', (ev) => {
    if (!bootDone && (ev.key === 'Enter' || ev.key === ' ' || ev.key === 'Escape')) { finishBoot(); return; }
    if (ev.key === 'Escape' && el.oBook.classList.contains('show')) { $('#btnCloseBook').click(); return; }
    if (!canAct() || el.oBook.classList.contains('show')) return;
    const k = ev.key.toLowerCase();
    if (k >= '1' && k <= '6') setCam(+k - 1);
    else if (k === 'l') cycleLights();
    else if (k === 'a') cycleAudio();
    else if (k === 'v') toggleVents();
    else if (k === ' ') { ev.preventDefault(); doLog(); }
    else if (k === 't') deployTMF();
    else if (k === 'p') deployPanic();
    else if (k === 'h') openFiles('book');
  });

  // kick off the boot sequence
  runBoot();
})();
