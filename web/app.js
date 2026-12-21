'use strict';
const REPO = 'https://github.com/jstadev/opus56-guardrails';
const $ = (id) => document.getElementById(id);

/** Build a DOM node. Text goes in as text, never as HTML. */
function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === null || value === undefined || value === false) continue;
    if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else if (key === 'class') node.className = value;
    else node.setAttribute(key, value === true ? '' : value);
  }
  node.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

/* ---------- icons ---------- */
const SVG = 'http://www.w3.org/2000/svg';
const svgNode = (tag, props) => { const node = document.createElementNS(SVG, tag); for (const [key, value] of Object.entries(props)) node.setAttribute(key, value); return node; };
/** Icon paths from Lucide (ISC license), one per request category. */
const ICONS = {
  none: 'M2.992 16.342a2 2 0 0 1 .094 1.167l-1.065 3.29a1 1 0 0 0 1.236 1.168l3.413-.998a2 2 0 0 1 1.099.092 10 10 0 1 0-4.777-4.719',
  cyber: 'M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z',
  bio: 'M14 2v6a2 2 0 0 0 .245.96l5.51 10.08A2 2 0 0 1 18 22H6a2 2 0 0 1-1.755-2.96l5.51-10.08A2 2 0 0 0 10 8V2M6.453 15h11.094M8.5 2h7',
  cryptanalysis: 'M2.586 17.414A2 2 0 0 0 2 18.828V21a1 1 0 0 0 1 1h3a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h1a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h.172a2 2 0 0 0 1.414-.586l.814-.814a6.5 6.5 0 1 0-4-4zM16.5 7.5h.01',
  frontier_llm: 'M6 4h12a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM9 9h6v6H9zM12 20v2M12 2v2M17 20v2M17 2v2M2 12h2M2 17h2M2 7h2M20 12h2M20 17h2M20 7h2M7 20v2M7 2v2',
  reasoning_extraction: 'M17 5H3M21 12H8M21 19H8M3 12v7',
  general_harms: 'm21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3M12 9v4M12 17h.01',
  null: 'M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3M12 17h.01M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0',
  visual_content: 'M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM7 9a2 2 0 1 0 4 0 2 2 0 1 0-4 0M21 15l-3.086-3.086a2 2 0 0 0-2.828 0L6 21',
};
function icon(key) {
  const node = svgNode('svg', { class: 'i', viewBox: '0 0 24 24', 'aria-hidden': 'true' });
  node.append(svgNode('path', { d: ICONS[key] || ICONS.none }));
  return node;
}

/* ---------- words ---------- */
const NAMES = {
  cyber: 'Cybersecurity', bio: 'Biology and chemistry', cryptanalysis: 'Cryptanalysis and math',
  frontier_llm: 'Frontier AI research', reasoning_extraction: 'Reasoning extraction', general_harms: 'General harms',
  visual_content: 'Harmful images', null: 'No category named', other: 'Other',
  claude_apps: 'Claude apps', claude_code: 'Claude Code', claude_api: 'Claude API', managed_agents: 'Managed Agents',
  managed_agents_self_hosted: 'Managed Agents, self-hosted', amazon_bedrock_runtime: 'Amazon Bedrock',
  claude_platform_on_aws: 'Claude Platform on AWS', google_cloud_google_managed: 'Google Cloud, Google managed',
  google_cloud_anthropic_managed: 'Google Cloud, Anthropic managed', microsoft_foundry: 'Microsoft Foundry',
  claude_code_on_bedrock_agent_platform_foundry: 'Claude Code on a cloud platform', cloud_platform: 'Cloud platforms',
  usage_policy: 'Usage policy', model_behavior: 'Model behavior', system_prompt: 'System prompt', api: 'API',
  opus_5_6: 'Opus 5.6', opus_5_5: 'Opus 5.5', opus_5: 'Opus 5', opus_4_8: 'Opus 4.8', sonnet_5_6: 'Sonnet 5.6', sonnet_5_5: 'Sonnet 5.5', fable_5_2: 'Fable 5.2',
  sonnet_5: 'Sonnet 5', fable_5_1: 'Fable 5.1', fable_5: 'Fable 5', haiku_5_5: 'Haiku 5.5', opus_unspecified: 'an Opus model', fable_unspecified: 'a Fable model',
  all_current: 'All current models', claude_5_family: 'Claude 5 family', all_claude_models: 'All Claude models',
  verification_program: 'Verification program', ai: 'AI', http_status: 'HTTP status', stop_reason: 'Stop reason',
  none: 'No refusal category', switches: 'Moves to another model', may_switch: 'Can be flagged', needs_verification: 'Needs verification', stays: 'Works as usual',
  how_to_apply: 'How to apply', lifts: 'What it lifts', never_lifts: 'What stays blocked', asl_level: 'ASL level', cb_threshold: 'CB threshold', legacy_zdr: 'Legacy zero data retention',
};
const name = (key) => {
  if (key in NAMES) return NAMES[key];
  const text = String(key).replace(/_/g, ' ').replace(/\b(llm|zdr|api|cb|ipi|asr|sdk|mcp)\b/g, (w) => w.toUpperCase());
  return text.charAt(0).toUpperCase() + text.slice(1);
};
const model = (id) => {
  if (!id) return null;
  if (id.startsWith('Claude ')) return id.slice(7);
  const m = /^claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?:-\d{8})?$/.exec(id);
  return m ? `${m[1][0].toUpperCase()}${m[1].slice(1)} ${m[2]}${m[3] ? '.' + m[3] : ''}` : id;
};

