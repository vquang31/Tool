import mock from './mock/pack.js';
import jamSort from './jam-sort/pack.js';
export const packs = { mock, 'jam-sort': jamSort };
export const pickPack = (id = new URLSearchParams(location.search).get('game') || 'mock') => packs[id] || mock;
