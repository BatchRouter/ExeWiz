import { readFileSync } from 'node:fs';

export function nextCount(count, action) {
  const raw = readFileSync('assets/counter/limit.txt', 'ascii').trim();
  if (!/^\d+$/.test(raw)) throw new Error('Invalid counter limit');
  const actions = { add: Math.min(count + 1, Number(raw)), undo: Math.max(count - 1, 0), reset: 0 };
  if (!Object.hasOwn(actions, action)) throw new Error('Invalid action');
  return actions[action];
}
