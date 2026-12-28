
(function () {
  'use strict';

  /* ===== configuration ===== */

  var MODE = document.documentElement.getAttribute('data-mode') === 'blank' ? 'blank' : 'showcase';
  var STORE_KEY = MODE === 'blank' ? 'goodwork.blank.v1' : 'goodwork.showcase.v1';
  var MAX_NAME = 80;
  var MAX_CLIENT = 80;
  var MAX_NOTE = 240;
  var SOON_WINDOW = 5;
  var RING_R = 35;
  var RING_C = 2 * Math.PI * RING_R;

  var STATUS_NAMES = {
    'planning': 'Planning',
    'in-progress': 'In progress',
    'review': 'Needs review',
    'completed': 'Completed'
  };
  var STATUS_KEYS = Object.keys(STATUS_NAMES);
  var LIVE_STATUSES = ['planning', 'in-progress', 'review'];
  var CHECK_NAMES = [
    'Final content approved',
    'Mobile layout tested',
    'Links and forms tested',
    'Client sign-off received'
  ];
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  var SAMPLES = [
    {
      id: 'demo-spring-fundraiser',
      name: 'Spring fundraiser landing page',
      client: 'Harbor & Pine Community Fridge',
      shift: 11,
      status: 'in-progress',
      note: 'Gather the spring campaign copy and pick one strong hero photo.',
      checks: [true, true, false, false]
    },
    {
      id: 'demo-winter-concert',
      name: 'Winter concert ticket page',
      client: 'Foxglove Community Choir',
      shift: 0,
      status: 'planning',
      note: 'Confirm the venue details, then add a short note about tickets at the door.',
      checks: [false, false, false, false]
    },
    {
      id: 'demo-workshop-signup',
      name: 'Volunteer workshop sign-up',
      client: 'Hearthside Craft Collective',
      shift: 4,
      status: 'in-progress',
      note: 'Keep the form short and add a clear note about step-free access.',
      checks: [true, true, true, false]
    },
    {
      id: 'demo-donation-pass',
      name: 'Donation page accessibility pass',
      client: 'Larkspur Community Fridge',
      shift: -2,
      status: 'review',
      note: 'Check the mobile layout and confirm the donation link with the coordinator.',
      checks: [true, false, false, false]
    },
    {
      id: 'demo-handbook',
      name: 'Volunteer handbook microsite',
      client: 'Willow & Pine Cat Rescue',
      shift: -7,
      status: 'completed',
      note: 'Published the schedule and tested every sign-up link.',
      checks: [true, true, true, true]
    }
  ];

  var calmMotion = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

  /* ===== state ===== */

  var state = {
    items: [],
    view: 'all',
    sort: 'newest',
    editingId: null,
    confirmId: null,
    removed: null,
    storageOK: true,
    replayEntrance: true,
    urgentId: null,
    dialogId: null,
    dialogOpener: null
  };

  /* ===== element handles ===== */

  function byId(id) { return document.getElementById(id); }

  var form = byId('projectForm');
  var composer = byId('composer');
  var composerTitle = byId('composerTitle');
  var editChip = byId('editChip');
  var nameField = byId('projectName');
  var clientField = byId('client');
  var deadlineField = byId('deadline');
  var noteField = byId('note');
  var noteCount = byId('noteCount');
  var submitLabel = byId('submitLabel');
  var submitPlus = byId('submitPlus');
  var submitCheck = byId('submitCheck');
  var cancelEditBtn = byId('cancelEditBtn');
  var newProjectBtn = byId('newProjectBtn');
  var resetDemoBtn = byId('resetDemoBtn');
  var statusFieldset = byId('statusField');
  var statusError = byId('statusError');

  var statTotal = byId('statTotal');
  var statTotalSub = byId('statTotalSub');
  var statActive = byId('statActive');
  var statActiveSub = byId('statActiveSub');
  var statCompleted = byId('statCompleted');
  var statCompletedSub = byId('statCompletedSub');
  var meter = byId('meter');
  var meterFill = byId('meterFill');
  var meterValue = byId('meterValue');
  var countAll = byId('countAll');
  var countActive = byId('countActive');
  var countCompleted = byId('countCompleted');

  var boardTitle = byId('boardTitle');
  var boardCount = byId('boardCount');
  var sortSelect = byId('sortSelect');
  var filterBar = byId('filterBar');
  var undoBar = byId('undoBar');
  var undoCopy = byId('undoCopy');
  var undoBtn = byId('undoBtn');
  var dismissUndoBtn = byId('dismissUndoBtn');
  var listEl = byId('projectList');
  var emptyEl = byId('emptyBoard');
  var storageNotice = byId('storageNotice');
  var toast = byId('toast');
  var toastText = byId('toastText');

  var nextAction = byId('nextAction');
  var nextActionTitle = byId('nextActionTitle');
  var nextActionClient = byId('nextActionClient');
  var nextActionNote = byId('nextActionNote');
  var nextActionTiming = byId('nextActionTiming');
  var nextActionBtn = byId('nextActionBtn');

  var launchDialog = byId('launchDialog');
  var launchForm = byId('launchForm');
  var launchProjectName = byId('launchProjectName');
  var launchClientName = byId('launchClientName');
  var launchProgress = byId('launchProgress');
  var launchCancelBtn = byId('launchCancelBtn');
  var launchCloseBtn = byId('launchCloseBtn');
  var launchBoxes = Array.prototype.slice.call(document.querySelectorAll('input[name="launchCheck"]'));

  /* ===== calendar helpers ===== */

  function two(n) { return (n < 10 ? '0' : '') + n; }

  function isoOf(date) {
    return date.getFullYear() + '-' + two(date.getMonth() + 1) + '-' + two(date.getDate());
  }

  function dayFromToday(offset) {
    var now = new Date();
    return isoOf(new Date(now.getFullYear(), now.getMonth(), now.getDate() + offset));
  }

  function readDay(iso) {
    if (typeof iso !== 'string') { return null; }
    var parts = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
    if (!parts) { return null; }
    var y = Number(parts[1]);
    var m = Number(parts[2]);
    var d = Number(parts[3]);
    var built = new Date(y, m - 1, d);
    if (built.getFullYear() !== y || built.getMonth() !== m - 1 || built.getDate() !== d) { return null; }
    return built;
  }

  function isDay(iso) { return readDay(iso) !== null; }

  function daysFromToday(iso) {
    var day = readDay(iso);
    if (!day) { return null; }
    var now = new Date();
    var todayUtc = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
    var targetUtc = Date.UTC(day.getFullYear(), day.getMonth(), day.getDate());
    return Math.round((targetUtc - todayUtc) / 86400000);
  }

  function prettyDay(iso) {
    var day = readDay(iso);
    if (!day) { return ''; }
    var label = MONTHS[day.getMonth()] + ' ' + day.getDate();
    return day.getFullYear() === new Date().getFullYear() ? label : label + ', ' + day.getFullYear();
  }

  function prettyStamp(ms) {
    if (typeof ms !== 'number' || !isFinite(ms)) { return ''; }
    return prettyDay(isoOf(new Date(ms)));
  }

  function countWord(n, one, many) {
    return n + ' ' + (n === 1 ? one : (many || one + 's'));
  }

  /* ===== storage ===== */

  function testStorage() {
    var ok = true;
    try {
      var probe = 'goodwork.probe';
      window.localStorage.setItem(probe, '1');
      window.localStorage.removeItem(probe);
    } catch (err) {
      ok = false;
    }
    state.storageOK = ok;
    storageNotice.hidden = ok;
  }

  function flagsFrom(raw) {
    var out = [];
    for (var i = 0; i < CHECK_NAMES.length; i += 1) {
      out.push(Array.isArray(raw) && raw[i] === true);
    }
    return out;
  }

  function adopt(raw) {
    if (!raw || typeof raw !== 'object') { return null; }
    var name = typeof raw.name === 'string' ? raw.name.trim().slice(0, MAX_NAME) : '';
    if (!name) { return null; }
    var status = STATUS_KEYS.indexOf(raw.status) !== -1 ? raw.status : 'planning';
    var created = typeof raw.createdAt === 'number' && isFinite(raw.createdAt) ? raw.createdAt : Date.now();
    var updated = typeof raw.updatedAt === 'number' && isFinite(raw.updatedAt) ? raw.updatedAt : created;
    var resume = LIVE_STATUSES.indexOf(raw.resumeStatus) !== -1
      ? raw.resumeStatus
      : (status === 'completed' ? 'in-progress' : status);
    return {
      id: typeof raw.id === 'string' && raw.id ? raw.id : makeId(),
      name: name,
      client: typeof raw.client === 'string' ? raw.client.trim().slice(0, MAX_CLIENT) : '',
      deadline: isDay(raw.deadline) ? raw.deadline : '',
      status: status,
      note: typeof raw.note === 'string' ? raw.note.trim().slice(0, MAX_NOTE) : '',
      checks: flagsFrom(raw.checks),
      createdAt: created,
      updatedAt: updated,
      completedAt: status === 'completed'
        ? (typeof raw.completedAt === 'number' && isFinite(raw.completedAt) ? raw.completedAt : updated)
        : null,
      resumeStatus: resume
    };
  }

  function makeId() {
    try {
      if (window.crypto && typeof window.crypto.randomUUID === 'function') {
        return window.crypto.randomUUID();
      }
    } catch (err) { /* fall through */ }
    return 'gw-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
  }

  function hydrate(text) {
    if (!text) { return []; }
    var parsed;
    try { parsed = JSON.parse(text); } catch (err) { return []; }
    if (!Array.isArray(parsed)) { return []; }
    var seen = {};
    var list = [];
    for (var i = 0; i < parsed.length; i += 1) {
      var project = adopt(parsed[i]);
      if (project && !seen[project.id]) {
        seen[project.id] = true;
        list.push(project);
      }
    }
    return list;
  }

  function readStore() {
    if (!state.storageOK) { return []; }
    var text = null;
    try { text = window.localStorage.getItem(STORE_KEY); } catch (err) { return []; }
    return hydrate(text);
  }

  function writeStore() {
    if (!state.storageOK) { return false; }
    try {
      window.localStorage.setItem(STORE_KEY, JSON.stringify(state.items));
      return true;
    } catch (err) {
      state.storageOK = false;
      storageNotice.hidden = false;
      return false;
    }
  }

  function buildSamples() {
    var base = Date.now();
    return SAMPLES.map(function (sample, index) {
      var stamp = base - index * 60000;
      var done = sample.status === 'completed';
      return {
        id: sample.id,
        name: sample.name,
        client: sample.client,
        deadline: dayFromToday(sample.shift),
        status: sample.status,
        note: sample.note,
        checks: sample.checks.slice(),
        createdAt: stamp,
        updatedAt: stamp,
        completedAt: done ? base - 6 * 86400000 : null,
        resumeStatus: done ? 'in-progress' : sample.status
      };
    });
  }

  function bootItems() {
    if (MODE === 'showcase') {
      if (!state.storageOK) {
        state.items = buildSamples();
        return;
      }
      var text;
      try {
        text = window.localStorage.getItem(STORE_KEY);
      } catch (err) {
        state.storageOK = false;
        storageNotice.hidden = false;
        state.items = buildSamples();
        return;
      }
      if (text === null) {
        state.items = buildSamples();
        writeStore();
      } else {
        state.items = hydrate(text);
      }
      return;
    }
    state.items = readStore();
  }

  /* ===== derived values ===== */

  function find(id) {
    for (var i = 0; i < state.items.length; i += 1) {
      if (state.items[i].id === id) { return state.items[i]; }
    }
    return null;
  }

  function isLive(project) { return project.status !== 'completed'; }

  function passesView(project) {
    if (state.view === 'active') { return isLive(project); }
    if (state.view === 'completed') { return !isLive(project); }
    return true;
  }

  function byName(a, b) {
    return a.name.localeCompare(b.name, 'en', { sensitivity: 'base', numeric: true });
  }

  function visibleItems() {
    var list = state.items.filter(passesView);
    var mode = state.sort;
    list.sort(function (a, b) {
      if (mode === 'deadline') {
        var aDone = a.status === 'completed' ? 1 : 0;
        var bDone = b.status === 'completed' ? 1 : 0;
        if (aDone !== bDone) { return aDone - bDone; }
        var aDay = a.deadline || '9999-12-31';
        var bDay = b.deadline || '9999-12-31';
        if (aDay !== bDay) { return aDay < bDay ? -1 : 1; }
        return byName(a, b);
      }
      if (mode === 'name') {
        return byName(a, b) || (b.createdAt - a.createdAt);
      }
      return (b.createdAt - a.createdAt) || byName(a, b);
    });
    return list;
  }

  function readyCount(project) {
    var total = 0;
    for (var i = 0; i < project.checks.length; i += 1) {
      if (project.checks[i] === true) { total += 1; }
    }
    return total;
  }

  function overdueCount() {
    var total = 0;
    for (var i = 0; i < state.items.length; i += 1) {
      var p = state.items[i];
      if (isLive(p) && p.deadline) {
        var delta = daysFromToday(p.deadline);
        if (delta !== null && delta < 0) { total += 1; }
      }
    }
    return total;
  }

  function pickUrgent() {
    var live = state.items.filter(isLive);
    if (!live.length) { return null; }

    function rank(project) {
      if (!project.deadline) { return 3; }
      var delta = daysFromToday(project.deadline);
      if (delta === null) { return 3; }
      if (delta < 0) { return 0; }
      if (delta === 0) { return 1; }
      return 2;
    }

    live.sort(function (a, b) {
      var ra = rank(a);
      var rb = rank(b);
      if (ra !== rb) { return ra - rb; }
      var da = a.deadline ? daysFromToday(a.deadline) : Infinity;
      var db = b.deadline ? daysFromToday(b.deadline) : Infinity;
      if (da !== db) { return da - db; }
      if (a.createdAt !== b.createdAt) { return a.createdAt - b.createdAt; }
      return byName(a, b);
    });
    return live[0];
  }

  function timingOf(project) {
    if (!isLive(project)) {
      var stamp = prettyStamp(project.completedAt);
      return { text: stamp ? 'Completed ' + stamp : 'Completed', kind: 'done', glyph: 'check-circle' };
    }
    if (!project.deadline) { return { text: 'No deadline set', kind: 'neutral', glyph: 'calendar' }; }
    var delta = daysFromToday(project.deadline);
    if (delta === null) { return { text: 'No deadline set', kind: 'neutral', glyph: 'calendar' }; }
    if (delta < 0) { return { text: 'Overdue by ' + countWord(Math.abs(delta), 'day'), kind: 'overdue', glyph: 'alert' }; }
    if (delta === 0) { return { text: 'Due today', kind: 'soon', glyph: 'clock' }; }
    if (delta === 1) { return { text: 'Due tomorrow', kind: 'soon', glyph: 'clock' }; }
    return { text: 'Due in ' + delta + ' days', kind: delta <= SOON_WINDOW ? 'soon' : 'neutral', glyph: 'clock' };
  }

  function chipOf(project) {
    if (!project.deadline) { return { text: 'No deadline', cls: '', iso: '' }; }
    var label = prettyDay(project.deadline);
    if (!isLive(project)) { return { text: 'Was due ' + label, cls: 'is-done', iso: project.deadline }; }
    var delta = daysFromToday(project.deadline);
    if (delta !== null && delta < 0) { return { text: 'Due ' + label, cls: 'is-overdue', iso: project.deadline }; }
    if (delta !== null && delta <= SOON_WINDOW) { return { text: 'Due ' + label, cls: 'is-soon', iso: project.deadline }; }
    return { text: 'Due ' + label, cls: '', iso: project.deadline };
  }

  function toneOf(status) {
    if (status === 'in-progress') { return 'tone-progress'; }
    if (status === 'review') { return 'tone-review'; }
    if (status === 'completed') { return 'tone-done'; }
    return 'tone-planning';
  }

  /* ===== dom construction ===== */

  var SVG_NS = 'http://www.w3.org/2000/svg';

  function node(tag, className, text) {
    var made = document.createElement(tag);
    if (className) { made.className = className; }
    if (text !== undefined && text !== null) { made.textContent = text; }
    return made;
  }

  function glyph(name) {
    var svg = document.createElementNS(SVG_NS, 'svg');
    svg.setAttribute('class', 'icon');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');
    var use = document.createElementNS(SVG_NS, 'use');
    use.setAttribute('href', '#i-' + name);
    svg.appendChild(use);
    return svg;
  }

  function labelled(tag, className, label) {
    var made = node(tag, className);
    made.appendChild(glyph(label));
    return made;
  }

  function buildCard(project, index) {
    var item = node('li', 'project-card ' + toneOf(project.status));
    item.dataset.id = project.id;
    item.style.setProperty('--i', String(index));
    var titleId = 'card-title-' + index;
    item.setAttribute('aria-labelledby', titleId);

    if (state.confirmId === project.id) { item.classList.add('is-pending-delete'); }
    if (state.editingId === project.id) { item.classList.add('is-editing'); }

    var live = isLive(project);
    var timing = timingOf(project);
    var chip = chipOf(project);
    var ready = readyCount(project);

    var top = node('div', 'card-top');
    var pill = node('span', 'status-pill pill-' + project.status);
    pill.appendChild(node('span', 'pill-dot'));
    pill.setAttribute('aria-hidden', 'true');
    pill.appendChild(document.createTextNode(STATUS_NAMES[project.status]));
    top.appendChild(pill);

    var chipEl = node('span', 'deadline-chip' + (chip.cls ? ' ' + chip.cls : ''));
    chipEl.appendChild(glyph('calendar'));
    if (chip.iso) {
      var when = node('time');
      when.setAttribute('datetime', chip.iso);
      when.appendChild(node('span', '', chip.text));
      chipEl.appendChild(when);
    } else {
      chipEl.appendChild(node('span', '', chip.text));
    }
    top.appendChild(chipEl);
    item.appendChild(top);

    var title = node('h3', 'card-title', project.name);
    title.id = titleId;
    item.appendChild(title);

    var client = node('p', 'card-client');
    client.appendChild(glyph('building'));
    client.appendChild(node('span', 'sr-only', 'Nonprofit or client: '));
    client.appendChild(node('span', '', project.client || 'No client listed'));
    item.appendChild(client);

    if (project.note) { item.appendChild(node('p', 'card-note', project.note)); }

    var timingEl = node('p', 'timing timing-' + timing.kind);
    timingEl.appendChild(glyph(timing.glyph));
    timingEl.appendChild(node('span', '', timing.text));
    item.appendChild(timingEl);

    var launchRow = node('div', 'card-launch');
    var readiness = node('span', 'readiness' + (ready === 4 ? ' is-complete' : ''));
    readiness.setAttribute('role', 'img');
    readiness.setAttribute('aria-label', 'Launch checklist: ' + ready + ' of 4 complete');
    var segs = node('span', 'readiness-segs');
    segs.setAttribute('aria-hidden', 'true');
    for (var s = 0; s < project.checks.length; s += 1) {
      segs.appendChild(node('span', 'readiness-seg' + (project.checks[s] ? ' is-on' : '')));
    }
    readiness.appendChild(segs);
    var countEl = node('span', 'readiness-count', ready + '/4');
    countEl.setAttribute('aria-hidden', 'true');
    readiness.appendChild(countEl);
    launchRow.appendChild(readiness);

    var launchBtn = labelled('button', 'btn btn-small btn-launch', 'clipboard');
    launchBtn.type = 'button';
    launchBtn.setAttribute('data-action', 'launch');
    launchBtn.setAttribute('aria-label', 'Launch check: ' + project.name);
    launchBtn.appendChild(node('span', '', 'Launch check'));
    launchRow.appendChild(launchBtn);
    item.appendChild(launchRow);

    var actions = node('div', 'card-actions');
    if (state.confirmId === project.id) {
      actions.classList.add('is-confirming');
      actions.setAttribute('role', 'group');
      actions.setAttribute('aria-label', 'Delete confirmation');
      actions.appendChild(node('p', 'confirm-copy', 'Delete this project?'));

      var yes = node('button', 'btn btn-small btn-danger', 'Delete project');
      yes.type = 'button';
      yes.setAttribute('data-action', 'confirm-delete');
      yes.setAttribute('aria-label', 'Confirm delete: ' + project.name);
      actions.appendChild(yes);

      var no = node('button', 'btn btn-small btn-outline', 'Keep it');
      no.type = 'button';
      no.setAttribute('data-action', 'cancel-delete');
      no.setAttribute('aria-label', 'Keep project: ' + project.name);
      actions.appendChild(no);
    } else {
      var toggle = labelled('button', 'btn btn-small btn-toggle', live ? 'check' : 'reopen');
      toggle.type = 'button';
      toggle.setAttribute('data-action', 'toggle');
      toggle.setAttribute('aria-label', (live ? 'Mark complete: ' : 'Reopen: ') + project.name);
      toggle.appendChild(node('span', '', live ? 'Complete' : 'Reopen'));
      actions.appendChild(toggle);

      var edit = labelled('button', 'btn btn-small btn-outline', 'edit');
      edit.type = 'button';
      edit.setAttribute('data-action', 'edit');
      edit.setAttribute('aria-label', 'Edit: ' + project.name);
      edit.appendChild(node('span', '', 'Edit'));
      actions.appendChild(edit);

      var ask = labelled('button', 'btn btn-small btn-ghost btn-delete', 'trash');
      ask.type = 'button';
      ask.setAttribute('data-action', 'ask-delete');
      ask.setAttribute('aria-label', 'Delete: ' + project.name);
      ask.appendChild(node('span', '', 'Delete'));
      actions.appendChild(ask);
    }
    item.appendChild(actions);

    return item;
  }

  function buildEmpty() {
    var box = node('div', 'empty-mark');
    box.setAttribute('aria-hidden', 'true');
    box.innerHTML = '<svg viewBox="0 0 120 84" fill="none" focusable="false">' +
      '<rect x="34" y="6" width="56" height="66" rx="12" fill="#dcef9a" opacity=".75"/>' +
      '<rect x="22" y="14" width="56" height="66" rx="12" fill="#fffdf8" stroke="#c3cbc0" stroke-width="2"/>' +
      '<rect x="34" y="29" width="28" height="6" rx="3" fill="#174c3a"/>' +
      '<rect x="34" y="43" width="32" height="4" rx="2" fill="#d9ded2"/>' +
      '<rect x="34" y="53" width="20" height="4" rx="2" fill="#d9ded2"/>' +
      '<circle cx="84" cy="66" r="14" fill="#ef6a4c"/>' +
      '<path d="M84 60v12M78 66h12" stroke="#fffdf8" stroke-width="3" stroke-linecap="round"/>' +
      '</svg>';
    var parts = [box];

    if (state.items.length === 0) {
      parts.push(node('h3', '', 'A blank workspace'));
      parts.push(node('p', '', 'Add your first nonprofit website project, or load five fictional examples to look around.'));
      var fresh = node('div', 'empty-actions');
      var addFirst = labelled('button', 'btn btn-primary', 'plus');
      addFirst.type = 'button';
      addFirst.setAttribute('data-empty', 'new');
      addFirst.appendChild(node('span', '', 'Add a project'));
      var loadFirst = labelled('button', 'btn btn-outline', 'layers');
      loadFirst.type = 'button';
      loadFirst.setAttribute('data-empty', 'samples');
      loadFirst.appendChild(node('span', '', 'Load example projects'));
      fresh.appendChild(addFirst);
      fresh.appendChild(loadFirst);
      parts.push(fresh);
      return parts;
    }

    var message = 'No projects match this view. Try another filter or add a project.';
    if (state.view === 'active') { message = 'No active projects right now. Everything on the board is wrapped up.'; }
    if (state.view === 'completed') { message = 'Nothing completed yet. Finish a project and it will show up here.'; }
    parts.push(node('h3', '', 'Nothing in this view'));
    parts.push(node('p', '', message));
    var choices = node('div', 'empty-actions');
    var showAll = node('button', 'btn btn-primary', 'Show all projects');
    showAll.type = 'button';
    showAll.setAttribute('data-empty', 'all');
    var addMore = labelled('button', 'btn btn-outline', 'plus');
    addMore.type = 'button';
    addMore.setAttribute('data-empty', 'new');
    addMore.appendChild(node('span', '', 'Add a project'));
    choices.appendChild(showAll);
    choices.appendChild(addMore);
    parts.push(choices);
    return parts;
  }

  /* ===== painting ===== */

  function paintSummary() {
    var total = state.items.length;
    var done = 0;
    for (var i = 0; i < total; i += 1) {
      if (state.items[i].status === 'completed') { done += 1; }
    }
    var active = total - done;
    var overdue = overdueCount();
    var percent = total === 0 ? 0 : Math.round((done / total) * 100);

    statTotal.textContent = String(total);
    statActive.textContent = String(active);
    statCompleted.textContent = String(done);

    statTotalSub.textContent = total === 0 ? 'Nothing on the board yet' : 'On the board';
    if (total === 0) {
      statActiveSub.textContent = 'No active work';
    } else if (active === 0) {
      statActiveSub.textContent = 'Everything wrapped up';
    } else if (overdue > 0) {
      statActiveSub.textContent = countWord(overdue, 'project') + ' overdue';
    } else {
      statActiveSub.textContent = active === 1 ? '1 in motion' : active + ' in motion';
    }
    statCompletedSub.textContent = done === 0 ? 'None wrapped up yet' : done + ' of ' + total + ' wrapped up';

    meterValue.textContent = percent + '%';
    meterFill.style.strokeDashoffset = String(RING_C * (1 - percent / 100));
    meter.setAttribute('aria-valuenow', String(percent));
    meter.setAttribute('aria-valuetext', done + ' of ' + total + ' ' + (total === 1 ? 'project' : 'projects') + ' completed, ' + percent + ' percent');

    countAll.textContent = String(total);
    countActive.textContent = String(active);
    countCompleted.textContent = String(done);
  }

  function paintUrgent() {
    var project = pickUrgent();
    state.urgentId = project ? project.id : null;
    if (!project) {
      nextAction.hidden = true;
      nextActionBtn.setAttribute('aria-label', 'Open launch check');
      return;
    }
    var timing = timingOf(project);
    nextAction.hidden = false;
    nextActionTitle.textContent = project.name;
    nextActionClient.textContent = project.client || 'No client listed';
    nextActionNote.textContent = project.note || '';
    nextActionNote.hidden = !project.note;
    nextActionTiming.textContent = timing.text;
    nextActionTiming.className = 'next-action-timing timing-' + timing.kind;
    nextActionBtn.setAttribute('aria-label', 'Open launch check for ' + project.name);
  }

  function paintList() {
    var visible = visibleItems();
    var total = state.items.length;
    var entering = state.replayEntrance && visible.length > 0;
    state.replayEntrance = false;

    listEl.textContent = '';
    emptyEl.textContent = '';

    if (visible.length === 0) {
      listEl.hidden = true;
      listEl.classList.remove('is-entering');
      emptyEl.hidden = false;
      buildEmpty().forEach(function (part) { emptyEl.appendChild(part); });
    } else {
      emptyEl.hidden = true;
      listEl.hidden = false;
      listEl.classList.toggle('is-entering', entering);
      var fragment = document.createDocumentFragment();
      for (var i = 0; i < visible.length; i += 1) {
        fragment.appendChild(buildCard(visible[i], i));
      }
      listEl.appendChild(fragment);
    }

    if (total === 0) {
      boardCount.textContent = '0 projects';
    } else if (state.view === 'all') {
      boardCount.textContent = countWord(total, 'project');
    } else {
      boardCount.textContent = visible.length + ' of ' + total + ' ' + (total === 1 ? 'project' : 'projects') + ' shown';
    }
  }

  function paintAll() {
    paintSummary();
    paintUrgent();
    paintList();
  }

  /* ===== focus helpers ===== */

  function cardButton(id, action) {
    var cards = listEl.querySelectorAll('.project-card');
    for (var i = 0; i < cards.length; i += 1) {
      if (cards[i].dataset.id === id) {
        return cards[i].querySelector('[data-action="' + action + '"]');
      }
    }
    return null;
  }

  function focusCard(id, action) {
    var target = cardButton(id, action);
    if (target) { target.focus(); return true; }
    return false;
  }

  function focusAnywhere() {
    var firstToggle = listEl.querySelector('[data-action="toggle"]');
    if (firstToggle) { firstToggle.focus(); return; }
    var firstEmpty = emptyEl.querySelector('button');
    if (firstEmpty) { firstEmpty.focus(); return; }
    boardTitle.focus();
  }

  /* ===== form ===== */

  function refreshNoteCount() {
    var length = noteField.value.length;
    noteCount.textContent = length + '/' + MAX_NOTE;
    noteCount.classList.toggle('is-near', length >= MAX_NOTE - 20);
  }

  function showFieldError(key, message) {
    if (key === 'status') {
      statusFieldset.classList.toggle('has-error', Boolean(message));
      statusError.textContent = message || '';
      statusError.hidden = !message;
      return;
    }
    var control = form.elements[key];
    var holder = byId(key + 'Error');
    if (!control || !holder) { return; }
    if (message) {
      control.setAttribute('aria-invalid', 'true');
      control.classList.add('is-invalid');
      holder.textContent = message;
      holder.hidden = false;
    } else {
      control.removeAttribute('aria-invalid');
      control.classList.remove('is-invalid');
      holder.textContent = '';
      holder.hidden = true;
    }
  }

  function wipeErrors() {
    ['projectName', 'client', 'deadline', 'note', 'status'].forEach(function (key) {
      showFieldError(key, '');
    });
  }

  function focusField(key) {
    if (key === 'status') {
      var first = form.querySelector('input[name="status"]');
      if (first) { first.focus(); }
      return;
    }
    var control = form.elements[key];
    if (control && typeof control.focus === 'function') { control.focus(); }
  }

  function syncComposer() {
    var editing = state.editingId !== null;
    composer.classList.toggle('is-editing', editing);
    composerTitle.textContent = editing ? 'Edit project' : 'Add a project';
    editChip.hidden = !editing;
    submitLabel.textContent = editing ? 'Save changes' : 'Add project';
    submitPlus.hidden = editing;
    submitCheck.hidden = !editing;
    cancelEditBtn.hidden = !editing;
  }

  function clearComposer() {
    state.editingId = null;
    state.confirmId = null;
    form.reset();
    deadlineField.value = dayFromToday(7);
    form.elements.status.value = 'planning';
    wipeErrors();
    refreshNoteCount();
    syncComposer();
  }

  function revealComposer() {
    try {
      composer.scrollIntoView({ behavior: calmMotion ? 'auto' : 'smooth', block: 'start' });
    } catch (err) {
      composer.scrollIntoView();
    }
  }

  function beginEdit(id) {
    var project = find(id);
    if (!project) { return; }
    state.editingId = id;
    state.confirmId = null;
    nameField.value = project.name;
    clientField.value = project.client;
    deadlineField.value = project.deadline || dayFromToday(7);
    form.elements.status.value = project.status;
    noteField.value = project.note;
    wipeErrors();
    refreshNoteCount();
    syncComposer();
    state.replayEntrance = false;
    paintList();
    revealComposer();
    nameField.focus({ preventScroll: true });
    try { nameField.setSelectionRange(nameField.value.length, nameField.value.length); } catch (err) { /* ignore */ }
  }

  /* ===== toast ===== */

  var toastTimer = null;
  var toastFade = null;

  function say(message) {
    window.clearTimeout(toastTimer);
    window.clearTimeout(toastFade);
    toastText.textContent = message;
    toast.hidden = false;
    window.requestAnimationFrame(function () { toast.classList.add('show'); });
    toastTimer = window.setTimeout(function () {
      toast.classList.remove('show');
      toastFade = window.setTimeout(function () { toast.hidden = true; }, 220);
    }, 3200);
  }

  /* ===== board actions ===== */

  function switchView(value) {
    state.view = value;
    var radio = filterBar.querySelector('input[name="view"][value="' + value + '"]');
    if (radio) { radio.checked = true; }
  }

  function toggleDone(id) {
    var project = find(id);
    if (!project) { return; }
    var now = Date.now();
    var message;
    if (project.status === 'completed') {
      project.status = LIVE_STATUSES.indexOf(project.resumeStatus) !== -1 ? project.resumeStatus : 'in-progress';
      project.completedAt = null;
      message = state.view === 'completed' ? 'Reopened. Moved to Active.' : 'Project reopened.';
    } else {
      project.resumeStatus = project.status;
      project.status = 'completed';
      project.completedAt = now;
      message = state.view === 'active' ? 'Marked complete. Moved to Completed.' : 'Marked complete.';
    }
    project.updatedAt = now;
    state.confirmId = null;
    if (state.editingId === id) { form.elements.status.value = project.status; }
    state.replayEntrance = false;
    writeStore();
    paintAll();
    if (!focusCard(id, 'toggle')) { focusAnywhere(); }
    say(message);
  }

  function requestDelete(id) {
    if (!find(id)) { return; }
    state.confirmId = id;
    state.replayEntrance = false;
    paintList();
    focusCard(id, 'cancel-delete');
  }

  function abandonDelete(id) {
    state.confirmId = null;
    state.replayEntrance = false;
    paintList();
    focusCard(id, 'ask-delete');
  }

  function commitDelete(id) {
    var index = -1;
    for (var i = 0; i < state.items.length; i += 1) {
      if (state.items[i].id === id) { index = i; break; }
    }
    if (index < 0) { return; }
    var gone = state.items.splice(index, 1)[0];
    state.removed = { project: gone, index: index };
    state.confirmId = null;
    if (state.editingId === id) { clearComposer(); }
    state.replayEntrance = false;
    writeStore();
    undoCopy.textContent = 'Deleted "' + gone.name + '".';
    undoBtn.setAttribute('aria-label', 'Undo delete: ' + gone.name);
    dismissUndoBtn.setAttribute('aria-label', 'Dismiss undo for ' + gone.name);
    undoBar.hidden = false;
    paintAll();
    undoBtn.focus();
  }

  function restoreDeleted() {
    if (!state.removed) { return; }
    var entry = state.removed;
    state.removed = null;
    undoBar.hidden = true;
    if (!find(entry.project.id)) {
      var at = Math.max(0, Math.min(entry.index, state.items.length));
      state.items.splice(at, 0, entry.project);
      if (!passesView(entry.project)) { switchView('all'); }
      state.replayEntrance = false;
      writeStore();
    }
    paintAll();
    if (!focusCard(entry.project.id, 'toggle')) { focusAnywhere(); }
    say('Project restored.');
  }

  function dropUndo() {
    state.removed = null;
    undoBar.hidden = true;
    boardTitle.focus();
  }

  function resetShowcase() {
    if (MODE !== 'showcase') { return; }
    state.removed = null;
    undoBar.hidden = true;
    clearComposer();
    state.items = buildSamples();
    switchView('all');
    state.sort = 'newest';
    sortSelect.value = 'newest';
    state.replayEntrance = true;
    writeStore();
    paintAll();
    resetDemoBtn.focus();
    say('Demo reset to five fresh projects.');
  }

  function loadSamples() {
    state.removed = null;
    undoBar.hidden = true;
    state.confirmId = null;
    if (state.editingId !== null) { clearComposer(); }
    state.items = buildSamples();
    switchView('all');
    state.sort = 'newest';
    sortSelect.value = 'newest';
    state.replayEntrance = true;
    writeStore();
    paintAll();
    var first = listEl.querySelector('[data-action="toggle"]');
    if (first) { first.focus(); }
    say('Five fictional example projects loaded.');
  }

  function submitComposer(event) {
    event.preventDefault();
    wipeErrors();

    var name = nameField.value.trim();
    var client = clientField.value.trim();
    var deadline = deadlineField.value;
    var status = form.elements.status.value;
    var note = noteField.value.trim();

    var problems = [];
    if (!name) { problems.push(['projectName', 'Add a project name.']); }
    else if (name.length > MAX_NAME) { problems.push(['projectName', 'Keep the name to ' + MAX_NAME + ' characters or fewer.']); }
    if (!client) { problems.push(['client', 'Add the nonprofit or client.']); }
    else if (client.length > MAX_CLIENT) { problems.push(['client', 'Keep the client name to ' + MAX_CLIENT + ' characters or fewer.']); }
    if (!deadline) { problems.push(['deadline', 'Choose a deadline.']); }
    else if (!isDay(deadline)) { problems.push(['deadline', 'Enter a valid date.']); }
    if (STATUS_KEYS.indexOf(status) === -1) { problems.push(['status', 'Choose a status.']); }
    if (note.length > MAX_NOTE) { problems.push(['note', 'Keep the note to ' + MAX_NOTE + ' characters or fewer.']); }

    if (problems.length) {
      problems.forEach(function (pair) { showFieldError(pair[0], pair[1]); });
      focusField(problems[0][0]);
      say('Check the highlighted fields.');
      return;
    }

    var now = Date.now();

    if (state.editingId !== null) {
      var target = find(state.editingId);
      if (!target) {
        clearComposer();
        state.replayEntrance = false;
        paintAll();
        say('That project is no longer on the board.');
        return;
      }
      var wasDone = target.status === 'completed';
      target.name = name;
      target.client = client;
      target.deadline = deadline;
      target.note = note;
      if (status === 'completed') {
        if (!wasDone) {
          target.resumeStatus = LIVE_STATUSES.indexOf(target.status) !== -1 ? target.status : 'in-progress';
          target.completedAt = now;
        }
      } else {
        target.resumeStatus = status;
        target.completedAt = null;
      }
      target.status = status;
      target.updatedAt = now;
      var stays = passesView(target);
      clearComposer();
      state.replayEntrance = false;
      writeStore();
      paintAll();
      if (!(stays && focusCard(target.id, 'toggle'))) { focusAnywhere(); }
      say(stays ? 'Changes saved.' : 'Changes saved. Moved out of this view.');
      return;
    }

    var newest = now;
    for (var i = 0; i < state.items.length; i += 1) {
      if (state.items[i].createdAt >= newest) { newest = state.items[i].createdAt + 1; }
    }
    var fresh = {
      id: makeId(),
      name: name,
      client: client,
      deadline: deadline,
      status: status,
      note: note,
      checks: [false, false, false, false],
      createdAt: newest,
      updatedAt: now,
      completedAt: status === 'completed' ? now : null,
      resumeStatus: status === 'completed' ? 'in-progress' : status
    };
    state.items.push(fresh);
    if (!passesView(fresh)) { switchView('all'); }
    clearComposer();
    state.replayEntrance = true;
    writeStore();
    paintAll();
    nameField.focus();
    say('Project added.');
  }

  /* ===== launch dialog ===== */

  function refreshLaunchProgress() {
    var checked = 0;
    launchBoxes.forEach(function (box) {
      if (box.checked) { checked += 1; }
      var row = box.closest('.check-row');
      if (row) { row.classList.toggle('is-checked', box.checked); }
    });
    launchProgress.textContent = checked + ' of 4 checked';
  }

  function fillLaunchDialog(project) {
    launchProjectName.textContent = project.name;
    launchClientName.textContent = project.client || 'this project';
    launchBoxes.forEach(function (box, index) {
      box.checked = project.checks[index] === true;
    });
    refreshLaunchProgress();
  }

  function sizeLaunchDialog() {
    var room = Math.max(260, window.innerHeight - 28);
    launchDialog.style.maxHeight = room + 'px';
  }

  function openLaunch(id, opener) {
    var project = find(id);
    if (!project) { return; }
    state.dialogId = id;
    state.dialogOpener = opener || null;
    fillLaunchDialog(project);
    sizeLaunchDialog();
    if (typeof launchDialog.showModal === 'function') {
      if (!launchDialog.open) { launchDialog.showModal(); }
    } else {
      launchDialog.setAttribute('open', '');
    }
    if (launchBoxes[0]) { launchBoxes[0].focus(); }
  }

  function handBackFocus() {
    var id = state.dialogId;
    var opener = state.dialogOpener;
    state.dialogId = null;
    state.dialogOpener = null;
    var target = null;
    if (opener && opener.isConnected && opener.offsetParent !== null) { target = opener; }
    if (!target && id) { target = cardButton(id, 'launch'); }
    if (target && target.offsetParent !== null) { target.focus(); return; }
    if (state.urgentId && !nextAction.hidden) { nextActionBtn.focus(); return; }
    boardTitle.focus();
  }

  function shutLaunch(reason) {
    if (!launchDialog.open) { return; }
    if (typeof launchDialog.close === 'function') {
      launchDialog.close(reason || 'cancel');
    } else {
      launchDialog.removeAttribute('open');
      handBackFocus();
    }
  }

  function saveLaunch(event) {
    event.preventDefault();
    var project = state.dialogId ? find(state.dialogId) : null;
    if (!project) {
      shutLaunch('missing');
      say('That project is no longer on the board.');
      return;
    }
    var next = launchBoxes.map(function (box) { return box.checked === true; });
    var changed = false;
    for (var i = 0; i < next.length; i += 1) {
      if (next[i] !== project.checks[i]) { changed = true; }
    }
    project.checks = next;
    if (changed) { project.updatedAt = Date.now(); }
    writeStore();
    state.replayEntrance = false;
    paintAll();
    var count = readyCount(project);
    shutLaunch('save');
    say('Launch check saved: ' + count + '/4 for ' + project.name + '.');
  }

  /* ===== wiring ===== */

  undoBtn.addEventListener('click', restoreDeleted);
  dismissUndoBtn.addEventListener('click', dropUndo);
  resetDemoBtn.addEventListener('click', resetShowcase);
  form.addEventListener('submit', submitComposer);

  function onFieldTouch(event) {
    var target = event.target;
    if (!target) { return; }
    if (target === noteField) { refreshNoteCount(); }
    if (target.name === 'status') {
      if (!statusError.hidden) { showFieldError('status', ''); }
      return;
    }
    var holder = target.id ? byId(target.id + 'Error') : null;
    if (holder && !holder.hidden) { showFieldError(target.name, ''); }
  }
  form.addEventListener('input', onFieldTouch);
  form.addEventListener('change', onFieldTouch);

  cancelEditBtn.addEventListener('click', function () {
    var previous = state.editingId;
    clearComposer();
    state.replayEntrance = false;
    paintAll();
    if (!(previous && focusCard(previous, 'edit'))) { focusAnywhere(); }
  });

  newProjectBtn.addEventListener('click', function () {
    if (state.editingId !== null) {
      clearComposer();
      state.replayEntrance = false;
      paintAll();
    }
    revealComposer();
    nameField.focus({ preventScroll: true });
  });

  filterBar.addEventListener('change', function (event) {
    if (!event.target || event.target.name !== 'view') { return; }
    state.view = event.target.value;
    state.confirmId = null;
    state.replayEntrance = true;
    paintList();
  });

  sortSelect.addEventListener('change', function () {
    state.sort = sortSelect.value;
    state.confirmId = null;
    state.replayEntrance = true;
    paintList();
  });

  listEl.addEventListener('click', function (event) {
    var button = event.target.closest('[data-action]');
    if (!button) { return; }
    var card = button.closest('.project-card');
    if (!card) { return; }
    var id = card.dataset.id;
    var action = button.getAttribute('data-action');
    if (action === 'toggle') { toggleDone(id); }
    else if (action === 'edit') { beginEdit(id); }
    else if (action === 'ask-delete') { requestDelete(id); }
    else if (action === 'cancel-delete') { abandonDelete(id); }
    else if (action === 'confirm-delete') { commitDelete(id); }
    else if (action === 'launch') { openLaunch(id, button); }
  });

  listEl.addEventListener('keydown', function (event) {
    if (event.key === 'Escape' && state.confirmId) {
      event.preventDefault();
      abandonDelete(state.confirmId);
    }
  });

  emptyEl.addEventListener('click', function (event) {
    var button = event.target.closest('[data-empty]');
    if (!button) { return; }
    var choice = button.getAttribute('data-empty');
    if (choice === 'new') {
      if (state.editingId !== null) {
        clearComposer();
        state.replayEntrance = false;
        paintAll();
      }
      revealComposer();
      nameField.focus({ preventScroll: true });
    } else if (choice === 'samples') {
      loadSamples();
    } else if (choice === 'all') {
      switchView('all');
      state.confirmId = null;
      state.replayEntrance = true;
      paintAll();
      var checked = filterBar.querySelector('input[name="view"]:checked');
      if (checked) { checked.focus(); }
    }
  });

  nextActionBtn.addEventListener('click', function () {
    if (!state.urgentId) { return; }
    openLaunch(state.urgentId, nextActionBtn);
  });

  launchBoxes.forEach(function (box) {
    box.addEventListener('change', refreshLaunchProgress);
  });
  launchCancelBtn.addEventListener('click', function () { shutLaunch('cancel'); });
  launchCloseBtn.addEventListener('click', function () { shutLaunch('cancel'); });
  launchDialog.addEventListener('close', handBackFocus);
  launchForm.addEventListener('submit', saveLaunch);
  window.addEventListener('resize', function () {
    if (launchDialog.open) { sizeLaunchDialog(); }
  });

  window.addEventListener('storage', function (event) {
    if (event.key !== STORE_KEY && event.key !== null) { return; }
    state.items = readStore();
    if (state.editingId !== null && !find(state.editingId)) { clearComposer(); }
    if (state.confirmId !== null && !find(state.confirmId)) { state.confirmId = null; }
    if (launchDialog.open && state.dialogId && !find(state.dialogId)) { shutLaunch('removed'); }
    state.replayEntrance = false;
    paintAll();
  });

  /* ===== boot ===== */

  testStorage();
  bootItems();
  meterFill.style.strokeDasharray = String(RING_C);
  clearComposer();
  state.replayEntrance = true;
  paintAll();
})();
