export function tally(text) {
  const max = Number(text);
  if (!/^[0-9]{1,3}(?:\r?\n)?$/.test(text) || !max) throw Error("Invalid tally limit");
  let value = 0;
  return action => {
    switch (action) {
      case "add": value = Math.min(max, value + 1); break;
      case "undo": value = Math.max(0, value - 1); break;
      case "reset": value = 0; break;
      default: throw Error("Unknown tally action");
    }
    return value;
  };
}

export function pose(seconds) {
  const angle = seconds % 6 * Math.PI / 3;
  const wave = period => 1 - Math.abs(2 * (seconds % period) / period - 1);
  return { angle, morph: (1 - Math.cos(angle)) / 2, x: wave(4), y: wave(3) };
}

export function metrics(intervals) {
  const sorted = intervals.toSorted((a, b) => a - b);
  const n = sorted.length;
  const median = (sorted[(n - 1) >> 1] + sorted[n >> 1]) / 2;
  const p95 = sorted[Math.ceil(n * 0.95) - 1];
  const fps = 1000 * n / intervals.reduce((a, b) => a + b, 0);
  return [fps, median, p95].map(v => v.toFixed(1));
}
