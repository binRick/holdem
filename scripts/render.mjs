// Offline, deterministic broadcast export. Run on mini (scripts/render-on-mini.sh).
import fs from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import { spawn } from "node:child_process";
import { once } from "node:events";
const [tapeArg, outputArg, limitArg] = process.argv.slice(2);
if (!tapeArg || !outputArg)
  throw Error(
    "Usage: node scripts/render.mjs MATCH.json OUTPUT.mp4 [MAX_FRAMES]",
  );
const output = path.resolve(outputArg);
const tapePath = path.resolve(tapeArg);
const data = JSON.parse(await fs.readFile(tapePath, "utf8"));
if (data.status !== "complete")
  throw Error("Export requires a completed match");
const folder = await fs.mkdtemp(path.join(os.tmpdir(), "holdem-video-"));
let server, chrome, ws;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function execute(command, args) {
  const proc = spawn(command, args, { stdio: ["ignore", "ignore", "pipe"] });
  let error = "";
  proc.stderr.on("data", (c) => (error += c));
  const [code] = await once(proc, "exit");
  if (code) throw Error(error.slice(-4000));
}
try {
  server = spawn(
    process.env.PYTHON || "python3",
    ["-m", "holdem", "serve", tapePath, "--port", "0"],
    { stdio: ["ignore", "pipe", "pipe"] },
  );
  const url = await new Promise((resolve, reject) => {
    let text = "";
    server.stdout.on("data", (c) => {
      text += c;
      const m = text.match(/http:\/\/127\.0\.0\.1:\d+/);
      if (m) resolve(m[0]);
    });
    server.on("exit", () => reject(Error("Broadcast server exited")));
    setTimeout(() => reject(Error("Server timeout")), 10000).unref();
  });
  chrome = spawn(
    process.env.CHROME_PATH ||
      "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    [
      "--headless=new",
      "--mute-audio",
      `--user-data-dir=${folder}/chrome`,
      "--remote-debugging-port=0",
      "--window-size=1920,1080",
      "about:blank",
    ],
    { stdio: ["ignore", "ignore", "pipe"] },
  );
  const endpoint = await new Promise((resolve, reject) => {
    let text = "";
    chrome.stderr.on("data", (c) => {
      text += c;
      const m = text.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (m) resolve(m[1]);
    });
    chrome.on("exit", () => reject(Error("Chrome exited")));
    setTimeout(() => reject(Error("Chrome timeout")), 15000).unref();
  });
  const port = new URL(endpoint).port;
  const targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
  ws = new WebSocket(
    targets.find((t) => t.type === "page").webSocketDebuggerUrl,
  );
  await once(ws, "open");
  let counter = 0;
  const waiting = new Map();
  ws.onmessage = (e) => {
    const d = JSON.parse(e.data);
    if (d.id) {
      const p = waiting.get(d.id);
      waiting.delete(d.id);
      d.error ? p.reject(Error(d.error.message)) : p.resolve(d.result);
    }
  };
  const send = (method, params = {}) =>
    new Promise((resolve, reject) => {
      const id = ++counter;
      waiting.set(id, { resolve, reject });
      ws.send(JSON.stringify({ id, method, params }));
    });
  const js = async (expression) => {
    const r = await send("Runtime.evaluate", {
      expression,
      returnByValue: true,
      awaitPromise: true,
    });
    if (r.exceptionDetails) throw Error(JSON.stringify(r.exceptionDetails));
    return r.result.value;
  };
  await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", {
    width: 1920,
    height: 1080,
    deviceScaleFactor: 1,
    mobile: false,
  });
  await send("Page.navigate", { url: url + "/?cinema" });
  let length = 0;
  for (let n = 0; n < 100; n++) {
    length = await js("window.holdem?.length || 0");
    if (length) break;
    await sleep(100);
  }
  if (!length) throw Error("Match did not load");
  await js('document.body.classList.add("export")');
  // CSS transitions disabled so a screenshot never catches a partial equity transition.
  await send("Emulation.setEmulatedMedia", {
    features: [{ name: "prefers-reduced-motion", value: "reduce" }],
  });
  const count = Math.min(length, Number(limitArg) || length);
  const frames = data.hands.flatMap((h) => h.frames);
  let concat = "";
  let seconds = 0;
  for (let i = 0; i < count; i++) {
    await js(
      `window.holdem.seek(${i}); new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))`,
    );
    const shot = await send("Page.captureScreenshot", {
      format: "png",
      captureBeyondViewport: false,
    });
    const filename = `frame-${String(i).padStart(5, "0")}.png`;
    await fs.writeFile(
      path.join(folder, filename),
      Buffer.from(shot.data, "base64"),
    );
    const f = frames[i];
    const duration = f.done
      ? 5
      : f.event
        ? Math.max(3, Math.min(10, f.event.say.split(/\s+/).length / 2.7))
        : 3;
    concat += `file '${filename}'\nduration ${duration.toFixed(3)}\n`;
    seconds += duration;
    console.log(`Frame ${i + 1}/${count}`);
  }
  concat += `file 'frame-${String(count - 1).padStart(5, "0")}.png'\n`;
  await fs.writeFile(path.join(folder, "frames.txt"), concat);
  await fs.mkdir(path.dirname(output), { recursive: true });
  await execute(process.env.FFMPEG || "/opt/homebrew/bin/ffmpeg", [
    "-y",
    "-f",
    "concat",
    "-safe",
    "0",
    "-i",
    path.join(folder, "frames.txt"),
    "-f",
    "lavfi",
    "-i",
    "anullsrc=r=48000:cl=stereo",
    "-t",
    seconds.toFixed(3),
    "-vf",
    "fps=30",
    "-c:v",
    "libx264",
    "-preset",
    "fast",
    "-crf",
    "18",
    "-pix_fmt",
    "yuv420p",
    "-c:a",
    "aac",
    "-b:a",
    "128k",
    "-movflags",
    "+faststart",
    output,
  ]);
  console.log(
    `Saved ${output} · ${seconds.toFixed(1)} seconds · silent broadcast track`,
  );
} finally {
  ws?.close();
  chrome?.kill("SIGTERM");
  server?.kill("SIGTERM");
  await sleep(500);
  await fs.rm(folder, { recursive: true, force: true });
}