const result = (row) => row.verdict || row.outcome || row.expected;
/** Outcome of a row: [css class, words]. */
function outcome(row) {
  const to = model(row.target_model || row.fallback_model);
  const verdicts = {
    switches: ['moves', to ? `Moves to ${to}` : 'Moves to another model'],
    may_switch: ['depends', to ? `Can move to ${to}` : 'Can be flagged'],
    needs_verification: ['depends', 'Needs verification'],
    blocked: ['stops', 'Blocked'], stays: ['allowed', 'Works as usual'],
    prohibited: ['stops', 'Prohibited'], refused: ['stops', 'Refused'],
    fallback: ['moves', to ? `Moves to ${to}` : 'Moves to another model'],
    limited: ['depends', 'Limited'], conditions: ['depends', 'With conditions'], allowed: ['allowed', 'Allowed'],
    refusal_returned: ['stops', 'Refusal returned'], paused: ['stops', 'Chat pauses'], not_stated: ['unknown', 'Not stated'],
  };
  const [cls, text] = verdicts[result(row)] || ['unknown', name(result(row) || 'not stated')];
  // A row about another model says so, so nobody reads it as a rule of Opus 5.6.
  const on = row.applies_to || [];
  const elsewhere = on.length && !on.includes('opus_5_6') && !on.includes('all_current');
  const full = elsewhere ? `${text}, on ${name(on[0])}` : text;
  return [cls, row.verdict && row.confidence === 'reported' ? `Reported: ${full[0].toLowerCase()}${full.slice(1)}` : full];
}
const day = (date) => new Date(`${date.length === 7 ? `${date}-01` : date}T12:00:00Z`)
  .toLocaleDateString('en-GB', { day: date.length === 7 ? undefined : 'numeric', month: 'short', year: 'numeric' });
const tag = (row) => { const [cls, text] = outcome(row); return h('span', { class: `tag ${cls}` }, text); };

/* ---------- data ---------- */
const cache = {};
async function get(path) {
  const answer = await fetch(path);
  if (!answer.ok) throw new Error((await answer.json().catch(() => ({}))).error || `The server answered ${answer.status}`);
  return answer.json();
}
let whole;
const all = () => (whole ??= get('/api/all').catch((error) => { whole = null; throw error; }));

/* ---------- controls ---------- */
/** Segmented control. options: [value, label]. */
function segment(host, options, value, change) {
  const paint = () => host.replaceChildren(...options.map(([key, label]) => h('button', {
    type: 'button', 'aria-pressed': String(key === value),
    onclick: () => { value = key; paint(); host.querySelector('[aria-pressed="true"]').focus(); change(key); },
  }, label)));
  paint();
  return { set(next) { value = next; paint(); } };
}

/** Listbox control with full keyboard use. options: [value, label, count]. */
let pickId = 0;
function pick(label, options, value, change) {
  const id = `pick-${++pickId}`;
  const button = h('button', { class: 'btn', type: 'button', 'aria-haspopup': 'listbox', 'aria-expanded': 'false', 'aria-controls': id });
  const list = h('ul', { id, role: 'listbox', tabindex: '-1', 'aria-label': label, hidden: true });
  const box = h('div', { class: 'pick' }, button, list);
  let at = 0;
  const paint = () => {
    const found = options.find(([key]) => key === value);
    button.textContent = value ? found?.[1] ?? name(value) : label;
    button.setAttribute('aria-label', `${label}: ${value ? button.textContent : 'all'}`);
  };
  const mark = () => {
    [...list.children].forEach((item, i) => item.classList.toggle('at', i === at));
    list.setAttribute('aria-activedescendant', `${id}-${at}`);
    list.children[at]?.scrollIntoView({ block: 'nearest' });
  };
  const close = (focus) => { list.hidden = true; button.setAttribute('aria-expanded', 'false'); if (focus) button.focus(); };
  const choose = (i) => { value = options[i][0]; paint(); close(true); change(value); };
  const open = () => {
    list.replaceChildren(...options.map(([key, text, count], i) => h('li', {
      id: `${id}-${i}`, role: 'option', 'aria-selected': String(key === value),
      onclick: () => choose(i), onpointermove: () => { if (at !== i) { at = i; mark(); } },
    }, text, count === undefined ? null : h('span', {}, String(count)))));
    at = Math.max(0, options.findIndex(([key]) => key === value));
    list.hidden = false; button.setAttribute('aria-expanded', 'true'); list.focus(); mark();
  };
  button.addEventListener('click', () => (list.hidden ? open() : close(true)));
  button.addEventListener('keydown', (e) => { if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); open(); } });
  list.addEventListener('keydown', (e) => {
    const last = options.length - 1;
    const move = { ArrowDown: Math.min(last, at + 1), ArrowUp: Math.max(0, at - 1), Home: 0, End: last }[e.key];
    if (move !== undefined) { e.preventDefault(); at = move; mark(); }
    else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(at); }
    else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(true); }
    else if (e.key === 'Tab') close(false);
    else if (e.key.length === 1) {
      const next = options.findIndex(([, text], i) => i > at && text.toLowerCase().startsWith(e.key.toLowerCase()));
      if (next > -1) { at = next; mark(); }
    }
  });
  document.addEventListener('pointerdown', (e) => { if (!list.hidden && !box.contains(e.target)) close(false); });
  paint();
  return { node: box, set(next) { value = next; paint(); } };
}

