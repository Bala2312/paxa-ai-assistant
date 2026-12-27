const $ = (id) => document.getElementById(id);
const make = (tag, props = {}, ...children) => { const node = Object.assign(document.createElement(tag), props); node.append(...children); return node; };

// The part of the stage the dial may use, in pixels from its top
function freeSpace() {
  const stage = $('scene').getBoundingClientRect().top;
  return { top: document.querySelector('.summary').getBoundingClientRect().bottom - stage + 34, bottom: document.querySelector('.tasks').getBoundingClientRect().top - stage - 6 };
}

let scene = null, day = { tasks: [], events: [], now: '' }, loadedAt = 0, picked = null, mode = 'demo', signInAvailable = false, busy = false;

async function api(path, method = 'GET', body) {
  let response;
  try {
    response = await fetch(`/api/v1/${path}`, { method, headers: body ? { 'Content-Type': 'application/json' } : {}, body: body && JSON.stringify(body) });
  } catch { throw new Error("PAXA can't be reached. Check your connection and try again."); }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : response.status === 422 ? 'Check what you entered and try again.' : 'Something went wrong on the server. Try again.');
  return data;
}

// Times arrive in PAXA's own time zone, so read the clock from the text, not the browser's zone.
const hourOf = (iso) => Number(iso.slice(11, 13)) + Number(iso.slice(14, 16)) / 60;
const clock = (iso) => { const h = Number(iso.slice(11, 13)); return `${h % 12 || 12}:${iso.slice(14, 16)} ${h < 12 ? 'AM' : 'PM'}`; };
const dateName = (iso) => new Date(`${iso.slice(0, 10)}T00:00:00Z`).toLocaleDateString('en', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' });
const currentHour = () => Math.min(24, hourOf(day.now) + (Date.now() - loadedAt) / 3.6e6);

const timed = () => {
  const today = day.now.slice(0, 10);
  return day.events.filter((e) => !e.all_day).map((e) => ({
    ...e, from: e.start.slice(0, 10) < today ? 0 : hourOf(e.start), to: e.end.slice(0, 10) > today ? 24 : hourOf(e.end),
  }));
};

function showDay() {
  const events = timed(), hour = currentHour();
  const left = events.filter((e) => e.to > hour), running = left.find((e) => e.from <= hour), next = left.find((e) => e.from > hour);
  const allDay = day.events.filter((e) => e.all_day).map((e) => e.title);
  let text;
  if (day.problem) text = "Your calendar isn't connected";
  else if (running) text = `${running.title} is on until ${clock(running.end)}.${next ? ` Then ${next.title} at ${clock(next.start)}.` : ' Nothing after that.'}`;
  else if (next) text = `${next.title} is next, at ${clock(next.start)}.${left.length > 1 ? ` ${left.length - 1} more after that.` : ''}`;
  else text = events.length ? 'Your calendar is done for today.' : 'Your calendar is clear today.';
  if ($('headline').textContent !== text) $('headline').textContent = text;
  const aside = day.problem || [dateName(day.now), allDay.length ? `All day: ${allDay.join(', ')}` : ''].filter(Boolean).join('. ');
  if ($('aside').textContent !== aside) $('aside').textContent = aside;

  const focus = running || next;
  $('labels').replaceChildren(...events.map((e, i) => {
    const button = make('button', { type: 'button', onclick: () => pick(picked === i ? null : i) }, e.title, make('span', { textContent: `${clock(e.start)} to ${clock(e.end)}` }));
    return make('li', { className: [e.to <= hour && 'past', e === focus && 'next', i === picked && 'picked'].filter(Boolean).join(' ') }, button);
  }));
  $('labels').hidden = !scene;
  scene?.setDay({ events, hour });
}

function pick(index) {
  picked = index;
  [...$('labels').children].forEach((li, i) => li.classList.toggle('picked', i === index));
  scene?.setPicked(index);
}

function placeLabels(points, width) {
  const placed = [];
  const items = [...$('labels').children].map((li, i) => ({ li, p: points[i], w: li.offsetWidth, h: li.offsetHeight })).filter((x) => x.p && getComputedStyle(x.li).visibility !== 'hidden');
  for (const { li, p, w, h } of items.sort((a, b) => a.p.y - b.p.y)) {
    // Labels lean away from the middle so they never cover PAXA.
    const x = Math.min(Math.max(8, p.x < width * 0.45 ? p.x - w + 12 : p.x - 12), width - w - 8);
    let y = p.y - h;
    for (const o of placed) if (x < o.x + o.w + 6 && o.x < x + w + 6 && y < o.y + o.h + 6 && o.y < y + h + 6) y = o.y + o.h + 6;
    placed.push({ x, y, w, h });
    li.style.transform = `translate(${x}px, ${y}px)`;
  }
}

function showTasks() {
  scene?.setTasks(day.tasks);
  if (!day.tasks.length) return $('tasks').replaceChildren(make('li', { className: 'empty', textContent: 'No open tasks. Add one, or ask PAXA to find them in your email.' }));
  $('tasks').replaceChildren(...day.tasks.map((task) => {
    const note = make('p', { className: 'note', hidden: true });
    note.setAttribute('role', 'alert');
    const act = async (call, happy) => {
      note.hidden = true;
      try { await call(); if (happy) scene?.celebrate(); await load(); } catch (error) { note.textContent = error.message; note.hidden = false; }
    };
    const tick = make('button', { type: 'button', className: 'tick', title: 'Mark as done', onclick: () => act(() => api(`tasks/${task.id}/complete`, 'POST'), true) });
    tick.setAttribute('aria-label', `Mark as done: ${task.description}`);
    const when = make('input', { type: 'datetime-local', required: true, min: day.now.slice(0, 16) });
    when.setAttribute('aria-label', 'Date and time');
    const form = make('form', { hidden: true, onsubmit: (e) => { e.preventDefault(); act(() => api(`tasks/${task.id}/schedule`, 'POST', { start: when.value }), true); } }, when, make('button', { type: 'submit', textContent: 'Book one hour' }));
    const name = make('span', { className: 'name' }, task.description);
    if (task.priority === 'High') name.append(make('small', { textContent: 'Urgent' }));
    return make('li', { className: task.priority === 'High' ? 'high' : '' }, tick, name,
      make('button', { type: 'button', className: 'act', textContent: 'Schedule', onclick: () => { form.hidden = !form.hidden; if (!form.hidden) when.focus(); } }),
      make('button', { type: 'button', className: 'act', textContent: 'Delete', onclick: () => act(() => api(`tasks/${task.id}`, 'DELETE')) }),
      form, note);
  }));
}

async function loadInbox() {
  let inbox;
  try { inbox = await api('inbox'); } catch { return; } // the next check tries again
  $('inbox').hidden = !inbox.on;
  $('inbox-time').textContent = inbox.checked_at ? `Checked at ${clock(inbox.checked_at)}` : inbox.problem ? '' : 'Checking now';
  const rows = inbox.items.map((mail) => {
    const who = make('div', {}, make('strong', { textContent: mail.name }));
    if (mail.urgent) who.append(make('em', { textContent: 'Urgent' }));
    return make('li', { title: mail.subject }, who, make('p', { textContent: mail.summary }));
  });
  if (inbox.problem) rows.unshift(make('li', { className: 'error', textContent: inbox.problem }));
  else if (inbox.checked_at && !rows.length) rows.push(make('li', { textContent: 'You have no unread email.' }));
  $('inbox-list').replaceChildren(...rows);
  // The first check after PAXA wakes takes a few seconds.
  if (inbox.on && !inbox.checked_at && !inbox.problem) setTimeout(loadInbox, 5000);
}

async function load() {
  try {
    day = await api('today');
    loadedAt = Date.now();
    if (picked >= timed().length) picked = null;
    showDay(); showTasks();
  } catch (error) { $('headline').textContent = "Your day didn't load"; $('aside').textContent = error.message; }
}

// AI replies are untrusted: build text nodes only, never HTML.
function rich(text) {
  const inline = (line) => line.split(/(\*\*.+?\*\*)/).filter(Boolean).map((part) => /^\*\*.+\*\*$/.test(part) ? make('strong', { textContent: part.slice(2, -2) }) : part.replace(/(^|\s)[*_](\S[^*_]*)[*_](?=\s|$)/g, '$1$2'));
  const nodes = [];
  for (const raw of text.split('\n')) {
    const line = raw.trim(), bullet = line.match(/^[-*•]\s+(.*)/);
    if (!line) continue;
    if (bullet) {
      if (nodes.at(-1)?.tagName !== 'UL') nodes.push(make('ul'));
      nodes.at(-1).append(make('li', {}, ...inline(bullet[1])));
    } else if (/^\s{2,}/.test(raw) && nodes.at(-1)?.tagName === 'UL') nodes.at(-1).lastChild.append(make('br'), ...inline(line));
    else nodes.push(make('p', {}, ...inline(line.replace(/^#+\s*/, ''))));
  }
  return nodes;
}

function say(node) { $('log').append(node); node.scrollIntoView({ block: 'nearest' }); $('log').scrollTop = $('log').scrollHeight; return node; }
const reply = (text, problem) => say(make('div', { className: `paxa${problem ? ' problem' : ''}` }, ...rich(text)));

function hello() {
  const starters = ["What needs my attention in my inbox?", 'Book a dentist appointment tomorrow at 5 PM', 'Reply to the latest email that asks me for something'];
  $('log').replaceChildren(
    make('p', { className: 'hello', textContent: 'What should I take care of?' }),
    make('ul', { className: 'starters' }, ...starters.map((text) => make('li', {}, make('button', { type: 'button', textContent: text, onclick: () => ask(text) })))));
}

function draftCard(draft) {
  scene?.showLetter();
  const id = crypto.randomUUID?.() ?? String(Math.random());
  const field = (label, node, name) => { node.id = `${name}-${id}`; return [make('label', { htmlFor: node.id, textContent: label }), node]; };
  const to = make('input', { type: 'email', value: draft.to, required: true, placeholder: 'name@example.com' });
  const subject = make('input', { value: draft.subject, maxLength: 300 });
  const body = make('textarea', { value: draft.body, required: true, maxLength: 20000 });
  const error = make('p', { className: 'error' }); error.setAttribute('role', 'alert');
  const send = make('button', { type: 'submit', className: 'main', textContent: 'Send email' });
  const discard = make('button', { type: 'button', className: 'plain', textContent: 'Discard', onclick: () => { card.remove(); scene?.dropLetter(); reply('Draft discarded. Nothing was sent.'); } });
  const card = make('form', { className: 'card' }, ...field('To', to, 'to'), ...field('Subject', subject, 'subject'), ...field('Message', body, 'body'), error, make('div', { className: 'row' }, send, discard));
  card.onsubmit = async (e) => {
    e.preventDefault();
    send.disabled = discard.disabled = true; send.textContent = 'Sending'; error.textContent = '';
    try {
      // Keep the thread only while the reply still goes to the person who wrote.
      const replyTo = to.value.trim().toLowerCase() === draft.to.toLowerCase() ? draft.reply_to : null;
      const result = await api('email', 'POST', { to: to.value.trim(), subject: subject.value, body: body.value, reply_to: replyTo });
      scene?.sendLetter();
      card.remove();
      reply(result.simulated ? `This is sample data, so nothing was really sent to **${to.value.trim()}**.` : `Email sent to **${to.value.trim()}**.`);
    } catch (problem) { error.textContent = problem.message; send.disabled = discard.disabled = false; send.textContent = 'Send email'; }
  };
  say(card);
}

function deleteCard(events) {
  const card = make('div', { className: 'card' }, ...events.map((event) => {
    const button = make('button', { type: 'button', className: 'remove', textContent: 'Delete' });
    button.setAttribute('aria-label', `Delete ${event.title}`);
    button.onclick = async () => {
      button.disabled = true;
      try { await api(`events/${encodeURIComponent(event.id)}`, 'DELETE'); card.remove(); reply(`Deleted **${event.title}** from your calendar.`); load(); }
      catch (error) { button.disabled = false; reply(error.message, true); }
    };
    return make('div', { className: 'choice' }, make('span', {}, event.title, make('small', { textContent: `${dateName(event.start)}, ${event.all_day ? 'all day' : clock(event.start)}` })), button);
  }));
  card.append(make('div', { className: 'row' }, make('button', { type: 'button', className: 'plain', textContent: 'Keep them all', onclick: () => { card.remove(); reply('Nothing was deleted.'); } })));
  say(card);
}

async function ask(text) {
  if (busy || !text.trim()) return;
  busy = true; $('send').disabled = true;
  $('log').querySelector('.hello')?.remove(); $('log').querySelector('.starters')?.remove();
  say(make('div', { className: 'mine', textContent: text.trim() }));
  const waiting = say(make('div', { className: 'paxa waiting', textContent: 'Working on it' }));
  scene?.setThinking(true);
  try {
    const result = await api('chat', 'POST', { message: text.trim() });
    waiting.remove();
    reply(result.reply, result.problem || result.conflict);
    if (result.draft) draftCard(result.draft);
    if (result.delete_choices) deleteCard(result.delete_choices);
    if (result.changed) { scene?.celebrate(); load(); }
  } catch (error) { waiting.remove(); reply(error.message, true); }
  finally { busy = false; $('send').disabled = false; scene?.setThinking(false); }
}

async function start() {
  const session = await api('session').catch(() => ({ mode: 'demo', sign_in_available: false }));
  ({ mode, sign_in_available: signInAvailable } = session);
  $('mode').textContent = mode === 'owner' ? '' : 'Sample data';
  $('account').textContent = mode === 'owner' ? 'Sign out' : 'Sign in';
  $('account').hidden = false;
  scene?.dropLetter();
  hello();
  loadInbox();
  await load();
}

$('ask').onsubmit = (e) => { e.preventDefault(); if (busy) return; const box = $('message'); ask(box.value); box.value = ''; box.style.height = ''; };
$('message').oninput = (e) => { e.target.style.height = 'auto'; e.target.style.height = `${e.target.scrollHeight}px`; };
$('message').onkeydown = (e) => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('ask').requestSubmit(); } };
$('add-task').onsubmit = async (e) => {
  e.preventDefault();
  const input = e.target.elements.description;
  if (!input.value.trim()) return;
  try {
    const result = await api('tasks', 'POST', { description: input.value.trim() });
    input.value = '';
    if (result.problem) reply(result.reply, true);
    await load();
  } catch (error) { reply(error.message, true); }
};
$('account').onclick = async () => {
  if (mode === 'owner') { await api('logout', 'POST').catch(() => {}); return start(); }
  $('login-error').textContent = signInAvailable ? '' : 'Sign-in is off. Set PAXA_PASSWORD on the server to turn it on.';
  $('login').showModal();
};
$('login-close').onclick = () => $('login').close();
$('login-form').onsubmit = async (e) => {
  e.preventDefault();
  try { await api('login', 'POST', { password: $('password').value }); $('password').value = ''; $('login').close(); await start(); }
  catch (error) { $('login-error').textContent = error.message; }
};

setInterval(() => { if (document.hidden || !day.now) return; if (Date.now() - loadedAt > 110000) refresh(); else showDay(); }, 60000);
document.addEventListener('visibilitychange', () => { if (!document.hidden && Date.now() - loadedAt > 60000) refresh(); });
// Runs in background tabs too: an open tab keeps a free Render service awake, so the checks go on.
setInterval(loadInbox, 60000);
// A background refresh must not wipe a schedule form that is open.
function refresh() { if (!$('tasks').querySelector('form:not([hidden])')) load(); }

try {
  const { createScene } = await import('./scene.js');
  scene = createScene($('scene'), { onLabels: placeLabels, onPick: pick, freeSpace });
  const watch = new ResizeObserver(() => scene.resize());
  watch.observe(document.querySelector('.summary'));
  watch.observe(document.querySelector('.tasks'));
} catch (error) { console.warn('3D view unavailable', error); $('scene').hidden = true; }
start();
