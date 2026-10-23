import { clone } from '../kit/game-pack.js';

export function createStore(initial) {
  let project = clone(initial), past = [], future = [], listener = () => {};
  const notify = () => listener(project);
  return {
    get project() { return project; },
    subscribe(fn) { listener = fn; notify(); return () => { listener = () => {}; }; },
    update(label, mutate) { past.push({ label, value: clone(project) }); future = []; const next = clone(project); mutate(next); project = next; notify(); },
    replace(next, label = 'Replace project') { past.push({ label, value: clone(project) }); future = []; project = clone(next); notify(); },
    undo() { const item = past.pop(); if (!item) return; future.push({ label: item.label, value: clone(project) }); project = item.value; notify(); },
    redo() { const item = future.pop(); if (!item) return; past.push({ label: item.label, value: clone(project) }); project = item.value; notify(); },
    history() { return { past: past.map((x) => x.label), future: future.map((x) => x.label) }; },
  };
}
