const REQUIRED_ADAPTER = ['compileLevel', 'createSim', 'createRenderer', 'assetManifest'];
const REQUIRED_PLUGIN = ['newProject', 'components', 'views', 'panels', 'validate'];

export function validateGamePack(pack) {
  const errors = [];
  if (!pack || typeof pack !== 'object') return ['GamePack must be an object'];
  if (!/^[a-z0-9][a-z0-9-]*$/.test(pack.id || '')) errors.push('id must be kebab-case');
  for (const key of ['displayName', 'globalName']) if (!pack[key]) errors.push(`${key} is required`);
  for (const method of REQUIRED_ADAPTER) if (typeof pack.adapter?.[method] !== 'function') errors.push(`adapter.${method} is required`);
  for (const key of REQUIRED_PLUGIN) if (pack.plugin?.[key] === undefined) errors.push(`plugin.${key} is required`);
  if (typeof pack.plugin?.newProject !== 'function') errors.push('plugin.newProject must be a function');
  if (typeof pack.plugin?.validate !== 'function') errors.push('plugin.validate must be a function');
  return errors;
}

export function assertGamePack(pack) {
  const errors = validateGamePack(pack);
  if (errors.length) throw new Error(`Invalid GamePack:\n${errors.join('\n')}`);
  return pack;
}

export const levelOf = (project) => project?.resources?.level ?? {};
export const clone = (value) => structuredClone(value);