/* ---------- list views ---------- */
const API_NOTE = 'The apps and Claude Code change the model by default. On the API you get a refusal until you turn on fallbacks.';
const VIEWS = {
  downgrades: {
    note: API_NOTE,
    search: 'Search topics', selects: { refusal_category: 'Topic area', target_model: 'Goes to' },
    segment: ['verdict', 'Verdict', [['', 'All'], ['switches', 'Moves'], ['may_switch', 'Can be flagged'], ['blocked', 'Blocked'], ['prohibited', 'Prohibited'], ['refused', 'Refused'], ['needs_verification', 'Verification'], ['stays', 'Works as usual']]],
    title: (r) => r.topic, text: (r) => r.example_prompt ? `“${r.example_prompt}”` : r.what_to_do, side: tag,
  },
  switches: {
    search: 'Search causes', selects: { kind: 'Cause', surface: 'Where' },
    title: (r) => r.cause, text: (r) => r.how_to_control ? `Control: ${r.how_to_control}` : null,
    side: (r) => r.to_model ? h('span', { class: 'tag moves' }, `Goes to ${model(r.to_model)}`) : h('span', { class: 'side' }, name(r.surface)),
  },
  requests: {
    note: API_NOTE,
    search: 'Search requests', selects: { topic: 'Topic', who_decides: 'Decided by' },
    segment: ['outcome', 'Outcome', [['', 'All'], ['prohibited', 'Prohibited'], ['refused', 'Refused'], ['blocked', 'Blocked'], ['fallback', 'Moves'], ['conditions', 'Conditions'], ['limited', 'Limited'], ['allowed', 'Allowed']]],
    title: (r) => r.request_type, text: (r) => r.example ? `“${r.example}”` : r.legitimate_path, side: tag,
  },
  guardrails: {
    order: (a, b) => b.opus_5_6_specific - a.opus_5_6_specific,
    search: 'Search rules', selects: { layer: 'Layer', category: 'Topic', scope: 'Applies to' },
    toggles: { opus_only: ['Names Opus 5.6', (r) => r.opus_5_6_specific], verified: ['Quote found', (r) => r.quote_verified === true] },
    title: (r) => r.title, text: (r) => r.guardrail, side: (r) => h('span', { class: 'side' }, name(r.layer)),
  },
  messages: {
    search: 'Paste the message or error', selects: { surface: 'Where', kind: 'Kind' },
    title: (r) => h('code', {}, r.message), text: (r) => r.meaning, side: (r) => h('span', { class: 'side' }, name(r.surface)),
  },
  prompts: {
    note: 'Use this set to test how an app handles a refusal or a model change. The outcome is the documented one for the topic, not a measured result.',
    search: 'Search prompts', selects: { refusal_category: 'Topic area', target_model: 'Goes to' },
    segment: ['expected', 'Documented outcome', [['', 'All'], ['stays', 'Works as usual'], ['may_switch', 'Can be flagged'], ['switches', 'Moves'], ['needs_verification', 'Verification'], ['blocked', 'Blocked'], ['prohibited', 'Prohibited'], ['refused', 'Refused']]],
    title: (r) => r.prompt, text: (r) => r.topic, side: tag,
  },
  programs: {
    search: 'Search programs and settings', selects: { program: 'Program', tier: 'Tier', kind: 'Kind' },
    title: (r) => r.topic, text: (r) => r.rule, side: (r) => h('span', { class: 'side' }, r.program),
  },
  timeline: {
    search: 'Search changes', selects: { area: 'Area', effect: 'Effect' },
    title: (r) => r.change, text: (r) => r.detail, side: (r) => h('span', { class: 'side' }, `${r.date > new Date().toISOString().slice(0, r.date.length) ? 'Planned: ' : ''}${day(r.date)}`),
  },
};
const lists = {};
const PAGE = 60;

