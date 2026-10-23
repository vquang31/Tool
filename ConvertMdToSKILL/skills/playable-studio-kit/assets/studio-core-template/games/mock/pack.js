const DEFAULT_LEVEL = { title: 'Mock Stage', objects: [{ id: 'cube', x: 0, y: .5, z: 0, color: '#4f8cff' }] };

function createSim(level, { seed = 1 } = {}) {
  let time = 0, active = false, state = seed >>> 0;
  return {
    level, get time() { return time; }, get active() { return active; },
    step(dt) { time += dt; state = (1664525 * state + 1013904223) >>> 0; },
    act() { active = !active; return { ok: true }; },
    snapshot: () => ({ time, active }),
    digest: () => `${Math.round(time * 1000)}:${active}:${state}`,
  };
}

export default {
  id: 'mock', displayName: 'Mock Game', globalName: '__PLAYABLE_GAME__',
  adapter: {
    compileLevel: (level) => structuredClone(level || DEFAULT_LEVEL),
    createSim,
    createRenderer({ THREE, scene, camera }, sim) {
      scene.add(new THREE.HemisphereLight(0xffffff, 0x334455, 2));
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial({ color: sim.level.objects?.[0]?.color || '#4f8cff' }));
      mesh.position.set(0, .5, 0); scene.add(mesh); camera.position.set(3, 2.5, 4); camera.lookAt(0, .5, 0);
      return { update() { mesh.rotation.y += .005; mesh.material.color.set(sim.active ? '#ffca4f' : sim.level.objects?.[0]?.color || '#4f8cff'); } };
    },
    assetManifest: () => ({ files: [], bytes: 0 }),
  },
  input: { onPointer: ({ sim }) => sim.act({ type: 'toggle' }) },
  bot: { run: (level) => ({ ok: true, moves: [{ type: 'toggle' }], score: 100, level }) },
  export: { bundle: () => `(()=>{const a=document.getElementById('app'),c=document.createElement('canvas'),x=c.getContext('2d');a.append(c);let on=0;function r(){c.width=innerWidth;c.height=innerHeight;x.fillStyle='#152033';x.fillRect(0,0,c.width,c.height);x.fillStyle=on?'#ffca4f':'#4f8cff';x.fillRect(c.width/2-60,c.height/2-60,120,120)}addEventListener('resize',r);c.onclick=()=>{on=!on;r()};r()})()` },
  plugin: {
    newProject: () => ({ v: 1, id: `mock-${Date.now()}`, game: 'mock', name: 'Mock Project', scene: { nodes: { cube: { id: 'cube', name: 'Cube', components: [{ type: 'MockObject', props: { color: '#4f8cff' } }], children: [] } } }, resources: { level: structuredClone(DEFAULT_LEVEL), levelNumber: 1 }, assets: [], ad: { network: 'generic', storeUrls: { default: 'https://example.com' } }, meta: {} }),
    components: [{ type: 'MockObject', fields: [{ key: 'color', kind: 'color' }] }], views: {}, panels: [], validate: () => [], samples: [{ id: 'default', name: 'Default', level: DEFAULT_LEVEL }],
  },
  viewport: { componentTraits: { MockObject: { pickPriority: 1 } } },
};
