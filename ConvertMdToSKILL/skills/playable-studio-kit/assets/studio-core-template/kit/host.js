import * as THREE from 'three';
import { assertGamePack, levelOf } from './game-pack.js';

export function createPlayableHost(container, rawPack, project, options = {}) {
  const pack = assertGamePack(rawPack);
  const compiled = pack.adapter.compileLevel(levelOf(project), { project });
  const sim = pack.adapter.createSim(compiled, { seed: options.seed ?? 1, settings: project.ad || {}, mode: options.mode || 'playtest' });
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(options.background || '#152033');
  const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 1000);
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  container.replaceChildren(renderer.domElement);
  const view = pack.adapter.createRenderer({ THREE, scene, camera, renderer, container }, sim, { mode: options.mode || 'playtest' }) || {};
  let running = true, last = performance.now(), carry = 0;
  const step = 1 / 60;
  const resize = () => {
    const w = Math.max(1, container.clientWidth), h = Math.max(1, container.clientHeight);
    renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); view.resize?.(w, h);
  };
  const ro = new ResizeObserver(resize); ro.observe(container); resize();
  const frame = (now) => {
    if (!running) return;
    carry = Math.min(.25, carry + (now - last) / 1000); last = now;
    while (carry >= step) { sim.step(step); carry -= step; }
    view.update?.(sim, now / 1000); renderer.render(scene, camera); requestAnimationFrame(frame);
  };
  renderer.domElement.addEventListener('pointerdown', (event) => pack.input?.onPointer?.({ sim, view, project, renderer, camera }, event));
  requestAnimationFrame(frame);
  return { pack, project, sim, scene, camera, renderer, view, step: (dt = step) => sim.step(dt), destroy() { running = false; ro.disconnect(); view.dispose?.(); renderer.dispose(); container.replaceChildren(); } };
}
