import { createPlayableHost } from '../kit/host.js';
import { pickPack } from '../games/index.js';
const pack = pickPack();
const project = pack.plugin.newProject();
window.__playable = createPlayableHost(document.querySelector('#app'), pack, project, { mode: 'playable' });