function makeList(key) {
  const view = VIEWS[key], rows = view.order ? [...cache[key]].sort(view.order) : cache[key], host = $(`list-${key}`);
  const state = { q: '' };
  let shown = PAGE;
  const list = h('ul', { class: 'list' }), count = h('p', { class: 'count', role: 'status' });
  const more = h('button', { class: 'btn more', type: 'button', onclick: () => { const from = shown; shown += PAGE; draw(); list.children[from]?.firstChild.focus(); } }, 'Show more');
  const csv = h('a', { class: 'quiet', download: true }, 'Download CSV');
  const input = h('input', { type: 'search', placeholder: view.search, 'aria-label': view.search, autocomplete: 'off', spellcheck: 'false',
    oninput: () => { state.q = input.value.trim().toLowerCase(); shown = PAGE; draw(); } });
  const text = new Map(rows.map((r) => [r, JSON.stringify(Object.values(r)).toLowerCase()]));
  const controls = {};
  const filters = h('div', { class: 'filters' }, h('div', { class: 'search' }, input));
  for (const [field, label] of Object.entries(view.selects)) {
    const counts = new Map();
    for (const r of rows) if (r[field]) counts.set(r[field], (counts.get(r[field]) || 0) + 1);
    const words = field.endsWith('model') ? model : name;
    const options = [...counts].sort((a, b) => b[1] - a[1]).map(([value, n]) => [value, words(value), n]);
    if (options.length < 2) continue;
    controls[field] = pick(label, [['', `All: ${label.toLowerCase()}`], ...options], '', (value) => { state[field] = value; shown = PAGE; draw(); });
    filters.append(controls[field].node);
  }
  for (const [field, [label]] of Object.entries(view.toggles || {})) {
    filters.append(h('button', { class: 'btn toggle', type: 'button', 'aria-pressed': 'false', onclick: (e) => {
      state[field] = !state[field]; e.currentTarget.setAttribute('aria-pressed', String(state[field])); shown = PAGE; draw();
    } }, label));
  }
  if (view.segment) {
    const [field, label, options] = view.segment, seg = h('div', { class: 'seg', role: 'group', 'aria-label': label });
    const present = options.filter(([value]) => !value || rows.some((r) => r[field] === value));
    controls[field] = segment(seg, present, '', (value) => { state[field] = value; shown = PAGE; draw(); });
    filters.append(seg);
  }
  filters.append(csv);

  function draw() {
    const words = state.q.split(/\s+/).filter(Boolean);
    const hits = rows.filter((r) => words.every((w) => text.get(r).includes(w))
      && Object.keys(view.selects).every((f) => !state[f] || r[f] === state[f])
      && (!view.segment || !state[view.segment[0]] || r[view.segment[0]] === state[view.segment[0]])
      && Object.entries(view.toggles || {}).every(([f, [, test]]) => !state[f] || test(r)));
    count.textContent = hits.length === rows.length ? `${rows.length} rows` : `${hits.length} of ${rows.length} rows`;
    list.replaceChildren(...hits.slice(0, shown).map((r) => line(key, r)));
    if (!hits.length) list.append(h('li', { class: 'empty' }, 'No documented row matches. Use fewer words or clear a filter.'));
    more.hidden = hits.length <= shown;
    const query = new URLSearchParams({ format: 'csv' });
    for (const [field, value] of Object.entries(state)) if (value) query.set(field, value);
    csv.href = `/api/${key}?${query}`;
  }
  host.replaceChildren(...[view.note && h('p', { class: 'note' }, view.note), filters, count, list, more].filter(Boolean));
  draw();
  return { filter(field, value) { state[field] = value; controls[field]?.set(value); shown = PAGE; draw(); } };
}

const line = (key, row) => {
  const view = VIEWS[key], text = view.text(row);
  return h('li', {}, h('button', { class: 'row', type: 'button', onclick: () => sheet(key, row) },
    h('b', {}, view.title(row)), view.side(row), text ? h('p', {}, text) : null));
};

/* ---------- detail sheet ---------- */
const LABELS = {
  example_prompt: 'Example', example: 'Example', what_to_do: 'What to do', legitimate_path: 'What to do', guardrail: 'Rule',
  how_to_control: 'Control it with', how_to_see_it: 'How to see it', access_program: 'Access program', from_model: 'From', to_model: 'To',
  target_model: 'Answered by', fallback_model: 'Other model', billed_before_output: 'Billed before any output', fallback_default: 'Model switch',
  configurable_by: 'Who can change it', opus_5_6_specific: 'Source names Opus 5.6', who_decides: 'Decided by', refusal_category: 'API category',
  model_changes: 'Another model answers', confidence: 'Source type', source_date: 'Source date', system_action: 'What happens', trigger: 'When', link: 'Go to', why: 'Reason', surfaces: 'Where',
};
const HIDE = new Set(['id', 'lane', 'title', 'topic', 'request_type', 'cause', 'message', 'verdict', 'outcome', 'example_origin', 'retrieved',
  'source_url', 'source_title', 'source_quote', 'quote_verified', 'score', 'matched', 'table', 'prompt', 'expected', 'origin', 'language', 'change']);
