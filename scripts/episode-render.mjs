// Offline, deterministic broadcast export. Run on mini (scripts/render-on-mini.sh).
import fs from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import { spawn } from "node:child_process";
import { once } from "node:events";
const [episodeArg, outputArg] = process.argv.slice(2);
const episodePath = path.resolve(episodeArg);
const episodeDir = path.dirname(episodePath);
const episode = JSON.parse(await fs.readFile(episodePath, "utf8"));
const tapeArg = path.resolve(episodeDir, episode.tape);
if (!tapeArg || !outputArg)
  throw Error("Usage: node scripts/episode-render.mjs EPISODE.json OUTPUT.mp4");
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
    width: episode.format === "short" ? 540 : 1920,
    height: episode.format === "short" ? 960 : 1080,
    deviceScaleFactor: episode.format === "short" ? 2 : 1,
    mobile: episode.format === "short",
  });
  await send("Page.navigate", { url: url + "/?cinema" });
  let length = 0;
  for (let n = 0; n < 100; n++) {
    length = await js("window.holdem?.length || 0");
    if (length) break;
    await sleep(100);
  }
  if (!length) throw Error("Match did not load");
  await js(
    episode.format === "short"
      ? 'document.body.classList.add("short")'
      : 'document.body.classList.add("export")',
  );
  // CSS transitions disabled so a screenshot never catches a partial equity transition.
  await send("Emulation.setEmulatedMedia", {
    features: [{ name: "prefers-reduced-motion", value: "reduce" }],
  });
  const style =
    (await fs.readFile("web/episode.css", "utf8")) +
    (episode.format === "short"
      ? await fs.readFile("web/episode-short.css", "utf8")
      : "");
  await js(`(() => {
    const style = document.createElement("style"); style.textContent=${JSON.stringify(style)}; document.head.append(style);
    const root=document.getElementById("broadcast");
    root.insertAdjacentHTML("beforeend",'<div class="episode-label" id="episode-label"></div><div class="episode-overlay" id="episode-overlay" hidden></div><div class="episode-callout" id="episode-callout"></div>');
  })()`);
  let concat = "",
    seconds = 0,
    imageIndex = 0;
  for (const [sceneIndex, scene] of episode.scenes.entries()) {
    const shots = scene.frames || [scene.frame];
    const duration = scene.duration / shots.length;
    for (const frame of shots) {
      await js(`window.holdem.seek(${frame})`);
      await js(`(() => {
        const scene=${JSON.stringify(scene)};
        const escape = value => String(value || "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
        document.getElementById("episode-label").textContent=scene.label || "PILOT 002 / REAL MODEL MATCH";
        document.getElementById("match-label").textContent="CLAUDE vs CHATGPT / ${data.hands.length} HANDS";
        const overlay=document.getElementById("episode-overlay");
        overlay.hidden=!(scene.kind==="title" || scene.kind==="results");
        const facts=(scene.facts || []).map(f=>'<div class="episode-fact"><strong>'+escape(f[0])+'</strong>'+escape(f[1])+'</div>').join("");
        overlay.innerHTML='<div class="episode-kicker">'+escape(scene.kicker)+'</div><h1 class="episode-title">'+escape(scene.heading)+'</h1><p class="episode-deck">'+escape(scene.deck)+'</p><div class="episode-facts">'+facts+'</div>';
        if(scene.chart) {
          const values=scene.chart, min=Math.min(...values,0), max=Math.max(...values,1), span=max-min || 1;
          const y=v=>145-(v-min)/span*125, points=values.map((v,i)=> (i/(values.length-1)*900+15)+","+y(v)).join(" ");
          overlay.insertAdjacentHTML("beforeend",'<div class="episode-chart"><svg viewBox="0 0 930 165"><line x1="15" x2="915" y1="'+y(0)+'" y2="'+y(0)+'" stroke="#6d7e6c" stroke-dasharray="4 6"/><polyline points="'+points+'" fill="none" stroke="#df9874" stroke-width="4"/></svg></div>');
        }
        document.getElementById("episode-callout").textContent=scene.callout || "";
      })()`);
      await js(
        "new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))",
      );
      const shot = await send("Page.captureScreenshot", {
        format: "png",
        captureBeyondViewport: false,
      });
      const filename = `frame-${String(imageIndex++).padStart(5, "0")}.png`;
      await fs.writeFile(
        path.join(folder, filename),
        Buffer.from(shot.data, "base64"),
      );
      if (episode.save_stills) {
        await fs.mkdir(
          path.join(episodeDir, "stills", path.basename(episodePath, ".json")),
          { recursive: true },
        );
        await fs.copyFile(
          path.join(folder, filename),
          path.join(
            episodeDir,
            "stills",
            path.basename(episodePath, ".json"),
            filename,
          ),
        );
      }
      concat += `file '${filename}'\nduration ${duration.toFixed(3)}\n`;
    }
    seconds += scene.duration;
    console.log(`Scene ${sceneIndex + 1}/${episode.scenes.length}`);
  }
  concat += `file 'frame-${String(imageIndex - 1).padStart(5, "0")}.png'\n`;
  await fs.writeFile(path.join(folder, "frames.txt"), concat);
  await fs.mkdir(path.dirname(output), { recursive: true });
  if (!episode.stills_only)
    await execute(process.env.FFMPEG || "/opt/homebrew/bin/ffmpeg", [
      "-y",
      "-f",
      "concat",
      "-safe",
      "0",
      "-i",
      path.join(folder, "frames.txt"),
      "-i",
      path.resolve(episodeDir, episode.mix),
      "-t",
      seconds.toFixed(3),
      "-vf",
      episode.subtitles_ass
        ? `fps=30,subtitles=${path.resolve(episodeDir, episode.subtitles_ass)}`
        : "fps=30",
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
    `Saved ${output} · ${seconds.toFixed(1)} seconds · narrated episode`,
  );
} finally {
  ws?.close();
  chrome?.kill("SIGTERM");
  server?.kill("SIGTERM");
  await sleep(500);
  await fs.rm(folder, { recursive: true, force: true });
}
