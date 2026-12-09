const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = file => fs.readFileSync(path.join(__dirname, '../static/js', file), 'utf8');

function preferences(stored, blocked = false) {
  const root = { dataset: {}, style: {}, classList: { add() {} } };
  const media = new Map();
  const context = {
    document: { documentElement: root, dispatchEvent() {}, addEventListener() {} },
    window: { matchMedia(query) { const result = { matches: false, addEventListener(name, callback) { this.change = callback; } }; media.set(query, result); return result; } },
    localStorage: { getItem() { if (blocked) throw new Error('blocked'); return stored; } },
    CustomEvent: class { constructor(type, options) { this.type = type; this.detail = options.detail; } },
  };
  vm.runInNewContext(source('accessibility.js'), context);
  return { root, media };
}

test('preferências inválidas ou armazenamento bloqueado usam valores seguros', () => {
  for (const value of [null, '{invalid', JSON.stringify({ theme: 'invalid', size: 9999, links: 'false' })]) {
    const { root } = preferences(value);
    assert.equal(root.dataset.theme, 'light');
    assert.equal(root.dataset.themePreference, 'system');
    assert.equal(root.style.fontSize, '100%');
    assert.equal(root.dataset.links, 'false');
  }
  assert.equal(preferences(null, true).root.style.fontSize, '100%');
});

test('tema automático acompanha o aparelho; escolha explícita prevalece', () => {
  const automatic = preferences(null);
  const dark = automatic.media.get('(prefers-color-scheme: dark)');
  dark.matches = true; dark.change();
  assert.equal(automatic.root.dataset.theme, 'dark');
  const explicit = preferences(JSON.stringify({ theme: 'light', size: 200, contrast: true }));
  const osDark = explicit.media.get('(prefers-color-scheme: dark)');
  osDark.matches = true; osDark.change();
  assert.equal(explicit.root.dataset.theme, 'light');
  assert.equal(explicit.root.style.fontSize, '200%');
  assert.equal(explicit.root.dataset.largeText, 'true');
  assert.equal(explicit.root.dataset.contrast, 'high');
  const motion = explicit.media.get('(prefers-reduced-motion: reduce)');
  motion.matches = true; motion.change();
  assert.equal(explicit.root.dataset.reducedMotion, 'true');
});

function queue() {
  const timers = new Map();
  let timerID = 0;
  const listeners = {};
  const element = () => ({ textContent: '', attributes: {}, setAttribute(key, value) { this.attributes[key] = value; }, addEventListener(type, listener) { this[type] = listener; } });
  const panel = element(); panel.innerHTML = 'original'; panel.replacements = 0;
  panel.querySelector = selector => ({ textContent: selector === '.queue-position' ? panel.innerHTML : '' });
  panel.replaceChildren = (...nodes) => { panel.innerHTML = nodes.join(''); panel.replacements++; };
  const pause = element(), status = element(), announcement = element();
  const responses = [];
  const document = { hidden: false, getElementById(id) { return { 'queue-live-panel': panel, 'queue-update-status': status, 'queue-announcement': announcement }[id]; }, querySelector() { return pause; }, addEventListener(name, handler) { listeners[name] = handler; } };
  const context = { document, location: { href: 'http://localhost/acompanhar-senha/42/' }, AbortController,
    setTimeout(callback, delay) { const id = ++timerID; timers.set(id, { callback, delay }); return id; }, clearTimeout(id) { timers.delete(id); },
    fetch(url, options) { assert.equal(options.cache, 'no-store'); return new Promise(resolve => responses.push(resolve)); },
    DOMParser: class { parseFromString(text) { return { getElementById() { return { innerHTML: text, childNodes: [text], querySelectorAll() { return []; } }; } }; } },
  };
  vm.runInNewContext(source('queue.js'), context);
  return { panel, pause, status, announcement, responses, timers, document, listeners, async tick() { const entry = [...timers].find(([, timer]) => timer.delay === 5000); assert.ok(entry); timers.delete(entry[0]); return entry[1].callback(); }, respond(text) { responses.shift()({ ok: true, text: async () => text }); } };
}

test('fila atualiza somente o resultado e anuncia mudanças', async () => {
  const app = queue();
  const pending = app.tick(); app.respond('duas pessoas na frente'); await pending;
  assert.equal(app.panel.innerHTML, 'duas pessoas na frente');
  assert.equal(app.panel.attributes['aria-busy'], 'false');
  assert.match(app.announcement.textContent, /duas pessoas/);
  const unchanged = app.tick(); app.respond('duas pessoas na frente'); await unchanged;
  assert.equal(app.panel.replacements, 1);
});

test('pausar descarta resposta em andamento e retomar inicia consulta nova', async () => {
  const app = queue();
  const stale = app.tick();
  app.pause.click();
  app.respond('resposta antiga'); await stale;
  assert.equal(app.panel.innerHTML, 'original');
  assert.equal(app.pause.attributes['aria-pressed'], 'true');
  assert.equal([...app.timers.values()].some(timer => timer.delay === 5000), false);
  app.pause.click(); app.respond('posição atual');
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(app.panel.innerHTML, 'posição atual');
  assert.equal(app.pause.attributes['aria-pressed'], 'false');
});