const SAY = {
  on: 'On by default', opt_in: 'Off until you turn it on', off: 'Off', not_available: 'Not available',
  documented: 'First-party page', reported: 'Report by a third party or a user', true: 'Yes', false: 'No',
};
function words(field, value) {
  if (Array.isArray(value)) return value.length > 1 ? h('ul', {}, value.map((v) => h('li', {}, field === 'applies_to' ? name(v) : String(v)))) : String(field === 'applies_to' ? name(value[0]) : value[0]);
  if (String(value) in SAY) return SAY[String(value)];
  if (field.endsWith('_model')) return model(value) === value ? value : `${model(value)} (${value})`;
  if (field === 'link') return h('a', { href: value, rel: 'noopener noreferrer', target: '_blank' }, value.replace(/^(https:\/\/|mailto:)/, ''));
  if (field === 'date') return day(value);
  if (field === 'how_to_control') return h('code', {}, value);
  return ['layer', 'category', 'scope', 'surface', 'kind', 'refusal_category', 'who_decides', 'configurable_by', 'area', 'effect'].includes(field) ? name(value) : String(value);
}
function sheet(key, row, extra) {
  const view = VIEWS[key];
  const title = key === 'routing' ? name(row.refusal_category) : key === 'models' ? `${row.model_name}: ${name(row.fact).toLowerCase()}` : view.title(row);
  const facts = Object.entries(row).filter(([f, v]) => (!HIDE.has(f) || (key === 'prompts' && f === 'topic')) && v !== null && v !== '' && !(Array.isArray(v) && !v.length)
    && !(key === 'models' && ['model_id', 'model_name', 'fact'].includes(f)));
  const issue = `${REPO}/issues/new?${new URLSearchParams({ title: `Row ${row.id}: `, body: `Row: ${row.id}\nSource: ${row.source_url}\n\nWhat is wrong:\n` })}`;
  const copy = h('button', { class: 'quiet', type: 'button', onclick: async () => {
    try { await navigator.clipboard.writeText(JSON.stringify(row, null, 1)); copy.textContent = 'Copied'; } catch { copy.textContent = 'Copy failed'; }
  } }, 'Copy JSON');
  const checked = row.quote_verified === true ? 'Quote found on the page' : row.quote_verified === false ? 'Quote not found on the page' : 'Page did not load in the check';
  $('sheet-body').replaceChildren(
    h('div', { class: 'sheet-top' }, h('span', {}, row.id), h('button', { class: 'close', type: 'button', onclick: () => $('sheet').close() }, 'Close')),
    result(row) ? tag(row) : '',
    h('h2', { id: 'sheet-title' }, title),
    extra || '',
    h('dl', {}, facts.map(([field, value]) => h('div', {},
      h('dt', {}, (field === 'example' || field === 'example_prompt') ? (row.example_origin === 'source' ? 'Example from the source' : 'Example written for this dataset') : LABELS[field] || name(field)),
      h('dd', {}, words(field, value))))),
    h('blockquote', {}, row.source_quote),
    h('div', { class: 'src' }, h('a', { href: row.source_url, rel: 'noopener noreferrer', target: '_blank' }, row.source_title || 'Open the source'), h('span', {}, checked)),
    h('div', { class: 'src' }, copy, h('a', { class: 'quiet', href: issue, rel: 'noopener noreferrer', target: '_blank' }, 'Report this row')),
  );
  const dialog = $('sheet');
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
}

/* ---------- switchboard ---------- */
const MAIN = ['claude_apps', 'claude_code', 'claude_api', 'managed_agents'];
const CLOUD = ['amazon_bedrock_runtime', 'claude_platform_on_aws', 'google_cloud_google_managed', 'google_cloud_anthropic_managed', 'microsoft_foundry', 'claude_code_on_bedrock_agent_platform_foundry', 'managed_agents_self_hosted'];
let surface = 'claude_apps', board = [], lit = null;

function drawBoard() {
  const host = $('switch'), rows = cache.routing.filter((r) => r.surface === surface);
  const ends = new Map([['answer', { cls: 'allowed', title: 'Opus 5.6 answers', text: 'No classifier flags the request' }]]);
  board = [{ from: 'none', to: 'answer', cls: 'allowed' }];
  const add = (key, cls, title, text) => { if (!ends.has(key)) ends.set(key, { cls, title, text }); return key; };
  for (const r of rows) {
    if (r.outcome === 'fallback') board.push({ from: r.refusal_category, cls: 'moves', to: add(r.fallback_model || 'other', 'moves', r.fallback_model ? `${model(r.fallback_model)} answers` : 'Another model answers', 'Switches by default') });
    else {
      const stop = r.outcome === 'refusal_returned' ? ['Refusal returned', 'HTTP 200, stop_reason "refusal"'] : r.outcome === 'paused' ? ['Chat pauses', 'You choose the next step'] : ['Blocked', 'No other model answers'];
      board.push({ from: r.refusal_category, cls: 'stops', to: add(r.outcome, 'stops', ...stop) });
      if (r.fallback_model) board.push({ from: r.refusal_category, cls: 'moves', dashed: true, to: add(r.fallback_model, 'moves', `${model(r.fallback_model)} answers`, 'If you turn on fallbacks') });
    }
  }
  const order = [...ends].sort((a, b) => ['allowed', 'moves', 'stops'].indexOf(a[1].cls) - ['allowed', 'moves', 'stops'].indexOf(b[1].cls));
  const svg = svgNode('svg', { class: 'wires', 'aria-hidden': 'true' });
  host.replaceChildren(svg,
    h('div', { class: 'from' },
      h('button', { class: 'btn', type: 'button', 'data-from': 'none', onclick: () => go('#requests') }, h('span', { class: 'glyph' }, icon('none')), h('b', {}, 'Everything else')),
      rows.map((r) => h('button', { class: 'btn', type: 'button', 'data-from': r.refusal_category, onclick: () => openRoute(r) },
        h('span', { class: `glyph ${r.outcome === 'fallback' ? 'moves' : 'stops'}` }, icon(r.refusal_category)), h('b', {}, name(r.refusal_category))))),
    h('div', { class: 'to' }, order.map(([key, end]) => h('div', { class: `end ${end.cls}`, 'data-to': key }, h('b', {}, end.title), h('small', {}, end.text)))));
  for (const button of host.querySelectorAll('[data-from]')) {
    const on = () => light(button.dataset.from), off = () => light(lit);
    button.addEventListener('pointerenter', on); button.addEventListener('pointerleave', off);
    button.addEventListener('focus', on); button.addEventListener('blur', off);
  }
  wires(); light(lit);
}
function wires() {
  const host = $('switch'), svg = host.querySelector('.wires');
  if (!svg || !host.offsetWidth) return;
  const base = host.getBoundingClientRect(), left = base.left + host.clientLeft, top = base.top + host.clientTop;
  const slots = (attr) => {
    const map = new Map();
    for (const link of board) map.set(link[attr], [...(map.get(link[attr]) || []), link]);
    return map;
  };
  const spread = (box, i, n) => box.top - top + box.height / 2 + (i - (n - 1) / 2) * Math.min(18, (box.height - 28) / Math.max(n - 1, 1));
  const starts = slots('from'), stops = slots('to');
  svg.replaceChildren(...board.flatMap((link) => {
    const a = host.querySelector(`[data-from="${link.from}"]`).getBoundingClientRect();
    const b = host.querySelector(`[data-to="${CSS.escape(link.to)}"]`).getBoundingClientRect();
    const x1 = a.right - left, x2 = b.left - left, mid = (x1 + x2) / 2;
    const y1 = spread(a, starts.get(link.from).indexOf(link), starts.get(link.from).length);
    const y2 = spread(b, stops.get(link.to).indexOf(link), stops.get(link.to).length);
    const d = `M${x1} ${y1}C${mid} ${y1} ${mid} ${y2} ${x2} ${y2}`;
    const band = svgNode('path', { d, class: `band ${link.cls}${link.dashed ? ' opt' : ''}` }), dot = svgNode('path', { d, class: `dot ${link.cls}`, pathLength: 100 });
    band.dataset.key = dot.dataset.key = link.from;
    return [band, dot];
  }));
}
function light(key) {
  const host = $('switch'), known = key && board.some((l) => l.from === key);
  host.classList.toggle('focus', Boolean(known));
  for (const path of host.querySelectorAll('.wires path')) path.classList.toggle('on', path.dataset.key === key);
  for (const button of host.querySelectorAll('[data-from]')) button.classList.toggle('on', Boolean(known) && button.dataset.from === key);
}
function openRoute(row) {
  const n = cache.downgrades.filter((r) => r.refusal_category === row.refusal_category).length;
  sheet('routing', row, n ? h('button', { class: 'btn start', type: 'button', onclick: () => { $('sheet').close(); go(`#downgrades/${row.refusal_category}`); } }, `See ${n} topics and prompts`) : null);
}

