import { readFileSync, writeFileSync } from 'node:fs';

export function transform() {
  const b = readFileSync('input.bin');
  if (b.length !== 2000) process.exit(2);
  for (let i = 16; i < 1040; i += 4) {
    for (let j = i; j < i + 3; j++) b[j] = Math.floor((b[j] * b[i + 3] + 127) / 255);
  }
  for (let i = 1040; i < b.length; i += 2) {
    b.writeInt16LE(Math.trunc(b.readInt16LE(i) * 0.5), i);
  }
  writeFileSync('output.bin', b);
}
