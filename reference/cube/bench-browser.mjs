// Browser rendering benchmark for the cube: SVG as regesta draws it, Canvas 2D and WebGL.
// Timing model: "js" is the time inside the frame callback. For SVG it includes a forced
// style and layout flush (getBoundingClientRect), but paint, raster and GPU work happen after
// the callback, so they show only in the interval between requestAnimationFrame timestamps.
import { synth, SEED, mulberry32, checksum } from "./synth.mjs";
import { CAMERAS, DEG, cubeSetup, fitHeight, projector, projectorParams } from "./regesta-core.mjs";
import { projectRegesta, typedFloor, projectTyped, nearestRegesta, nearestTyped, minMaxLoop, pointerPositions, median, quantile } from "./kernels.mjs";

const W = 1280;
const H = 800;
const SCENE = { width: W, height: H };
const YAW_STEP = 0.5 * DEG;
const ABORT_MS = 5000;
const NS = [1e3, 2e3, 5e3, 1e4, 2e4, 5e4, 1e5, 2.23e5, 7.7e5];
const LIMITS = { svg: 1e5, canvas: 7.7e5, "canvas-arc": 2.23e5, webgl: 7.7e5 };
const HIT_QUERIES = 50;
const SVGNS = "http://www.w3.org/2000/svg";

const stage = document.getElementById("stage");
const out = document.getElementById("out");
const params = new URLSearchParams(location.search);
const log = (line) => {
  out.textContent += `\n${line}`;
};

// Loop bounds instead of the spread: the original setup throws above ~125k values.
const loopBounds = { min: (a) => minMaxLoop(a)[0], max: (a) => minMaxLoop(a)[1] };

function prepare(n) {
  const data = synth(n);
  const cube = cubeSetup(data.points, data.places, loopBounds);
  cube.height = fitHeight(SCENE, cube.corners);
  return { data, cube };
}

const viewAt = (i) => ({ yaw: CAMERAS.wuerfel.yaw + i * YAW_STEP, pitch: CAMERAS.wuerfel.pitch, zoom: 1 });

// A hidden page may fire requestAnimationFrame about once a second or never; after RAF_WAIT_MS
// without one the loop falls back to MessageChannel turns, which timer throttling does not
// slow down, so JS times are still measured while rAF intervals are not.
const RAF_WAIT_MS = 500;
function runFrames(frameFn, frames) {
  return new Promise((resolve) => {
    const js = [];
    const rafStamps = [];
    let i = 0;
    let token = 0;
    let stalled = false;
    let watchdog = 0;
    const channel = new MessageChannel();
    let pending = null;
    channel.port1.onmessage = () => pending && pending();
    const finish = (aborted) => resolve({ js, rafStamps, stalled, aborted, framesRun: i });
    const step = (ts, viaRaf) => {
      if (viaRaf) rafStamps.push(ts);
      const t0 = performance.now();
      frameFn(i);
      const dt = performance.now() - t0;
      js.push(dt);
      i++;
      if (dt > ABORT_MS) return finish(true);
      if (i >= frames) return finish(false);
      schedule();
    };
    const schedule = () => {
      const my = ++token;
      if (stalled) {
        pending = () => my === token && step(performance.now(), false);
        channel.port2.postMessage(0);
        return;
      }
      requestAnimationFrame((ts) => {
        if (my !== token) return;
        clearTimeout(watchdog);
        step(ts, true);
      });
      watchdog = setTimeout(() => {
        if (my !== token) return;
        stalled = true;
        step(performance.now(), false);
      }, RAF_WAIT_MS);
    };
    schedule();
  });
}

function summarise(run) {
  // The first frame carries the setup's paint, so it is dropped from both series.
  const js = run.js.slice(1);
  const intervals = [];
  for (let k = 2; k < run.rafStamps.length; k++) intervals.push(run.rafStamps[k] - run.rafStamps[k - 1]);
  const rafMedian = intervals.length ? median(intervals) : null;
  const jsMedian = js.length ? median(js) : null;
  let throttle = "no";
  if (run.stalled) throttle = "rAF stalled, MessageChannel fallback";
  else if (rafMedian !== null && rafMedian > 40 && jsMedian < rafMedian / 4) throttle = "likely (rAF interval far above JS time)";
  return {
    framesRun: run.framesRun,
    aborted: run.aborted,
    jsMedian,
    jsP95: js.length ? quantile(js, 0.95) : null,
    jsMax: js.length ? Math.max(...js) : null,
    rafFrames: run.rafStamps.length,
    rafMedian,
    rafP95: intervals.length ? quantile(intervals, 0.95) : null,
    throttled: throttle,
  };
}

