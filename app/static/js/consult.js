/* Consultation flow: the robot (Nalo) asks one question at a time; the agent analyses; a printable note is built.
   Privacy: the patient's NAME stays in this browser tab only. It is never sent to the server. */
(function () {
  var NA = window.NA, h = NA.h;
  var main = document.getElementById('main'), robot = document.getElementById('robot');
  var sayEl = document.getElementById('say'), srEl = document.getElementById('say-sr'), answer = document.getElementById('answer');
  var haveEl = document.getElementById('chips'), dotsEl = document.getElementById('dots'), traceEl = document.getElementById('trace');
  var noteEl = document.getElementById('note'), talk = document.getElementById('talk');
  var saveHistory = main.dataset.saveHistory === 'true', maxChars = parseInt(main.dataset.max, 10) || 1500;
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  var patient, sessionId, profileSent, busy, typer, stepIdx, firstProblem, extras;
  var REPORT_TYPES = ['answer', 'urgent', 'insufficient', 'blocked'];

  /* ---------------- robot ---------------- */
  function mood(name, on) { robot.classList[on ? 'add' : 'remove'](name); }
  function speak(text) {
    clearInterval(typer); srEl.textContent = text; sayEl.textContent = '';
    if (reduce) { sayEl.textContent = text; return; }
    var i = 0, step = text.length > 140 ? 3 : 2; mood('talking', true);
    typer = setInterval(function () { i += step; sayEl.textContent = text.slice(0, i); if (i >= text.length) { clearInterval(typer); mood('talking', false); } }, 18);
  }

  /* ---------------- progress + collected chips ---------------- */
  var STEP_COUNT = 5;
  function dots(cur) {
    dotsEl.textContent = '';
    for (var i = 0; i <= STEP_COUNT; i++) dotsEl.appendChild(h('li', { class: i < cur ? 'done' : i === cur ? 'cur' : '' }));
    dotsEl.setAttribute('aria-label', 'Step ' + Math.min(cur + 1, STEP_COUNT + 1) + ' of ' + (STEP_COUNT + 1));
  }
  function renderHave() {
    haveEl.textContent = '';
    if (patient.name) haveEl.appendChild(h('span', { text: patient.name }));
    if (patient.ageValue !== null) haveEl.appendChild(h('span', { text: patient.ageValue + ' ' + patient.ageUnit }));
    if (patient.sex) haveEl.appendChild(h('span', { text: patient.sex }));
    patient.conditions.forEach(function (c) { haveEl.appendChild(h('span', { text: c })); });
  }

  /* ---------------- controls ---------------- */
  function clear() { answer.textContent = ''; }
  function errLine(msg) { var e = answer.querySelector('.err'); if (!e) { e = h('p', { class: 'err', role: 'alert' }); answer.appendChild(e); } e.textContent = msg || ''; }
  function backBtn() { return stepIdx > 0 && stepIdx <= 4 ? h('button', { class: 'link', type: 'button', text: '← Back', onclick: function () { go(stepIdx - 1); } }) : null; }

  function textControl(o) {
    clear();
    var el = o.multiline ? h('textarea', { class: 'inp', maxlength: String(o.max || maxChars), placeholder: o.ph, 'aria-label': o.label || o.ph, rows: '3' })
                         : h('input', { class: 'inp', type: 'text', maxlength: String(o.max || 60), placeholder: o.ph, 'aria-label': o.label || o.ph, autocomplete: 'off' });
    var send = h('button', { class: 'go', type: 'button', text: o.button || 'Send' });
    function submit() { var v = el.value.trim(); if (!v && !o.allowEmpty) { errLine('Please type something first.'); return; } o.onSubmit(v); }
    send.addEventListener('click', submit);
    el.addEventListener('keydown', function (e) { if (e.key === 'Enter' && (!o.multiline || !e.shiftKey)) { e.preventDefault(); submit(); } });
    answer.appendChild(h('div', { class: 'row' }, el, o.multiline ? null : send));
    if (o.multiline) answer.appendChild(h('div', { class: 'row' }, send));
    var extra = h('div', { class: 'row' });
    if (o.skip) extra.appendChild(h('button', { class: 'link', type: 'button', text: o.skip, onclick: function () { o.onSubmit(''); } }));
    (o.quick || []).forEach(function (q) { extra.appendChild(h('button', { class: 'opt', type: 'button', text: q, onclick: function () { o.onQuick ? o.onQuick(q) : o.onSubmit(q); } })); });
    var b = backBtn(); if (b) extra.appendChild(b);
    answer.appendChild(extra);
    setTimeout(function () { el.focus(); }, 50);
  }
  function choiceControl(options, onPick) {
    clear();
    answer.appendChild(h('div', { class: 'opts' }, options.map(function (o) { return h('button', { class: 'opt', type: 'button', text: o, onclick: function () { onPick(o); } }); })));
    var b = backBtn(); if (b) answer.appendChild(h('div', { class: 'row' }, b));
  }
  function multiControl(options, onDone) {
    clear(); var sel = [];
    var box = h('div', { class: 'opts' }, options.map(function (o) {
      var btn = h('button', { class: 'opt', type: 'button', 'aria-pressed': 'false', text: o });
      btn.addEventListener('click', function () { var i = sel.indexOf(o); if (i >= 0) sel.splice(i, 1); else sel.push(o); btn.setAttribute('aria-pressed', i >= 0 ? 'false' : 'true'); });
      return btn;
    }));
    answer.appendChild(box);
    var row = h('div', { class: 'row' }, h('button', { class: 'go', type: 'button', text: sel.length ? 'Continue' : 'Continue', onclick: function () { onDone(sel.slice()); } }),
      h('button', { class: 'link', type: 'button', text: 'None of these', onclick: function () { onDone([]); } }));
    var b = backBtn(); if (b) row.appendChild(b); answer.appendChild(row);
  }
  function ageControl(onDone) {
    clear();
    var num = h('input', { class: 'inp', type: 'number', min: '0', max: '120', inputmode: 'numeric', placeholder: 'Age', 'aria-label': 'Age' });
    var unit = h('select', { class: 'inp', 'aria-label': 'Age unit' }, h('option', { value: 'years', text: 'years' }), h('option', { value: 'months', text: 'months (babies)' }));
    var send = h('button', { class: 'go', type: 'button', text: 'Next' });
    function submit() {
      var v = parseFloat(num.value);
      if (isNaN(v) || v < 0) return errLine('Please enter your age as a number.');
      if (unit.value === 'years' && v > 120) return errLine('Please enter an age up to 120.');
      if (unit.value === 'months' && v > 35) return errLine('For more than 35 months, please choose years.');
      onDone(Math.floor(v), unit.value);
    }
    send.addEventListener('click', submit); num.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); submit(); } });
    answer.appendChild(h('div', { class: 'row' }, num, unit, send));
    var b = backBtn(); if (b) answer.appendChild(h('div', { class: 'row' }, b));
    setTimeout(function () { num.focus(); }, 50);
  }

  /* ---------------- intake steps ---------------- */
  function go(i) {
    stepIdx = i; dots(i); renderHave();
    var first = patient.name ? ', ' + patient.name : '';
    if (i === 0) {
      speak("Hi, I'm Nalo, your health information robot. What's your name? You can skip this."); mood('wave', true); setTimeout(function () { mood('wave', false); }, 2600);
      textControl({ ph: 'Your name (optional)', max: 40, skip: 'Skip', allowEmpty: true, onSubmit: function (v) { patient.name = v.replace(/[^\p{L}\p{M} .'-]/gu, '').slice(0, 40); go(1); } });
    } else if (i === 1) {
      speak('Nice to meet you' + first + '! How old are you?');
      ageControl(function (v, u) { patient.ageValue = v; patient.ageUnit = u; go(2); });
    } else if (i === 2) {
      speak('Thank you. What is your sex?');
      choiceControl(['Female', 'Male', 'Other', 'Prefer not to say'], function (o) { patient.sex = o === 'Prefer not to say' ? '' : o.toLowerCase(); if (patient.sex === 'male') patient.conditions = patient.conditions.filter(function (c) { return c !== 'pregnant'; }); go(3); });
    } else if (i === 3) {
      speak('Does any of this apply to you? Pick all that fit.');
      var opts = ['Diabetes', 'Asthma', 'Heart condition', 'Weakened immunity']; if (patient.sex !== 'male') opts.unshift('Pregnant');
      multiControl(opts, function (sel) { patient.conditions = sel.map(function (s) { return s.toLowerCase(); }); go(4); });
    } else if (i === 4) {
      speak('Now tell me: what is your problem or health issue? Describe it in your own words.');
      textControl({ ph: 'For example: I have had a sore throat and a mild fever since yesterday', multiline: true, button: 'Analyse', label: 'Describe your problem',
        onSubmit: function (v) { firstProblem = v; ask(v); } });
    }
  }

  /* ---------------- talking to the agent ---------------- */
  function serverProfile() {
    return { age_value: patient.ageValue, age_unit: patient.ageUnit, sex: patient.sex, conditions: patient.conditions };   // no name
  }
  function ensureSession() {
    if (sessionId) return Promise.resolve(sessionId);
    return NA.api('POST', '/api/sessions').then(function (r) { sessionId = r.id; return sessionId; });
  }
  function ask(text) {
    if (busy) return; busy = true; clear(); traceEl.hidden = true; stepIdx = 5;   // no Back button after analysis starts
    if (firstProblem && text !== firstProblem) extras.push(text);
    mood('thinking', true); speak('Let me look into that for you…'); dots(STEP_COUNT);
    var body = { text: text }; if (!profileSent) body.profile = serverProfile();
    ensureSession().then(function () { return NA.api('POST', '/api/sessions/' + sessionId + '/messages', body); })
      .then(function (p) { profileSent = true; return playTrace(p.trace).then(function () { mood('thinking', false); handle(p); }); })
      .catch(function (e) { mood('thinking', false); speak(e.message || 'Something went wrong.'); problemAgain(); })
      .then(function () { busy = false; });
  }
  function playTrace(trace) {
    traceEl.textContent = ''; if (!trace) return Promise.resolve();
    trace.forEach(function (t, i) { var li = h('li', { class: t.status }, h('span', { text: t.label }), h('span', { class: 'ms', text: t.ms + ' ms' })); li.style.setProperty('--i', i); traceEl.appendChild(li); });
    traceEl.hidden = false;
    return new Promise(function (res) { setTimeout(res, reduce ? 0 : trace.length * 90 + 350); });
  }
  function problemAgain() {
    textControl({ ph: 'Describe your problem or ask a health question', multiline: true, button: 'Send', onSubmit: function (v) { ask(v); } });
  }
  function handle(p) {
    traceEl.hidden = true;
    if (p.type === 'followup' && p.followup) {
      speak((p.message ? p.message + ' ' : '') + p.followup.question);
      textControl({ ph: 'Type your answer', max: 60, quick: p.followup.quick_replies, onSubmit: function (v) { ask(v); } }); return;
    }
    if (REPORT_TYPES.indexOf(p.type) >= 0) { showNote(p); return; }
    var say = [p.message].concat(p.notices || []).join(' ');
    speak(say + ' Tell me about any symptoms or health question when you are ready.'); problemAgain();
  }

  /* ---------------- the note ---------------- */
  function field(label, value, cls) { return h('div', { class: cls || '' }, h('span', { text: label }), h('b', { text: value || '—' })); }
  function citeLink(n) { return h('a', { class: 'cite', href: '#src-' + n, text: String(n), 'aria-label': 'Source ' + n }); }
  function today() { return new Date().toLocaleDateString(undefined, { day: '2-digit', month: 'short', year: 'numeric' }); }
  function refId() { var d = new Date(), pad = function (n) { return String(n).padStart(2, '0'); }; return 'NH-' + String(d.getFullYear()).slice(2) + pad(d.getMonth() + 1) + pad(d.getDate()) + '-' + Math.random().toString(36).slice(2, 6).toUpperCase(); }

  var LEVEL_ICON = { mild: '🟢', moderate: '🟡', severe: '🟠', emergency: '🔴' };

  function severityCard(sv) {
    var segs = [];
    for (var i = 1; i <= sv.max; i++) segs.push(h('i', { class: i <= sv.score ? 'on' : '' }));
    var card = h('div', { class: 'sev ' + sv.level, role: 'group', 'aria-label': 'Severity score ' + sv.score + ' out of ' + sv.max + ': ' + sv.label },
      h('div', { class: 'sev-top' },
        h('div', { class: 'sev-num' }, h('b', { text: String(sv.score) }), h('span', { text: '/' + sv.max })),
        h('div', { class: 'sev-txt' }, h('small', { text: 'Severity score' }), h('strong', { text: (LEVEL_ICON[sv.level] || '') + ' ' + sv.label }))),
      h('div', { class: 'sev-bar', 'aria-hidden': 'true' }, segs),
      h('p', { class: 'sev-adv', text: sv.advice }));
    if (sv.reasons && sv.reasons.length) {
      card.appendChild(h('p', { class: 'sev-why' }, h('b', { text: 'Why: ' }), document.createTextNode(sv.reasons.join(' '))));
    }
    card.appendChild(h('p', { class: 'sev-note', text: 'A simple guide based only on what you told me. It is not a diagnosis.' }));
    return card;
  }

  function listSection(sec, multi, cls, icon) {
    var ul = h('ul');
    sec.items.forEach(function (it) {
      var li = h('li');
      if (multi && it.topic) li.appendChild(h('span', { class: 'tg', text: it.topic }));
      li.appendChild(document.createTextNode(it.text));
      if (multi) (it.cites || []).forEach(function (n) { li.appendChild(citeLink(n)); });
      ul.appendChild(li);
    });
    return h('div', { class: 'n-sec ' + (cls || '') }, h('h3', { text: (icon ? icon + ' ' : '') + sec.heading }), ul);
  }

  function showNote(p, saved) {
    var st = p.state || {}, pt = patient || {};
    var ageTxt = pt.ageValue !== null && pt.ageValue !== undefined ? pt.ageValue + ' ' + pt.ageUnit : (st.age || '');
    var sexTxt = pt.sex || st.sex || '';
    var sv = p.severity || null, multi = (p.sources || []).length > 1;
    mood('alert', !!p.urgent);
    speak(p.urgent ? 'Please read the notice at the top first. ' + p.urgent.title + '.'
                   : sv ? 'Your note is ready' + (pt.name ? ', ' + pt.name : '') + '. Severity: ' + sv.label + '.'
                        : 'Your health information note is ready' + (pt.name ? ', ' + pt.name : '') + '.');
    clear(); dotsEl.textContent = ''; traceEl.hidden = true; talk.classList.add('done');

    var head = h('div', { class: 'n-head' },
      h('div', { class: 'brandline' }, h('img', { src: '/static/img/logo-mark.svg', alt: '' }), h('div', null, h('b', { text: 'Nalam' }), h('small', { text: 'HealthAgent AI' }))),
      h('div', { class: 'title' }, 'HEALTH NOTE', h('small', { text: today() + '  ·  Ref ' + refId() })));

    var body = h('div', { class: 'n-body' });
    var pat = h('div', { class: 'pat' }, field('Patient', pt.name || '—', 'wide'), field('Age', ageTxt), field('Sex', sexTxt));
    body.appendChild(pat);

    if (sv) body.appendChild(severityCard(sv));

    if (p.urgent) {
      var u = p.urgent, box = h('div', { class: 'alert' + (u.tier === 'urgent' ? ' urg' : ''), role: 'alert' }, h('h3', { text: '⚠ ' + u.title }), h('p', { text: u.body }), h('ul', null, u.actions.map(function (a) { return h('li', { text: a }); })));
      if (u.link) box.appendChild(h('p', null, h('a', { href: u.link.url, target: '_blank', rel: 'noopener noreferrer', text: u.link.label })));
      box.appendChild(h('p', { class: 'cav', text: u.caveat })); body.appendChild(box);
    }
    if (p.type === 'blocked' || p.type === 'insufficient') body.appendChild(h('div', { class: 'n-sec warn' }, h('h3', { text: p.type === 'blocked' ? 'This answer was blocked' : 'No matching trusted source' }), h('p', { text: p.message })));
    (p.notices || []).forEach(function (n) { body.appendChild(h('div', { class: 'n-sec warn' }, h('p', { text: n }))); });

    /* what the person told us: short */
    var told = h('div', { class: 'n-sec' }, h('h3', { text: 'What you told me' }));
    var chips = [];
    (st.symptoms || []).forEach(function (x) { chips.push(h('span', { text: x.label })); });
    if (st.duration && st.duration.text) chips.push(h('span', { class: 'soft', text: (/^(?:since|for|over|about|around)\b/i.test(st.duration.text) ? '' : 'for ') + st.duration.text }));
    if (st.severity && (st.severity.level || st.severity.text)) chips.push(h('span', { class: 'soft', text: st.severity.level || st.severity.text }));
    (st.context || []).forEach(function (c) { chips.push(h('span', { class: 'soft', text: c })); });
    told.appendChild(h('div', { class: 'symp' }, chips));
    if ((st.denied || []).length) told.appendChild(h('p', { class: 'small', text: 'You said no to: ' + st.denied.join(', ') + '.' }));
    if (chips.length || (st.denied || []).length) body.appendChild(told);

    var secs = {};
    (p.sections || []).forEach(function (sec) { if (sec.items && sec.items.length) secs[sec.kind] = sec; });
    if (secs.info) body.appendChild(listSection(secs.info, multi, 'short', '📋'));
    if (secs.warning_info) body.appendChild(listSection(secs.warning_info, multi, 'warn', '⚠'));
    if (secs.self_care) body.appendChild(listSection(secs.self_care, multi, 'tips', '🏠'));
    var severe = sv && (sv.level === 'severe' || sv.level === 'emergency');
    if (secs.seek_care) body.appendChild(listSection(secs.seek_care, multi, severe ? 'danger' : 'warn', '🩺'));
    if (secs.emergency) body.appendChild(listSection(secs.emergency, multi, 'danger', '🚨'));
    if (secs.gaps) body.appendChild(listSection(secs.gaps, false, 'warn', ''));

    if (p.sources && p.sources.length) {
      var srcs = h('div', { class: 'n-sec' }, h('h3', { text: '🔗 Where this comes from' }), h('ul', { class: 'srcl' }, p.sources.map(function (x) {
        return h('li', { id: 'src-' + x.n }, h('b', { text: x.n + '.' }), h('a', { href: x.url, target: '_blank', rel: 'noopener noreferrer', text: x.title }), h('span', { text: ' — ' + x.organization.replace(/\s*\(.*\)$/, '') }));
      })));
      if (p.sources.some(function (x) { return !x.verified; })) srcs.appendChild(h('p', { class: 'small', text: 'Short summaries written by this project. Open the link to read the full page.' }));
      body.appendChild(srcs);
    }
    var v = p.validation || {}, foot = h('div', { class: 'n-foot' },
      h('span', null, h('strong', { text: 'Not a diagnosis or prescription. ' }), 'No medicines or doses are given. A doctor or pharmacist can advise what is right for you.'),
      h('span', { text: p.limits }),
      h('span', { text: 'Safety checks: ' + (v.passed ? v.checks.length + ' of ' + v.checks.length + ' passed' : 'answer blocked') + '. Made automatically; not signed by a clinician.' }),
      h('div', { class: 'sign' }, h('span', { text: 'Notes' }), h('span', { text: 'Reviewed by a healthcare professional (optional)' })));

    noteEl.textContent = ''; noteEl.appendChild(head); noteEl.appendChild(body); noteEl.appendChild(foot); noteEl.hidden = false;
    var actions = h('div', { class: 'actions' },
      h('button', { class: 'go', type: 'button', text: 'Print / Save as PDF', onclick: function () { window.print(); } }),
      h('button', { class: 'go alt', type: 'button', text: 'New consultation', onclick: start }));
    var old = document.querySelector('.actions'); if (old) old.remove(); main.appendChild(actions);
    setTimeout(function () { noteEl.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' }); }, 120);
    if (saveHistory && !saved) loadSaved();
  }

  /* ---------------- saved notes (only when the user turned history on) ---------------- */
  function loadSaved() {
    if (!saveHistory) return; var list = document.getElementById('saved-list');
    NA.api('GET', '/api/sessions').then(function (rows) {
      list.textContent = ''; if (!rows.length) list.appendChild(h('button', { type: 'button', disabled: true, text: 'None yet' }));
      rows.forEach(function (r) { list.appendChild(h('button', { type: 'button', title: r.title, text: r.title, onclick: function () { openSaved(r.id); } })); });
    }).catch(function () {});
  }
  function openSaved(id) {
    NA.api('GET', '/api/sessions/' + id).then(function (d) {
      var last = d.messages.filter(function (m) { return m.payload && REPORT_TYPES.indexOf(m.payload.type) >= 0; }).pop();
      document.getElementById('menu').hidden = true; document.getElementById('menu-btn').setAttribute('aria-expanded', 'false');
      if (last) { patient = { name: '', ageValue: null, ageUnit: 'years', sex: '', conditions: [] }; talk.hidden = false; showNote(last.payload, true); }
    });
  }

  /* ---------------- menu ---------------- */
  var mbtn = document.getElementById('menu-btn'), menu = document.getElementById('menu');
  mbtn.addEventListener('click', function () { var open = menu.hidden; menu.hidden = !open; mbtn.setAttribute('aria-expanded', open ? 'true' : 'false'); if (open) loadSaved(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !menu.hidden) { menu.hidden = true; mbtn.setAttribute('aria-expanded', 'false'); mbtn.focus(); } });
  document.addEventListener('click', function (e) { if (!menu.hidden && !menu.contains(e.target) && e.target !== mbtn) { menu.hidden = true; mbtn.setAttribute('aria-expanded', 'false'); } });

  /* ---------------- start ---------------- */
  function start() {
    patient = { name: '', ageValue: null, ageUnit: 'years', sex: '', conditions: [] };
    sessionId = null; profileSent = false; busy = false; firstProblem = ''; extras = [];
    noteEl.hidden = true; noteEl.textContent = ''; var old = document.querySelector('.actions'); if (old) old.remove();
    mood('alert', false); mood('thinking', false); talk.hidden = false; talk.classList.remove('done'); window.scrollTo(0, 0); go(0);
  }
  start();
})();
