import { basename } from 'node:path';
import { savePath } from './exewiz-sdk.mjs';

if (basename(savePath('tally')) !== 'slot-tally.txt') process.exit(2);
try {
  savePath('../escape');
  process.exit(2);
} catch (error) {
  if (!(error instanceof TypeError)) throw error;
}
const count = Number(process.argv[2]);
const actions = { add: Math.min(count + 1, 999), undo: Math.max(count - 1, 0), reset: 0 };
if (!Object.hasOwn(actions, process.argv[3])) process.exit(2);
console.log(actions[process.argv[3]]);
