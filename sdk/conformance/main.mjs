import { readFileSync, writeFileSync } from 'node:fs';
import { basename } from 'node:path';
import { savePath } from './exewiz-sdk.mjs';

if (basename(savePath('tally')) !== 'slot-tally.txt') process.exit(2);
try {
  savePath('../escape');
  process.exit(2);
} catch (error) {
  if (!(error instanceof TypeError)) throw error;
}
if (process.argv[3] === 'media') {
  const b = readFileSync('input.bin');
  if (b.length !== 2000) process.exit(2);
  for (let i = 16; i < 1040; i += 4) {
    for (let j = i; j < i + 3; j++) b[j] = Math.floor((b[j] * b[i + 3] + 127) / 255);
  }
  for (let i = 1040; i < b.length; i += 2) {
    b.writeInt16LE(Math.trunc(b.readInt16LE(i) * 0.5), i);
  }
  writeFileSync('output.bin', b);
  process.exit(0);
}
const count = Number(process.argv[2]);
const actions = { add: Math.min(count + 1, 999), undo: Math.max(count - 1, 0), reset: 0 };
if (!Object.hasOwn(actions, process.argv[3])) process.exit(2);
console.log(actions[process.argv[3]]);
