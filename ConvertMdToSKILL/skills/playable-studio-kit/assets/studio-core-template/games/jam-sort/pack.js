import { applyMove, slide, solve } from './solver.js';

const LEVEL = { cols: 4, rows: 5, cell: 1.4, moves: 12, cars: [
  { c: 1, r: 4, h: true, len: 2, color: '#ef5350' }, { c: 1, r: 1, h: false, len: 2, color: '#4285f4' },
  { c: 0, r: 0, h: false, len: 2, color: '#4285f4' }, { c: 0, r: 2, h: false, len: 2, color: '#ef5350' },
  { c: 3, r: 1, h: false, len: 2, color: '#ffca28' }, { c: 3, r: 3, h: false, len: 2, color: '#ef5350' },
  { c: 2, r: 1, h: false, len: 3, color: '#4285f4' }, { c: 1, r: 0, h: true, len: 3, color: '#ffca28' },
] };

const makeSim = (level) => {
  let cars = level.cars.map((x) => ({ ...x })), time = 0, moves = 0;
  return { level, get cars() { return cars; }, get time() { return time; }, get moves() { return moves; }, get done() { return cars.every((x) => !x); },
    step(dt) { time += dt; }, act({ index, direction }) { const result = slide(cars, index, direction); if (!result) return { ok: false }; cars = applyMove(cars, index, result); moves++; return { ok: true, result }; },
    snapshot: () => ({ cars: cars.map((x) => x && { ...x }), time, moves }), digest: () => JSON.stringify([cars, Math.round(time * 1000), moves]) };
};

export default {
  id: 'jam-sort', displayName: 'Jam Sort', globalName: '__PLAYABLE_GAME__',
  adapter: {
    compileLevel: (level) => structuredClone(level?.cars ? level : LEVEL), createSim: makeSim,
    createRenderer({ THREE, scene, camera }, sim) {
      scene.add(new THREE.HemisphereLight(0xffffff, 0x334455, 2)); const floor = new THREE.Mesh(new THREE.PlaneGeometry(7, 8), new THREE.MeshStandardMaterial({ color: 0x263750 })); floor.rotation.x = -Math.PI / 2; scene.add(floor);
      const meshes = sim.cars.map((car) => { const mesh = new THREE.Mesh(new THREE.BoxGeometry(car.h ? car.len * 1.15 : 1, .55, car.h ? 1 : car.len * 1.15), new THREE.MeshStandardMaterial({ color: car.color })); scene.add(mesh); return mesh; });
      camera.position.set(7, 9, 8); camera.lookAt(0, 0, 0);
      return { update() { meshes.forEach((mesh, i) => { const car = sim.cars[i]; mesh.visible = !!car; if (car) mesh.position.set((car.c - 1.5 + (car.h ? (car.len - 1) / 2 : 0)) * 1.4, .3, (car.r - 2 + (!car.h ? (car.len - 1) / 2 : 0)) * 1.4); }); } };
    }, assetManifest: () => ({ files: [], bytes: 0 }),
  },
  input: { onPointer: ({ sim }) => { const move = solve(sim.cars)?.[0]; if (move) sim.act({ index: move.i, direction: move.d }); } },
  bot: { run: (level) => { const moves = solve(level.cars); return { ok: !!moves, moves, score: moves ? Math.max(0, 100 - moves.length * 5) : 0 }; } },
  export: { bundle: (project) => `(()=>{const L=${JSON.stringify(project.resources.level)},a=document.getElementById('app'),c=document.createElement('canvas'),x=c.getContext('2d');a.append(c);function r(){c.width=innerWidth;c.height=innerHeight;x.fillStyle='#152033';x.fillRect(0,0,c.width,c.height);const s=Math.min(c.width/7,c.height/8);L.cars.forEach(k=>{x.fillStyle=k.color;x.fillRect(c.width/2+(k.c-2)*s,c.height/2+(k.r-2.5)*s,(k.h?k.len:1)*s-3,(k.h?1:k.len)*s-3)})}addEventListener('resize',r);r()})()` },
  plugin: {
    newProject: () => ({ v: 1, id: `jam-${Date.now()}`, game: 'jam-sort', name: 'Jam Sort Project', scene: { nodes: Object.fromEntries(LEVEL.cars.map((car, i) => [`car-${i}`, { id: `car-${i}`, name: `Car ${i + 1}`, components: [{ type: 'JamCar', props: { ...car } }], children: [] }])) }, resources: { level: structuredClone(LEVEL), levelNumber: 1 }, assets: [], ad: { network: 'generic', storeUrls: { default: 'https://example.com' } }, meta: {} }),
    components: [{ type: 'JamCar', fields: [{ key: 'color', kind: 'color' }, { key: 'len', kind: 'number' }, { key: 'h', kind: 'bool' }] }], views: {}, panels: ['Solver'], validate: (project) => solve(project.resources.level.cars) ? [] : [{ severity: 'error', message: 'Level has no solution' }], samples: [{ id: 'default', name: 'Jam Sort', level: LEVEL }],
  },
  viewport: { componentTraits: { JamCar: { pickPriority: 1 } } }, levelBrowser: { list: () => [{ id: 1, name: 'Jam Sort' }], load: () => structuredClone(LEVEL) },
};
