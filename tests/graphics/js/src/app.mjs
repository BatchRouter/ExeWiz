import { tally, pose, metrics } from "./model.mjs";
import { createScene } from "./graphics.mjs";

const byId = id => document.getElementById(id);
const result = byId("status");
function fail(error) {
  result.className = "error";
  result.textContent = String(error);
  byId("run").disabled = true;
}

document.addEventListener("keydown", event => {
  if (event.key === "Escape") window.close();
  const id = { ArrowRight: "add", ArrowLeft: "undo", r: "reset" }[event.key];
  if (id) byId(id).click();
});

async function start() {
  const scene = createScene(byId("scene"));
  const planet = new Image();
  planet.src = "../assets/planet.svg";
  await planet.decode();
  const response = await fetch("../assets/limit.txt");
  if (!response.ok) throw Error("Missing tally limit");
  const change = tally(await response.text());
  for (const id of ["add", "undo", "reset"]) {
    byId(id).onclick = () => { byId("count").value = change(id); };
  }
  const track = byId("track");
  const ctx = track.getContext("2d", { willReadFrequently: true });
  byId("renderer").textContent = (scene.software ? "Software / " : "WebGL 2 / ") + scene.name;
  result.textContent = "Ready. Use the arrow keys to change the tally.";
  const run = byId("run");
  let test, previous, frozen = false;
  const recent = [];
  run.disabled = false;
  run.onclick = () => {
    test = { samples: [] };
    frozen = false;
    result.className = "";
  };
  const changed = (a, b) => a.length === b.length && new Set(a).size > 8 && a.some((v, i) => v !== b[i]);
  const start = performance.now();

  function frame(now) {
    const seconds = (now - start) / 1000;
    const state = pose(seconds);
    scene.draw(state);
    if (track.width !== track.clientWidth || track.height !== track.clientHeight) {
      track.width = track.clientWidth;
      track.height = track.clientHeight;
      if (test) run.click();
    }
    ctx.clearRect(0, 0, track.width, track.height);
    ctx.drawImage(planet, (track.width - planet.width) * state.x, (track.height - planet.height) * state.y);
    byId("phase").textContent = Math.round(state.morph * 100) + "% sphere";
    byId("time").textContent = seconds.toFixed(1) + " s";
    if (previous !== undefined) {
      recent.push(now - previous);
      if (recent.length > 120) recent.shift();
    }
    if (test) {
      test.start ??= now;
      const elapsed = now - test.start;
      result.textContent = "Testing animation · " + (elapsed / 1000).toFixed(1) + " / 6 s";
      if (elapsed) test.samples.push(now - previous);
      if (!test.shape || (!test.checks && elapsed >= 1500)) {
        const shape = scene.read();
        const image = ctx.getImageData(0, 0, track.width, track.height).data;
        if (!test.shape) Object.assign(test, { shape, image });
        else {
          const counter = tally("1");
          test.checks = {
            geometry: changed(test.shape, shape), motion: changed(test.image, image),
            decode: planet.naturalWidth === 72 && planet.naturalHeight === 56,
            tally: counter("undo") === 0 && counter("add") === 1 && counter("add") === 1 && counter("reset") === 0,
          };
        }
      }
      if (elapsed >= 6000) {
        const failures = Object.keys(test.checks).filter(key => !test.checks[key]);
        result.textContent = (4 - failures.length) + " passed · " + failures.length +
          " failed · 2 untested (physical GPU and audio) " + failures.join(", ");
        result.className = failures.length ? "error" : "";
        frozen = true;
      }
    }
    if ((!frozen && recent.length) || (test && frozen)) {
      const [fps, median, high] = metrics(frozen ? test.samples : recent);
      byId("metrics").textContent = fps + " FPS    Median " + median + " ms    p95 " + high + " ms";
    }
    if (frozen) test = null;
    previous = now;
    requestAnimationFrame(frame);
  }
  window.addEventListener("error", event => fail(event.message));
  requestAnimationFrame(frame);
}
start().catch(fail);
