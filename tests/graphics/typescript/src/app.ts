import { Tally } from "./Tally.js";
import { Shape } from "./Shape.js";
import { Trial } from "./Trial.js";
import { orbit, summarize } from "./orbit.js";

const element = (id: string) => document.getElementById(id)!;
const run = document.querySelector<HTMLButtonElement>("#run")!;
const status = element("status");

function error(message: unknown) {
  run.disabled = true;
  status.textContent = String(message);
  status.classList.add("error");
}

window.addEventListener("keydown", event => {
  if (event.key === "Escape") window.close();
  if (event.key === "ArrowRight") element("add").click();
  if (event.key === "ArrowLeft") element("undo").click();
  if (event.key.toLowerCase() === "r") element("reset").click();
});
window.addEventListener("error", event => error(event.message));

async function open() {
  const count = new Tally(new URLSearchParams(location.search).get("limit") ?? "");
  for (const action of ["add", "undo", "reset"] as const) {
    element(action).onclick = () => { element("count").textContent = String(count.apply(action)); };
  }

  const canvas = document.querySelector<HTMLCanvasElement>("#scene")!;
  const shape = new Shape(canvas);
  const software = /llvmpipe|swiftshader|softpipe|software/i.test(shape.renderer);
  element("renderer").textContent = (software ? "Software / " : "WebGL 2 / ") + shape.renderer;

  const image = new Image();
  image.src = "assets/planet.svg";
  await image.decode();
  if (image.width !== 72 || image.height !== 56) throw Error("Unexpected image size");
  const track = document.querySelector<HTMLCanvasElement>("#track")!;
  const surface = track.getContext("2d", { willReadFrequently: true })!;
  const capture = (): [Uint8Array, Uint8Array] => [
    shape.snapshot(),
    new Uint8Array(surface.getImageData(0, 0, track.width, track.height).data.buffer),
  ];
  let trial: Trial | undefined;
  let previous = 0;
  let summary: ReturnType<typeof summarize> | undefined;
  const recent: number[] = [];
  const begin = performance.now();

  run.disabled = false;
  status.textContent = "Ready. Use the arrow keys to change the tally.";
  run.onclick = () => {
    trial = new Trial();
    summary = undefined;
    status.classList.remove("error");
  };

  function update(now: number) {
    const ms = now - begin;
    const { angle, mix, x, y } = orbit(ms);
    const side = Math.round(canvas.clientWidth * devicePixelRatio);
    if (track.width !== track.clientWidth || track.height !== track.clientHeight || canvas.width !== side) {
      track.width = track.clientWidth;
      track.height = track.clientHeight;
      if (trial) trial = new Trial();
    }
    shape.draw(side, angle, mix);
    surface.clearRect(0, 0, track.width, track.height);
    surface.drawImage(image, x * (track.width - image.width), y * (track.height - image.height));
    element("phase").textContent = Math.round(100 * mix) + "% sphere";
    element("time").textContent = (ms / 1000).toFixed(1) + " s";

    const delta = now - previous;
    if (previous) recent.push(delta);
    if (recent.length > 100) recent.shift();
    previous = now;
    if (trial) {
      const reading = trial.advance(now, delta, capture);
      status.textContent = reading.text;
      if (reading.summary) {
        summary = reading.summary;
        status.classList.toggle("error", Boolean(reading.failures));
        trial = undefined;
      }
    }
    if (recent.length) {
      const { fps, median, p95 } = summary ?? summarize(recent);
      element("metrics").textContent = fps.toFixed(1) + " FPS    Median " + median.toFixed(1) +
        " ms    p95 " + p95.toFixed(1) + " ms";
    }
    requestAnimationFrame(update);
  }
  requestAnimationFrame(update);
}
open().catch(error);
