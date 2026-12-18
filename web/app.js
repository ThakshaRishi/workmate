/* WorkMate web client: voice capture, Job Card verification, offline buffering, ledger views. */
(() => {
  'use strict';
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const el = (tag, attrs = {}, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === false || v == null) continue;
      if (k === 'class') n.className = v;
      else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? '' : v);
    }
    for (const k of kids.flat()) n.append(k instanceof Node ? k : document.createTextNode(String(k ?? '')));
    return n;
  };
  const store = {
    get(k, d) { try { return localStorage.getItem(k) ?? d; } catch { return d; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode */ } },
  };
  const uid = () => (crypto.randomUUID ? crypto.randomUUID().replace(/-/g, '')
    : Date.now().toString(16) + Math.random().toString(16).slice(2, 14) + Math.random().toString(16).slice(2, 14));
  const money = (n) => '₹' + Number(n || 0).toLocaleString('en-IN');

  const state = { lang: store.get('wm_lang', 'ta'), langs: [], health: { asr: {} }, services: [], draft: null,
                  draftKey: null, rec: null, sr: null, tab: 'record' };
  const t = (k) => (window.I18N[state.lang] || {})[k] ?? window.I18N.en[k] ?? k;
  const langInfo = (c = state.lang) => state.langs.find((l) => l.code === c) || { bcp47: 'en-IN', samples: [] };

  // ---------------------------------------------------------------- API
  async function api(path, opts = {}) {
    const res = await fetch(path, opts);        // network failure throws TypeError (= offline)
    let body = null;
    try { body = await res.json(); } catch { /* no body */ }
    if (!res.ok) { const e = new Error('http'); e.status = res.status; e.detail = body && body.detail; throw e; }
    return body;
  }
  const post = (path, data) => api(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
  const errText = (e) => {
    const d = e && e.detail;
    if (typeof d === 'string') return d;
    if (d && d.message) return d.message;
    if (Array.isArray(d)) return d.map((x) => x.msg).join('; ');
    return t('server_error');
  };

  // ---------------------------------------------------------------- IndexedDB offline buffer (queue + drafts)
  const mem = { queue: new Map(), drafts: new Map() };
  let dbp = null;
  const openDb = () => dbp || (dbp = new Promise((res, rej) => {
    try {
      const r = indexedDB.open('workmate', 1);
      r.onupgradeneeded = () => { r.result.createObjectStore('queue', { keyPath: 'id' }); r.result.createObjectStore('drafts', { keyPath: 'id' }); };
      r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error);
    } catch (e) { rej(e); }
  }));
  const idb = async (s, mode, fn) => {
    const db = await openDb();
    return new Promise((res, rej) => { const tx = db.transaction(s, mode); const rq = fn(tx.objectStore(s));
      tx.oncomplete = () => res(rq ? rq.result : undefined); tx.onerror = tx.onabort = () => rej(tx.error); });
  };
  const dbPut = async (s, v) => { try { await idb(s, 'readwrite', (o) => o.put(v)); } catch { mem[s].set(v.id, v); } };
  const dbDel = async (s, id) => { try { await idb(s, 'readwrite', (o) => o.delete(id)); } catch { /* ignore */ } mem[s].delete(id); };
  const dbAll = async (s) => { let r = []; try { r = (await idb(s, 'readonly', (o) => o.getAll())) || []; } catch { /* ignore */ } return r.concat([...mem[s].values()]); };

  // ---------------------------------------------------------------- speech output
  function speak(text) {
    const bcp = langInfo().bcp47;
    if ('speechSynthesis' in window) {
      const v = speechSynthesis.getVoices().find((x) => x.lang.toLowerCase().startsWith(bcp.slice(0, 2).toLowerCase()));
      if (v) { const u = new SpeechSynthesisUtterance(text); u.voice = v; u.lang = v.lang; speechSynthesis.cancel(); speechSynthesis.speak(u); return; }
    }
    if (state.health.tts_server && navigator.onLine) {
      new Audio('/api/tts?' + new URLSearchParams({ text, lang: state.lang })).play().catch(() => {});
    }
  }

  // ---------------------------------------------------------------- i18n
  function applyI18n() {
    document.documentElement.lang = state.lang;
    $$('[data-i18n]').forEach((n) => { n.textContent = t(n.dataset.i18n); });
    $$('[data-i18n-ph]').forEach((n) => { n.placeholder = t(n.dataset.i18nPh); });
    setNet();
    renderSamples();
    $('#mic-label').textContent = state.rec ? t('recording') : t('tap_to_speak');
  }
  function setNet() {
    const n = $('#net'); const on = navigator.onLine;
    n.textContent = t(on ? 'online' : 'offline'); n.className = 'pill ' + (on ? 'ok' : 'off');
  }
  function renderSamples() {
    const box = $('#sample-chips'); box.replaceChildren();
    for (const s of langInfo().samples) {
      box.append(el('button', { class: 'chip', onclick: () => { $('#utterance').value = s; analyze(); } }, s));
    }
  }
  const showHint = (msg) => { const h = $('#hint'); h.hidden = !msg; h.textContent = msg || ''; };
  function toast(msg, speakIt) {
    const b = $('#toast'); b.hidden = false; b.replaceChildren(el('span', {}, '✓ ' + msg),
      el('button', { onclick: () => speak(msg) }, '🔊 ' + t('listen')));
    if (speakIt) speak(msg);
  }

  // ---------------------------------------------------------------- capture
  async function submit(item) {
    if (item.kind === 'audio') {
      const fd = new FormData();
      fd.append('audio', item.blob, 'clip.webm'); fd.append('client_tx_id', item.id); fd.append('language', item.language);
      return api('/api/transcribe', { method: 'POST', body: fd });
    }
    return post('/api/parse', { text: item.text, language: item.language, client_tx_id: item.id });
  }
  async function handleCapture(item) {
    showHint('');
    if (!navigator.onLine) return queue(item);
    try {
      const draft = await submit(item);
      showDraft(draft, item.id);
    } catch (e) {
      if (e instanceof TypeError) return queue(item);                    // network dropped: keep it for later
      if (e.status === 503 && e.detail && e.detail.code === 'asr_unavailable') { showHint(t('no_asr_hint')); return; }
      showHint(errText(e));
    }
  }
  async function queue(item) { await dbPut('queue', item); showHint(t('waiting_network')); renderQueue(); }
  const analyze = () => {
    const text = $('#utterance').value.trim();
    if (text) handleCapture({ id: uid(), kind: 'text', text, language: state.lang, created: Date.now() });
  };

  async function startRecording() {
    if (!navigator.mediaDevices || !window.MediaRecorder) { showHint(t('mic_denied')); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream); const chunks = [];
      rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
      rec.onstop = () => {
        stream.getTracks().forEach((x) => x.stop()); setRecording(false);
        handleCapture({ id: uid(), kind: 'audio', blob: new Blob(chunks, { type: rec.mimeType || 'audio/webm' }), language: state.lang, created: Date.now() });
      };
      rec.start(); state.rec = rec; setRecording(true);
    } catch { showHint(t('mic_denied')); }
  }
  function startBrowserSR() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return false;
    const r = new SR(); r.lang = langInfo().bcp47; r.interimResults = false; r.maxAlternatives = 1;
    r.onresult = (e) => { $('#utterance').value = e.results[0][0].transcript; analyze(); };
    r.onerror = (e) => showHint('Speech recognition: ' + e.error);
    r.onend = () => { state.sr = null; setRecording(false); };
    r.start(); state.sr = r; setRecording(true);
    return true;
  }
  function setRecording(on) {
    $('#mic').classList.toggle('rec', on); if (!on) { state.rec = null; }
    $('#mic-label').textContent = on ? t('recording') : t('tap_to_speak');
  }
  function toggleMic() {
    if (state.rec) { state.rec.stop(); return; }
    if (state.sr) { state.sr.stop(); return; }
    const serverOk = state.health.asr && state.health.asr.available;
    if ($('#use-browser-sr').checked || !serverOk) {
      if (startBrowserSR()) return;
      if (!serverOk) { showHint(t('no_asr_hint')); return; }
    }
    startRecording();
  }

  // ---------------------------------------------------------------- offline queue
  async function renderQueue() {
    const q = await dbAll('queue'); const dr = await dbAll('drafts');
    $('#queue-card').hidden = !(q.length || dr.length);
    const ul = $('#queue'); ul.replaceChildren();
    for (const it of q) {
      ul.append(el('li', {}, el('span', {}, '⏳ ', it.kind === 'text' ? it.text : '🎤 ' + new Date(it.created).toLocaleTimeString()),
        el('span', { class: 'muted' }, t('waiting_network'))));
    }
    for (const it of dr) {
      ul.append(el('li', {}, el('span', {}, '📝 ', it.draft.transcript),
        el('button', { class: 'primary', onclick: () => showDraft(it.draft, it.id, true) }, t('review'))));
    }
  }
  async function syncQueue() {
    if (!navigator.onLine) return;
    for (const it of (await dbAll('queue')).sort((a, b) => a.created - b.created)) {
      try { const draft = await submit(it); await dbPut('drafts', { id: it.id, draft, created: it.created }); await dbDel('queue', it.id); }
      catch (e) { if (e instanceof TypeError || e.status === 503) break; await dbDel('queue', it.id); }
    }
    renderQueue();
  }

  // ---------------------------------------------------------------- Job Card
  function showDraft(d, key, fromQueue = false) {
    state.draft = d; state.draftKey = key;
    if (fromQueue) dbPut('drafts', { id: key, draft: d, created: Date.now() });
    const card = $('#card'); card.hidden = false; card.replaceChildren();
    $('#toast').hidden = true;
    const intent = d.intent;
    card.append(el('div', { class: 'row between' },
      el('h3', {}, t('job_card')),
      el('span', { class: 'badge ' + (intent === 'QUERY' ? 'query' : intent === 'UNKNOWN' ? 'unknown' : '') }, t('intent_' + intent))));
    card.append(el('div', { class: 'heard' }, t('transcript') + ': “' + d.transcript + '”'));

    if (intent === 'QUERY') return renderAnswer(card, d);
    if (intent === 'UNKNOWN') {
      card.append(el('div', { class: 'hint' }, t('unknown_intent')),
        el('div', { class: 'row' },
          el('button', { onclick: () => showDraft({ ...d, intent: 'CREATE_JOB' }, key) }, t('intent_CREATE_JOB')),
          el('button', { onclick: () => showDraft({ ...d, intent: 'LOG_PAYMENT' }, key) }, t('intent_LOG_PAYMENT'))));
      return;
    }
    const s = d.slots, isJob = intent === 'CREATE_JOB';
    const f = {};
    const field = (name, label, type, value, extra = {}) => {
      f[name] = el('input', { type, value: value ?? '', ...extra });
      return el('label', { class: 'f ' + (extra.full ? 'full' : '') }, label, f[name]);
    };
    const dl = el('datalist', { id: 'svc-list' }, state.services.map((x) => el('option', { value: x.label })));
    const grid = el('div', { class: 'grid' },
      field('customer', t('customer') + ' — ' + t(d.customer_matched ? 'customer_known' : 'customer_new'), 'text', s.customer, { full: true }),
      field('phone', t('phone'), 'tel', s.phone || ''),
      ...(isJob ? [
        field('service', t('service'), 'text', s.service || '', { list: 'svc-list' }),
        field('parts', t('parts'), 'text', (s.parts || []).join(', ')),
        field('amount', t('amount'), 'number', s.amount ?? '', { min: 0, inputmode: 'numeric' }),
      ] : []),
      field('payment_amount', t('payment_amount'), 'number', s.payment_amount ?? '', { min: 0, inputmode: 'numeric' }));
    card.append(dl, grid);

    const required = () => ['customer', ...(isJob ? ['service', 'amount'] : ['payment_amount'])];
    const flag = () => required().forEach((n) => f[n].classList.toggle('missing', f[n].value.trim() === ''));
    Object.values(f).forEach((i) => i.addEventListener('input', flag)); flag();
    const msg = el('div', { class: 'hint', hidden: true });
    card.append(el('div', { class: 'muted', style: 'margin-top:8px' }, t('missing_hint')), msg,
      el('div', { class: 'row' },
        el('button', { class: 'primary', onclick: async () => {
          flag();
          if (required().some((n) => f[n].classList.contains('missing'))) { return; }
          const label = isJob ? f.service.value.trim() : '';
          const svc = state.services.find((x) => x.label === label);
          const body = {
            client_tx_id: d.client_tx_id || key || uid(), intent, customer: f.customer.value.trim(),
            phone: f.phone.value.trim() || null, service_id: isJob ? (svc ? svc.id : (label === s.service ? s.service_id : null)) : null,
            service_text: isJob ? label : null, parts: isJob ? f.parts.value.split(',').map((x) => x.trim()).filter(Boolean) : [],
            amount: isJob ? Number(f.amount.value) : null,
            payment_amount: f.payment_amount.value === '' ? null : Number(f.payment_amount.value),
            recurrence_days: isJob ? d.recurrence_days : null, language: d.language, transcript: d.transcript,
          };
          try {
            const out = await post('/api/confirm', body);
            card.hidden = true; card.replaceChildren(); $('#utterance').value = '';
            if (key) await dbDel('drafts', key);
            toast(out.reply, true); renderQueue(); refreshTab();
          } catch (e) { msg.hidden = false; msg.textContent = errText(e); }
        } }, t('confirm')),
        el('button', { class: 'danger', onclick: async () => { card.hidden = true; card.replaceChildren(); if (key) { await dbDel('drafts', key); renderQueue(); } } }, t('discard'))));
  }
  function renderAnswer(card, d) {
    const a = d.answer || { text: '' };
    card.append(el('p', { style: 'font-size:20px;margin:6px 0' }, a.text),
      el('div', { class: 'row' }, el('button', { class: 'primary', onclick: () => speak(a.text) }, '🔊 ' + t('listen'))));
    if (a.kind === 'DUES_LIST' && a.data && a.data.dues.length) {
      card.append(el('ul', { class: 'list' }, a.data.dues.map((r) =>
        el('li', {}, el('span', { class: 'who' }, r.customer.name), el('span', { class: 'amt owe' }, money(r.receivable))))));
    }
    if (a.kind === 'BALANCE' && a.data) {
      card.append(el('div', { class: 'muted' }, t('status') + ': ' + a.data.status_label));
    }
    speak(a.text);
  }

  // ---------------------------------------------------------------- views
  const empty = () => el('p', { class: 'muted' }, t('no_data'));
  const waBtn = (w) => el('a', { class: 'btn', href: w.link, target: '_blank', rel: 'noopener noreferrer',
                                 title: w.phone_missing ? t('phone_missing') : w.text }, '💬 ' + t('send_whatsapp'));

  async function loadDues() {
    const box = $('#dues'); box.replaceChildren();
    try {
      const { total, dues } = await api('/api/dues?lang=' + state.lang);
      if (!dues.length) { box.append(el('p', {}, t('no_dues'))); return; }
      box.append(el('div', { class: 'stats' }, el('div', { class: 'stat' }, el('b', {}, money(total)), el('span', {}, t('outstanding')))),
        el('div', { class: 'card' }, el('ul', { class: 'list' }, dues.map((r) =>
          el('li', {}, el('span', {}, el('span', { class: 'who' }, r.customer.name), el('span', { class: 'tag' }, r.status_label)),
            el('span', { class: 'row', style: 'margin:0' }, el('span', { class: 'amt owe' }, money(r.receivable)), waBtn(r.whatsapp)))))));
    } catch (e) { box.append(el('p', { class: 'muted' }, errText(e))); }
  }

  async function loadCustomers() {
    const box = $('#customers'); box.replaceChildren(); $('#cust-detail').hidden = true;
    try {
      const rows = await api('/api/customers?lang=' + state.lang + '&q=' + encodeURIComponent($('#cust-search').value));
      if (!rows.length) { box.append(empty()); return; }
      box.append(el('div', { class: 'card' }, el('ul', { class: 'list' }, rows.map((r) =>
        el('li', { style: 'cursor:pointer', onclick: () => loadDetail(r.customer.id) },
          el('span', {}, el('span', { class: 'who' }, r.customer.name), el('span', { class: 'tag' }, r.status_label)),
          el('span', { class: 'amt ' + (r.balance > 0 ? 'owe' : r.balance < 0 ? 'adv' : '') }, money(Math.abs(r.balance))))))));
    } catch (e) { box.append(el('p', { class: 'muted' }, errText(e))); }
  }
  async function loadDetail(id) {
    const box = $('#cust-detail'); box.hidden = false; box.replaceChildren();
    const d = await api(`/api/customers/${id}?lang=${state.lang}`); const s = d.summary;
    const phone = el('input', { type: 'tel', value: s.customer.phone || '' });
    box.append(el('h3', {}, s.customer.name), el('div', { class: 'stats' },
      ...[['total_charges', s.charges], ['payments', s.payments], ['balance', s.balance]].map(([k, v]) =>
        el('div', { class: 'stat' }, el('b', {}, money(v)), el('span', {}, t(k))))),
      el('div', { class: 'row' }, el('label', { class: 'f' }, t('phone'), phone),
        el('button', { onclick: async () => { await api('/api/customers/' + id, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ phone: phone.value }) }); loadDetail(id); } }, t('save'))),
      el('h3', {}, t('jobs')),
      d.jobs.length ? el('table', {}, d.jobs.map((j) => el('tr', { style: j.status === 'cancelled' ? 'opacity:.5;text-decoration:line-through' : '' },
        el('td', {}, j.date), el('td', {}, j.service, j.parts.length ? ' (' + j.parts.join(', ') + ')' : ''), el('td', { class: 'amt' }, money(j.amount)),
        el('td', {}, j.status === 'active' ? el('button', { class: 'danger', onclick: async () => { await post(`/api/jobs/${j.id}/cancel`, {}); loadDetail(id); loadCustomers(); } }, t('cancel_job')) : '')))) : empty(),
      el('h3', {}, t('payments')),
      d.payments.length ? el('table', {}, d.payments.map((p) => el('tr', {}, el('td', {}, p.date), el('td', { class: 'amt' }, money(p.amount))))) : empty());
    box.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  async function loadReminders() {
    const box = $('#reminders'); box.replaceChildren();
    try {
      const rows = await api('/api/reminders?lang=' + state.lang);
      if (!rows.length) { box.append(empty()); return; }
      box.append(el('div', { class: 'card' }, el('ul', { class: 'list' }, rows.map((r) =>
        el('li', {}, el('span', {}, el('span', { class: 'who' }, r.customer.name), el('span', { class: 'tag' }, r.service), el('span', { class: 'tag' }, t('due_on') + ' ' + r.due_date)),
          el('span', { class: 'row', style: 'margin:0' }, waBtn(r.whatsapp),
            el('button', { onclick: async () => { await post(`/api/reminders/${r.id}/status`, { status: 'done' }); loadReminders(); } }, t('mark_done'))))))));
    } catch (e) { box.append(el('p', { class: 'muted' }, errText(e))); }
  }

  async function loadSummary() {
    const m = $('#month'); if (!m.value) m.value = new Date().toISOString().slice(0, 7);
    const box = $('#summary'); box.replaceChildren();
    const s = await api('/api/summary?month=' + m.value);
    for (const [k, v] of [['total_charges', s.charges], ['total_collections', s.collected], ['outstanding', s.outstanding_total]]) {
      box.append(el('div', { class: 'stat' }, el('b', {}, money(v)), el('span', {}, t(k))));
    }
    box.append(el('div', { class: 'stat' }, el('b', {}, s.jobs), el('span', {}, t('jobs'))));
  }

  const loaders = { dues: loadDues, customers: loadCustomers, reminders: loadReminders, summary: loadSummary, record: renderQueue };
  const refreshTab = () => (loaders[state.tab] || (() => {}))();
  function setTab(name) {
    state.tab = name;
    $$('#tabs button').forEach((b) => b.classList.toggle('active', b.dataset.tab === name));
    $$('.tab').forEach((s) => s.classList.toggle('active', s.id === 'tab-' + name));
    refreshTab();
  }

  // ---------------------------------------------------------------- boot
  async function boot() {
    try { state.health = await api('/api/health'); } catch { /* server offline: UI still loads from cache */ }
    try { state.langs = await api('/api/languages'); } catch { state.langs = [{ code: 'en', native: 'English', bcp47: 'en-IN', samples: [] }]; }
    if (!state.langs.some((l) => l.code === state.lang)) state.lang = 'en';
    const sel = $('#lang');
    state.langs.forEach((l) => sel.append(el('option', { value: l.code }, l.native)));
    sel.value = state.lang;
    const loadServices = async () => { try { state.services = await api('/api/services?lang=' + state.lang); } catch { /* offline */ } };
    await loadServices();
    sel.addEventListener('change', async () => { state.lang = sel.value; store.set('wm_lang', state.lang); await loadServices(); applyI18n(); showHint(''); refreshTab(); });
    $('#tabs').addEventListener('click', (e) => e.target.dataset.tab && setTab(e.target.dataset.tab));
    $('#mic').addEventListener('click', toggleMic);
    $('#analyze').addEventListener('click', analyze);
    $('#utterance').addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); analyze(); } });
    $('#sync').addEventListener('click', syncQueue);
    $('#cust-search').addEventListener('input', loadCustomers);
    $('#month').addEventListener('change', loadSummary);
    $('#seed').addEventListener('click', async () => { await api('/api/demo/seed', { method: 'POST' }); refreshTab(); });
    window.addEventListener('online', () => { setNet(); syncQueue(); });
    window.addEventListener('offline', setNet);
    if ('speechSynthesis' in window) speechSynthesis.getVoices();
    if (!(state.health.asr && state.health.asr.available)) {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      $('#use-browser-sr').checked = !!SR;
      if (!SR) showHint(t('no_asr_hint'));
    }
    applyI18n(); renderQueue(); syncQueue();
  }
  boot();
})();