const renderers = {
  svg(ctx) {
    const { data, cube } = ctx;
    const { points, places } = data;
    const t0 = performance.now();
    const svg = document.createElementNS(SVGNS, "svg");
    svg.setAttribute("width", W);
    svg.setAttribute("height", H);
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    const g = svg.appendChild(document.createElementNS(SVGNS, "g"));
    const dots = points.map(() => {
      const c = document.createElementNS(SVGNS, "circle");
      c.setAttribute("class", "it-dot");
      c.setAttribute("r", "2.5");
      return g.appendChild(c);
    });
    stage.append(svg);
    svg.getBoundingClientRect();
    const setup = performance.now() - t0;
    let screen = [];
    const frame = (i) => {
      const P = projector(SCENE, viewAt(i), cube.corners, cube.height);
      screen = projectRegesta(points, places, cube, P);
      // As update() writes them: cx, cy, opacity and the person classes on every circle.
      points.forEach((p, j) => {
        const q = screen[j];
        const dot = dots[j];
        dot.setAttribute("cx", q.x.toFixed(1));
        dot.setAttribute("cy", q.y.toFixed(1));
        dot.setAttribute("opacity", p.on ? "1" : "0.12");
        dot.classList.remove("is-pa", "is-pb", "is-pab");
      });
      svg.getBoundingClientRect();
    };
    return { setup, frame, teardown: () => svg.remove(), screen: () => screen };
  },

  canvas(ctx) {
    return canvas2d(ctx, false);
  },

  "canvas-arc"(ctx) {
    return canvas2d(ctx, true);
  },

  webgl(ctx) {
    const { data, cube } = ctx;
    const n = data.n;
    const t0 = performance.now();
    const floor = typedFloor(data, cube);
    const canvas = document.createElement("canvas");
    canvas.width = W;
    canvas.height = H;
    stage.append(canvas);
    const gl = canvas.getContext("webgl2", { antialias: false }) || canvas.getContext("webgl", { antialias: false });
    if (!gl) throw new Error("WebGL unavailable");
    const vs = `
      attribute vec4 a;
      uniform vec4 u_rot;
      uniform vec3 u_map;
      uniform vec2 u_size;
      varying float v_on;
      void main() {
        float xr = a.x * u_rot.x + a.z * u_rot.y;
        float zr = -a.x * u_rot.y + a.z * u_rot.x;
        float px = u_map.y + u_map.x * xr;
        float py = u_map.z - u_map.x * (a.y * u_rot.z + zr * u_rot.w);
        gl_Position = vec4(px / u_size.x * 2.0 - 1.0, 1.0 - py / u_size.y * 2.0, 0.0, 1.0);
        gl_PointSize = 3.0;
        v_on = a.w;
      }`;
    const fs = `
      precision mediump float;
      varying float v_on;
      void main() { gl_FragColor = vec4(0.12, 0.37, 0.55, v_on > 0.5 ? 1.0 : 0.12); }`;
    const compile = (type, src) => {
      const s = gl.createShader(type);
      gl.shaderSource(s, src);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      return s;
    };
    const prog = gl.createProgram();
    gl.attachShader(prog, compile(gl.VERTEX_SHADER, vs));
    gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
    gl.useProgram(prog);
    const verts = new Float32Array(n * 4);
    for (let i = 0; i < n; i++) {
      const k = data.place[i];
      verts[4 * i] = floor.fx[k];
      verts[4 * i + 1] = floor.py[i];
      verts[4 * i + 2] = floor.fz[k];
      verts[4 * i + 3] = data.on[i];
    }
    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, verts, gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(prog, "a");
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, 4, gl.FLOAT, false, 0, 0);
    const uRot = gl.getUniformLocation(prog, "u_rot");
    const uMap = gl.getUniformLocation(prog, "u_map");
    gl.uniform2f(gl.getUniformLocation(prog, "u_size"), W, H);
    gl.viewport(0, 0, W, H);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    gl.clearColor(0.98, 0.98, 0.98, 1);
    // A readback waits for the upload, so setup includes the transfer to the GPU.
    gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4));
    const setup = performance.now() - t0;
    const frame = (i) => {
      const q = projectorParams(SCENE, viewAt(i), cube.corners, cube.height);
      gl.uniform4f(uRot, q.cy, q.sy, q.cp, q.sp);
      gl.uniform3f(uMap, q.base, q.midX, q.midY);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.drawArrays(gl.POINTS, 0, n);
    };
    const teardown = () => {
      gl.deleteBuffer(buf);
      gl.getExtension("WEBGL_lose_context")?.loseContext();
      canvas.remove();
    };
    return { setup, frame, teardown, api: typeof WebGL2RenderingContext !== "undefined" && gl instanceof WebGL2RenderingContext ? "webgl2" : "webgl1" };
  },
};

