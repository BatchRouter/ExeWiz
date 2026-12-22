/** Calculate one frame from elapsed milliseconds, independent of frame rate. */
export function orbit(ms: number) {
  const turn = (ms % 6000) / 6000;
  const angle = turn * 2 * Math.PI;
  const mix = Math.sin(Math.PI * turn) ** 2;
  const reflect = (half: number) => 1 - Math.abs((ms % (half * 2)) - half) / half;
  return { angle, mix, x: reflect(2000), y: reflect(1500) };
}

export function summarize(deltas: number[]) {
  const values = deltas.toSorted((a, b) => a - b);
  const count = values.length;
  const sample = (p: number) => values[Math.ceil(count * p) - 1];
  const fps = 1000 * count / values.reduce((total, ms) => total + ms, 0);
  const median = (sample(0.5) + values[count >> 1]) / 2;
  return { fps, median, p95: sample(0.95) };
}
