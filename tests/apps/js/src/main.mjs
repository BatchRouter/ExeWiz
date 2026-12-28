import { nextCount } from './app/counter.mjs';
import { transform } from './app/media.mjs';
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
  transform();
} else {
  try {
    console.log(nextCount(Number(process.argv[2]), process.argv[3]));
  } catch {
    process.exit(2);
  }
}