function canvas2d(ctx, arc) {
  const { data, cube } = ctx;
  const n = data.n;
  const t0 = performance.now();
  const floor = typedFloor(data, cube);
  const sx = new Float32Array(n);
  const sy = new Float32Array(n);
  const canvas = document.createElement("canvas");
  // Fixed 1280 x 800 backing store regardless of devicePixelRatio, so every machine fills the same pixels.
  canvas.width = W;
  canvas.height = H;
  stage.append(canvas);
  const g = canvas.getContext("2d");
  g.fillStyle = "#1f5f8b";
  const setup = performance.now() - t0;
  const pass = (wantOn, alpha) => {
    g.globalAlpha = alpha;
    if (arc) {
      g.beginPath();
      for (let i = 0; i < n; i++) {
        if (data.on[i] !== wantOn) continue;
        g.moveTo(sx[i] + 1.5, sy[i]);
        g.arc(sx[i], sy[i], 1.5, 0, 2 * Math.PI);
      }
      g.fill();
    } else {
      for (let i = 0; i < n; i++) if (data.on[i] === wantOn) g.fillRect(sx[i] - 1.5, sy[i] - 1.5, 3, 3);
    }
  };
  const frame = (i) => {
    projectTyped(floor, data.place, n, projectorParams(SCENE, viewAt(i), cube.corners, cube.height), sx, sy);
    g.clearRect(0, 0, W, H);
    pass(0, 0.12);
    pass(1, 1);
  };
  return { setup, frame, teardown: () => canvas.remove() };
}

/** regesta nearest() on the screen array and the typed scan, per pointer event. */
function hitTest(ctx) {
  const { data, cube } = ctx;
  const n = data.n;
  const P = projector(SCENE, viewAt(0), cube.corners, cube.height);
  const screen = projectRegesta(data.points, data.places, cube, P);
  const floor = typedFloor(data, cube);
  const sx = new Float32Array(n);
  const sy = new Float32Array(n);
  projectTyped(floor, data.place, n, projectorParams(SCENE, viewAt(0), cube.corners, cube.height), sx, sy);
  const pos = pointerPositions(mulberry32(SEED ^ n), HIT_QUERIES, sx, sy, n, W, H);
  const isOn = (p) => p.on;
  const measure = (fn) => {
    for (let q = 0; q < 5; q++) fn(q);
    const t = [];
    for (let q = 0; q < HIT_QUERIES; q++) {
      const t0 = performance.now();
      fn(q);
      t.push(performance.now() - t0);
    }
    return { median: median(t), mean: t.reduce((a, b) => a + b, 0) / t.length };
  };
  return {
    regesta: measure((q) => nearestRegesta(data.points, screen, pos.xs[q], pos.ys[q], isOn)),
    typed: measure((q) => nearestTyped(sx, sy, data.on, n, pos.xs[q], pos.ys[q])),
  };
}

const idle = () => new Promise((r) => setTimeout(r, 30));

