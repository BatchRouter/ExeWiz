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
if (process.argv[3] === 'http') {
  const { createConnection } = await import('node:net');
  const socket = createConnection({ host: '127.0.0.1', port: Number(process.argv[2]) });
  socket.write('GET /probe HTTP/1.0\r\n\r\n');
  const header = Buffer.from('HTTP/1.0 200 OK\r\nContent-Length: 8\r\n\r\n');
  let data = Buffer.alloc(0);
  for await (const chunk of socket) {
    if (data.length + chunk.length > 128) process.exit(2);
    data = Buffer.concat([data, chunk]);
  }
  if (data.length !== header.length + 8 || !data.subarray(0, header.length).equals(header)) process.exit(2);
  process.stdout.write(data.subarray(header.length));
} else if (process.argv[3] === 'media') {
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
} else {
  const count = Number(process.argv[2]);
  const actions = { add: Math.min(count + 1, 999), undo: Math.max(count - 1, 0), reset: 0 };
  if (!Object.hasOwn(actions, process.argv[3])) process.exit(2);
  console.log(actions[process.argv[3]]);
}
