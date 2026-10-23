import { createPlayableHost } from '../kit/host.js';
import { exportPlayable, NETWORKS } from '../kit/exporter.js';
import { createStore } from './store.js';
import './styles.css';

const el = (tag, attrs = {}, ...children) => { const node = document.createElement(tag); for (const [key, value] of Object.entries(attrs)) key === 'class' ? node.className = value : key.startsWith('on') ? node.addEventListener(key.slice(2).toLowerCase(), value) : node.setAttribute(key, value); node.append(...children.filter((x) => x != null)); return node; };
const button = (text, run, active = false) => el('button', { onclick: run, class: active ? 'active' : '' }, text);

export function startStudio(root, pack) {
  const store = createStore(pack.plugin.newProject()), ui = { selected: Object.keys(store.project.scene.nodes)[0] || null, view: 'scene', panel: 'inspector' };
  let host = null;
  const top = el('header', { class: 'topbar' }), left = el('aside', { class: 'panel' }), center = el('main', { class: 'center' }), right = el('aside', { class: 'panel' }), status = el('footer', { class: 'status' });
  root.replaceChildren(el('div', { class: 'shell' }, top, el('div', { class: 'workspace' }, left, center, right), status));

  const saveDownload = (name, text, type = 'application/json') => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); };
  const setPanel = (name) => { ui.panel = name; render(); };
  const setView = (name) => { ui.view = name; render(); };

  function renderTop() {
    top.replaceChildren(el('strong', {}, `${pack.displayName} Studio`), el('span', { class: 'badge' }, 'Core 1.0'), el('span', { class: 'spacer' }), button('Undo', () => store.undo()), button('Redo', () => store.redo()), button('Save Project', () => saveDownload(`${store.project.name}.json`, JSON.stringify(store.project, null, 2))));
  }
  function renderLeft() {
    left.replaceChildren(el('h2', {}, 'Hierarchy'), el('div', { class: 'tree' }, ...Object.values(store.project.scene.nodes).map((node) => button(node.name, () => { ui.selected = node.id; setPanel('inspector'); }, ui.selected === node.id))), el('h2', {}, 'Levels'), ...((pack.levelBrowser?.list?.() || pack.plugin.samples || []).map((item) => el('div', { class: 'card' }, item.name || item.id, button('Load', () => store.update('Load level', (p) => { p.resources.level = pack.levelBrowser?.load?.(item.id) || structuredClone(item.level); }))))));
  }
  function mountViewport(box) {
    host?.destroy(); host = createPlayableHost(box, pack, store.project, { mode: ui.view === 'game' ? 'playtest' : 'edit' });
  }
  function renderCenter() {
    const tabs = el('nav', { class: 'tabs' }, button('Scene', () => setView('scene'), ui.view === 'scene'), button('Game', () => setView('game'), ui.view === 'game'));
    const box = el('div', { class: 'viewport' }, el('div'));
    center.replaceChildren(tabs, box); requestAnimationFrame(() => mountViewport(box.firstChild));
  }
  function inspectorContent() {
    const node = store.project.scene.nodes[ui.selected];
    if (!node) return el('div', { class: 'content muted' }, 'Select an object.');
    const area = el('textarea', {}, JSON.stringify(node, null, 2));
    return el('div', { class: 'content' }, el('h3', {}, node.name), area, button('Apply JSON', () => { try { const value = JSON.parse(area.value); store.update('Edit object', (p) => { p.scene.nodes[node.id] = value; }); } catch (error) { alert(error.message); } }));
  }
  function assetsContent() { const manifest = pack.adapter.assetManifest(pack.adapter.compileLevel(store.project.resources.level), store.project.ad || {}); return el('div', { class: 'content' }, el('h3', {}, 'Asset Manifest'), el('pre', {}, JSON.stringify(manifest, null, 2))); }
  function analysisContent() { const out = el('pre', { class: 'card' }, 'Not run'); return el('div', { class: 'content' }, el('h3', {}, 'Analysis'), button('Run bot', () => { const report = pack.bot?.run?.(structuredClone(store.project.resources.level), { seed: 1 }) || { unavailable: true }; out.textContent = JSON.stringify(report, null, 2); }), out); }
  function adContent() { const network = el('select', {}, ...NETWORKS.map((x) => el('option', { value: x }, x))); network.value = store.project.ad?.network || 'generic'; const url = el('input', { value: store.project.ad?.storeUrls?.default || '' }); return el('div', { class: 'content' }, el('h3', {}, 'Ad Configuration'), el('div', { class: 'row' }, el('label', {}, 'Network'), network), el('div', { class: 'row' }, el('label', {}, 'Store URL'), url), button('Apply', () => store.update('Ad settings', (p) => { p.ad ||= {}; p.ad.network = network.value; p.ad.storeUrls = { ...(p.ad.storeUrls || {}), default: url.value }; })) ); }
  function publishContent() { const report = el('pre', { class: 'card' }, 'No export yet'); return el('div', { class: 'content' }, el('h3', {}, 'Publish / Export'), button('Build playable', () => { const out = exportPlayable(pack, store.project, store.project.ad?.network || 'generic'); report.textContent = JSON.stringify({ network: out.network, fileName: out.fileName, bytes: out.bytes, warnings: out.warnings }, null, 2); saveDownload(out.fileName, out.html, 'text/html'); }), report); }
  function optimizationContent() { const manifest = pack.adapter.assetManifest(pack.adapter.compileLevel(store.project.resources.level), store.project.ad || {}); const bytes = new TextEncoder().encode(JSON.stringify(store.project)).length; return el('div', { class: 'content' }, el('h3', {}, 'Optimization'), el('div', { class: 'card' }, `Project JSON: ${bytes} bytes`), el('div', { class: 'card' }, `Assets: ${manifest.files?.length || 0} files / ${manifest.bytes || 0} bytes`)); }
  function historyContent() { const h = store.history(); return el('div', { class: 'content' }, el('h3', {}, 'History'), ...h.past.map((x) => el('div', { class: 'card' }, x)), el('p', { class: 'muted' }, `${h.future.length} redo entries`)); }
  function renderRight() {
    const names = ['inspector', 'assets', 'analysis', 'ad', 'optimization', 'publish', 'history'];
    const bodies = { inspector: inspectorContent, assets: assetsContent, analysis: analysisContent, ad: adContent, optimization: optimizationContent, publish: publishContent, history: historyContent };
    right.replaceChildren(el('div', { class: 'right-tabs' }, ...names.map((name) => button(name[0].toUpperCase() + name.slice(1), () => setPanel(name), ui.panel === name))), bodies[ui.panel]());
  }
  function renderStatus() { const issues = pack.plugin.validate(store.project) || []; status.replaceChildren(el('span', {}, `${Object.keys(store.project.scene.nodes).length} objects`), el('span', {}, `${issues.length} issues`), el('span', { class: 'spacer' }), el('span', {}, pack.id)); }
  function render() { renderTop(); renderLeft(); renderCenter(); renderRight(); renderStatus(); window.__studio = { ready: true, pack: pack.id, store, ui, host }; }
  store.subscribe(render);
  return { store, destroy() { host?.destroy(); root.replaceChildren(); } };
}
