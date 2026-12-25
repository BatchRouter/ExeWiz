import { Tally } from "./Tally.js";
import { summarize } from "./orbit.js";

function changed(a: Uint8Array, b: Uint8Array) {
  return a.length === b.length && a.some((v, i) => v !== b[i]) && a.some(v => v > 100 && v < 255);
}

/** Take two framebuffer readings and time the entire six-second cycle. */
export class Trial {
  private intervals: number[] = [];
  private start = 0;
  private first?: [Uint8Array, Uint8Array];
  private results?: Record<string, boolean>;

  advance(now: number, interval: number, capture: () => [Uint8Array, Uint8Array]) {
    if (!this.first) {
      this.first = capture();
      this.start = now;
    } else this.intervals.push(interval);

    const elapsed = now - this.start;
    if (elapsed >= 1500 && !this.results) {
      const [shape, track] = capture();
      const probe = new Tally("1");
      this.results = {
        shape: changed(this.first[0], shape),
        image: changed(this.first[1], track),
        tally: probe.apply("undo") === 0 && probe.apply("add") === 1 &&
          probe.apply("add") === 1 && probe.apply("reset") === 0,
      };
    }
    if (elapsed < 6000 || !this.results) return { text: "Measuring " + (elapsed / 1000).toFixed(1) + " / 6 s" };
    const failed = Object.entries(this.results).filter(([, ok]) => !ok).map(([name]) => name);
    const text = (3 - failed.length) + " passed · " + failed.length + " failed · 2 untested (physical GPU and audio)";
    return { text: text + " " + failed.join(", "), summary: summarize(this.intervals), failures: failed.length };
  }
}
