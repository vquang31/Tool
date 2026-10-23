export const COLS = 4, ROWS = 5;
const inside = (c, r) => c >= 0 && c < COLS && r >= 0 && r < ROWS;
const lenOf = (car) => car.len || 2;
export function occupancy(cars, skip = -1) {
  const out = new Uint8Array(COLS * ROWS);
  cars.forEach((car, index) => {
    if (!car || index === skip) return;
    for (let n = 0; n < lenOf(car); n++) { const c = car.h ? car.c + n : car.c, r = car.h ? car.r : car.r + n; if (inside(c, r)) out[r * COLS + c] = 1; }
  });
  return out;
}
export function slide(cars, index, direction) {
  const car = cars[index]; if (!car) return null;
  const occ = occupancy(cars, index), size = car.h ? COLS : ROWS, len = lenOf(car); let pos = car.h ? car.c : car.r, start = pos;
  for (;;) {
    const entering = direction > 0 ? pos + len : pos - 1;
    if (entering >= 0 && entering < size && (car.h ? occ[car.r * COLS + entering] : occ[entering * COLS + car.c])) break;
    pos += direction;
    if (direction > 0 ? pos >= size : pos + len - 1 < 0) return { exit: true };
  }
  if (pos === start) return null;
  return car.h ? { c: pos, r: car.r, exit: false } : { c: car.c, r: pos, exit: false };
}
export function applyMove(cars, index, result) { const next = cars.map((x) => x && { ...x }); next[index] = result.exit ? null : { ...next[index], c: result.c, r: result.r }; return next; }
const keyOf = (cars) => cars.map((x) => x ? `${x.c},${x.r},${x.h ? 1 : 0}` : 'x').join('|');
export function solve(input, maxStates = 300000) {
  const start = input.map((x) => x && { ...x }), queue = [start], seen = new Map([[keyOf(start), null]]);
  for (let q = 0; q < queue.length; q++) for (let i = 0; i < queue[q].length; i++) for (const d of [-1, 1]) {
    const result = slide(queue[q], i, d); if (!result) continue; const next = applyMove(queue[q], i, result), key = keyOf(next); if (seen.has(key)) continue;
    seen.set(key, { prev: keyOf(queue[q]), i, d, result }); if (next.every((x) => !x)) { const moves = []; for (let k = key; seen.get(k); k = seen.get(k).prev) moves.push({ i: seen.get(k).i, d: seen.get(k).d, ...seen.get(k).result }); return moves.reverse(); }
    if (seen.size > maxStates) return null; queue.push(next);
  }
  return null;
}