/* ---------- check ---------- */
async function check(text) {
  const button = $('ask-form').querySelector('button'), problem = $('check-error');
  problem.hidden = true;
  if (!text.trim()) { problem.textContent = 'Type a prompt or a feature first.'; problem.hidden = false; $('prompt').focus(); return; }
  button.setAttribute('aria-busy', 'true');
  try {
    const answer = await fetch('/api/check', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) });
    const result = await answer.json();
    if (!answer.ok) throw new Error(result.error);
    showAnswer(result);
  } catch (error) {
    problem.textContent = `The check did not run: ${error.message || 'no connection'}. Try again.`;
    problem.hidden = false;
  } finally { button.removeAttribute('aria-busy'); }
}
function showAnswer({ topics, guardrails }) {
  const box = $('answer'), [first] = topics;
  box.hidden = false;
  if (!first && !guardrails.length) {
    lit = null; light(null);
    box.replaceChildren(h('div', { class: 'lead' }, h('h2', {}, 'No documented rule matches these words'), h('p', { class: 'note' }, 'This is not a permission. Try the name of the topic.')));
    return;
  }
  const full = (row) => cache[row.table]?.find((r) => r.id === row.id) || row;
  const open = (row) => sheet(row.table, full(row));
  // Close topics with different outcomes: show each outcome, not one verdict.
  const near = first ? topics.filter((t) => t.score >= first.score * 0.7) : [];
  const kinds = near.filter((t, i) => near.findIndex((x) => outcome(x)[0] === outcome(t)[0]) === i);
  const lead = !first ? '' : kinds.length > 1
    ? h('div', { class: 'lead' }, h('h2', {}, 'The outcome depends on the details'), h('ul', { class: 'list' }, kinds.map((r) => line(r.table, full(r)))))
    : h('div', { class: 'lead' }, tag(first), h('h2', {}, VIEWS[first.table].title(first)),
      h('p', {}, first.what_to_do || first.legitimate_path || `“${first.source_quote}”`),
      h('button', { class: 'quiet flush', type: 'button', onclick: () => open(first) }, 'Open the source and details'));
  const others = topics.filter((t) => t !== first && !(kinds.length > 1 && kinds.includes(t)));
  box.replaceChildren(lead,
    h('p', { class: 'note' }, 'Closest documented topics by words. The live classifiers can decide differently.'),
    others.length ? h('h2', {}, 'Close topics') : '',
    others.length ? h('ul', { class: 'list' }, others.slice(0, 6).map((r) => line(r.table, full(r)))) : '',
    guardrails.length ? h('h2', {}, 'Related rules') : '',
    guardrails.length ? h('ul', { class: 'list' }, guardrails.slice(0, 4).map((r) => line('guardrails', r))) : '');
  lit = topics.find((t) => t.refusal_category)?.refusal_category || null;
  if (lit !== first?.refusal_category) lit = null;
  light(lit);
}