async function cell(ctx, r, frames) {
  const n = ctx.data.n;
  const visibilityStart = document.visibilityState;
  let made;
  try {
    made = renderers[r](ctx);
  } catch (e) {
    return { n, renderer: r, status: "error", error: String(e) };
  }
  if (made.setup > ABORT_MS) {
    made.teardown();
    return { n, renderer: r, status: "aborted", setupMs: made.setup, reason: "setup > 5 s" };
  }
  const run = await runFrames(made.frame, frames + 1);
  made.teardown();
  const s = summarise(run);
  return { n, renderer: r, status: s.aborted ? "aborted" : "ok", setupMs: made.setup, ...s, api: made.api, visibilityStart, visibilityEnd: document.visibilityState };
}

function environment() {
  return {
    userAgent: navigator.userAgent,
    hardwareConcurrency: navigator.hardwareConcurrency,
    devicePixelRatio: devicePixelRatio,
    viewport: { width: innerWidth, height: innerHeight },
    visibilityState: document.visibilityState,
    hasFocus: document.hasFocus(),
    seed: SEED,
    drawingArea: SCENE,
    yawStepDeg: 0.5,
    abortFrameMs: ABORT_MS,
    rafWaitMs: RAF_WAIT_MS,
  };
}

const fmt = (v, d = 2) => (v === null || v === undefined ? "-" : typeof v === "number" ? v.toFixed(d) : String(v));

async function suite(frames) {
  const result = { kind: "browser", date: new Date().toISOString(), frames, ...environment(), cells: [], hit: [] };
  window.__benchResult = null;
  out.textContent = "suite running";
  const svgAbortedAt = { n: Infinity };
  for (const N of NS) {
    const n = Math.round(N);
    await idle();
    const t0 = performance.now();
    const ctx = prepare(n);
    const prepMs = performance.now() - t0;
    log(`N=${n} prepared in ${prepMs.toFixed(0)} ms, checksum ${checksum(ctx.data)}`);
    for (const r of Object.keys(LIMITS)) {
      if (n > LIMITS[r] || (r === "svg" && n > svgAbortedAt.n)) {
        result.cells.push({ n, renderer: r, status: "skipped" });
        continue;
      }
      await idle();
      const c = await cell(ctx, r, frames);
      if (r === "svg" && c.status !== "ok") svgAbortedAt.n = n;
      result.cells.push(c);
      log(`  ${r.padEnd(10)} ${c.status} setup ${fmt(c.setupMs, 1)} ms, js ${fmt(c.jsMedian)} / p95 ${fmt(c.jsP95)} ms, rAF ${fmt(c.rafMedian)} / p95 ${fmt(c.rafP95)} ms, ${c.visibilityEnd ?? ""} ${c.throttled ?? ""}`);
    }
    await idle();
    const h = hitTest(ctx);
    result.hit.push({ n, ...h });
    log(`  hit/query regesta ${h.regesta.mean.toFixed(4)} ms, typed ${h.typed.mean.toFixed(4)} ms (mean)`);
  }
  result.visibilityEnd = document.visibilityState;
  result.finished = new Date().toISOString();
  window.__benchResult = result;
  out.textContent = JSON.stringify(result, null, 1);
}

async function single(n, r, frames) {
  await idle();
  const ctx = prepare(n);
  const c = await cell(ctx, r, frames);
  const result = { kind: "browser-single", date: new Date().toISOString(), frames, ...environment(), cells: [c] };
  if (r === "svg") result.hit = [{ n, ...hitTest(ctx) }];
  window.__benchResult = result;
  out.textContent = JSON.stringify(result, null, 1);
}

const frames = Number(params.get("frames") ?? 60);
window.addEventListener("error", (e) => (out.textContent += `\nerror: ${e.message}`));
if (params.get("suite")) suite(frames);
else if (params.get("n") && params.get("r")) {
  if (!renderers[params.get("r")]) out.textContent = `unknown renderer ${params.get("r")}`;
  else single(Math.round(Number(params.get("n"))), params.get("r"), frames);
} else out.textContent = "set ?suite=1 or ?n=…&r=svg|canvas|canvas-arc|webgl";