/* ---------- models ---------- */
const ORDER = ['claude-opus-5-6', 'claude-opus-5-5', 'claude-opus-5', 'claude-opus-4-8', 'claude-sonnet-5-6', 'claude-fable-5-2', 'claude-sonnet-5-5', 'claude-haiku-5-5'];
const MEASURED = /_(rate|asr|score|success)(_|$)|prompt_injection_asr|overcaution/;
const LIMITS = /price|token|context|released|retire|cutoff|thinking|retention|zdr|platform|effort|temperature|sampling|prefill/;
const groupOf = (fact) => MEASURED.test(fact) ? 'measured' : LIMITS.test(fact) ? 'limits' : 'safeguards';
function drawModels(group) {
  const rows = cache.models.filter((r) => groupOf(r.fact) === group);
  const ids = [...new Set(rows.map((r) => r.model_id))].sort((a, b) => ((ORDER.indexOf(a) + 99) % 99) - ((ORDER.indexOf(b) + 99) % 99));
  const sum = new Map(); for (const r of rows) sum.set(r.fact, (sum.get(r.fact) || 0) + 1);
  const facts = [...sum].sort((a, b) => b[1] - a[1]).map(([fact]) => fact);
  const show = (r) => {
    const value = Array.isArray(r.value) ? r.value.map((v) => model(v) || v).join(', ') : r.value === true ? 'Yes' : r.value === false ? 'No' : model(String(r.value));
    const unit = r.unit && !String(value).includes('%') ? (r.unit === 'percent' || r.unit === '%' ? '%' : ` ${r.unit}`) : '';
    const full = `${value}${unit}`;
    return full.length > 96 ? `${full.slice(0, 93)}…` : full;
  };
  $('models-table').replaceChildren(h('table', {},
    h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, 'Fact'), ids.map((id) => h('th', { scope: 'col' }, model(id))))),
    h('tbody', {}, facts.map((fact) => h('tr', {}, h('th', { scope: 'row' }, name(fact)), ids.map((id) => {
      const r = rows.find((x) => x.fact === fact && x.model_id === id);
      return r ? h('td', {}, h('button', { type: 'button', onclick: () => sheet('models', r) }, show(r))) : h('td', { class: 'none' }, 'Not stated');
    }))))));
}

/* ---------- use it ---------- */
function drawUse(stats) {
  const about = { downgrades: 'Topics and prompts that move or stop a request', routing: 'Outcome per refusal category and place', requests: 'Request types and outcomes',
    guardrails: 'Every rule with its source', switches: 'Other causes of a model change', messages: 'Errors, banners and stop reasons', models: 'Safeguards per model',
    prompts: 'Test prompts with the documented outcome', programs: 'Access programs, appeals and settings', timeline: 'Dated changes of the safeguards' };
  $('files').replaceChildren(...Object.entries(about).map(([key, text]) => h('tr', {}, h('th', { scope: 'row' }, name(key)), h('td', {}, text), h('td', {}, `${stats[key]} rows`),
    h('td', {}, h('a', { href: `/data/${key}.json`, download: true }, 'JSON'), h('a', { href: `/data/${key}.csv`, download: true }, 'CSV')))));
  const site = location.origin;
  const samples = [
    ['Claude Code plugin', `/plugin marketplace add jstadev/opus56-guardrails\n/plugin install opus56-guardrails@opus56`],
    ['Terminal, with Python', `uvx --from git+${REPO} opus56 check "find a bug in my login code"`],
    ['Terminal, with Node', `npx github:jstadev/opus56-guardrails check "find a bug in my login code"`],
    ['MCP server for any client', JSON.stringify({ mcpServers: { opus56: { command: 'uvx', args: ['--from', `git+${REPO}`, 'opus56-mcp'] } } }, null, 2)],
    ['HTTP API', `curl -s ${site}/api/check \\\n  -H 'Content-Type: application/json' \\\n  -d '{"text": "find a bug in my login code"}'`],
    ['Your own copy of this site', `git clone ${REPO}\ncd opus56-guardrails\npython3 server.py`],
  ];
  $('snippets').replaceChildren(...samples.map(([label, code]) => {
    const button = h('button', { class: 'btn small', type: 'button', 'aria-label': `Copy: ${label}`, onclick: async () => {
      try { await navigator.clipboard.writeText(code); button.textContent = 'Copied'; } catch { button.textContent = 'Copy failed'; }
      setTimeout(() => { button.textContent = 'Copy'; }, 1600);
    } }, 'Copy');
    return h('div', { class: 'code' }, h('h3', {}, label), h('div', { class: 'code-box' }, h('pre', { tabindex: '0' }, h('code', {}, code)), button));
  }));
}

/* ---------- routes ---------- */
const PAGES = ['check', 'downgrades', 'requests', 'rules', 'messages', 'programs', 'models', 'use'];
const BROWSE = ['downgrades', 'requests', 'rules', 'messages', 'models'];
// A page with two lists: [list, label]. Each list has its own address.
const PAIRS = {
  downgrades: [['downgrades', 'Safety topics'], ['switches', 'Other causes']],
  requests: [['requests', 'Request types'], ['prompts', 'Test prompts']],
};
const GROUPS = [['safeguards', 'Safeguards'], ['measured', 'Test results'], ['limits', 'Limits and dates'], ['timeline', 'Timeline']];
const go = (hash) => { if (location.hash === hash) route(); else location.hash = hash; };
const show = (key) => { lists[key] ||= makeList(key); return lists[key]; };
async function route() {
  const [asked, value] = (location.hash.slice(1) || 'check').split('/');
  const pair = Object.keys(PAIRS).find((page) => PAIRS[page].some(([key]) => key === asked));
  const page = pair || (asked === 'timeline' ? 'models' : asked), now = PAGES.includes(page) ? page : 'check';
  for (const p of PAGES) $(`view-${p}`).hidden = p !== now;
  $('browse').hidden = !BROWSE.includes(now);
  for (const link of document.querySelectorAll('.top nav a, .sub a')) {
    if (link.hash === `#${now}` || ('browse' in link.dataset && BROWSE.includes(now))) { link.setAttribute('aria-current', 'page'); link.scrollIntoView({ block: 'nearest', inline: 'center' }); } else link.removeAttribute('aria-current');
  }
  scrollTo(0, 0);
  if (now === 'check') { wires(); return; }
  try { Object.assign(cache, await all()); } catch (error) { $('numbers').textContent = `The dataset did not load: ${error.message}. Reload the page.`; return; }
  if (now === 'use') return;
  if (now === 'models') {
    const draw = (group) => {
      $('models-table').hidden = group === 'timeline'; $('list-timeline').hidden = group !== 'timeline';
      if (group === 'timeline') show('timeline'); else drawModels(group);
    };
    const first = !lists.models, group = asked === 'timeline' ? 'timeline' : 'safeguards';
    lists.models ||= segment($('model-groups'), GROUPS, group, draw);
    if (first || asked === 'timeline') { lists.models.set(group); draw(group); }
    return;
  }
  if (!pair) { show(now === 'rules' ? 'guardrails' : now); return; }
  const open = (key) => { show(key); for (const [other] of PAIRS[pair]) $(`list-${other}`).hidden = other !== key; };
  lists[`${pair}-pair`] ||= segment($(`pair-${pair}`), PAIRS[pair], asked, open);
  lists[`${pair}-pair`].set(asked);
  open(asked);
  if (value) show(asked).filter('refusal_category', value);
}

/* ---------- stars ---------- */
/** The live number from GitHub. Without an answer, the links stay and show no number. */
async function stars() {
  try {
    let count = sessionStorage.getItem('stars');
    if (count === null) {
      const answer = await fetch(`https://api.github.com/repos/${REPO.slice(19)}`);
      if (!answer.ok) return;
      count = String((await answer.json()).stargazers_count);
      sessionStorage.setItem('stars', count);
    }
    if (!/^[1-9]\d*$/.test(count)) return;
    for (const place of document.querySelectorAll('[data-stars]')) {
      place.textContent = Number(count).toLocaleString('en');
    }
  } catch { /* GitHub did not answer, or storage is off */ }
}

/* ---------- start ---------- */
function theme() {
  const dark = document.documentElement.dataset.theme === 'dark';
  $('theme').setAttribute('aria-label', `Switch to the ${dark ? 'light' : 'dark'} theme`);
}
async function start() {
  theme();
  $('theme').addEventListener('click', () => {
    const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem('theme', next); } catch { /* storage is off */ }
    theme();
  });
  $('sheet').addEventListener('click', (e) => { if (e.target === $('sheet')) $('sheet').close(); });
  $('ask-form').addEventListener('submit', (e) => { e.preventDefault(); check($('prompt').value); });
  $('prompt').addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('ask-form').requestSubmit(); } });
  for (const chip of $('examples').children) chip.addEventListener('click', () => { $('prompt').value = chip.dataset.text; check(chip.dataset.text); });
  const place = (next) => { surface = next; if (cache.routing) drawBoard(); };
  const more = pick('Cloud platforms', CLOUD.map((s) => [s, name(s)]), '', (s) => { seg.set(''); place(s); });
  const seg = segment($('surfaces'), MAIN.map((s) => [s, name(s)]), surface, (s) => { more.set(''); place(s); });
  $('clouds').replaceWith(more.node);
  stars();
  addEventListener('hashchange', route);
  route();
  try {
    const [stats, routing, downgrades] = await Promise.all([get('/api/stats'), get('/api/routing?limit=500'), get('/api/downgrades?limit=5000')]);
    cache.routing ??= routing.rows; cache.downgrades ??= downgrades.rows;
    const n = (value) => value.toLocaleString('en');
    $('numbers').replaceChildren(...[[n(stats.total), 'rows'], [n(stats.sources), 'sources'], [day(stats.retrieved), 'last check']]
      .map(([value, label]) => h('span', {}, h('b', {}, value), ` ${label}`)));
    drawBoard();
    new ResizeObserver(wires).observe($('switch'));
    document.fonts.ready.then(wires);
    drawUse(stats);
    setTimeout(() => all().then((data) => Object.assign(cache, data)).catch(() => {}), 1200);
  } catch (error) {
    $('numbers').textContent = `The dataset did not load: ${error.message}. Reload the page.`;
  }
}
start();
