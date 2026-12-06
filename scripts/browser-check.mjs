import fs from "node:fs/promises";
const targets = await (await fetch("http://127.0.0.1:9347/json")).json();
const target = targets.find((x) => x.type === "page");
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve) => (ws.onopen = resolve));
let id = 0;
const pending = new Map();
ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  if (data.id) {
    const p = pending.get(data.id);
    pending.delete(data.id);
    data.error ? p.reject(Error(data.error.message)) : p.resolve(data.result);
  }
};
function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    const n = ++id;
    pending.set(n, { resolve, reject });
    ws.send(JSON.stringify({ id: n, method, params }));
  });
}
async function js(expression) {
  const r = await send("Runtime.evaluate", {
    expression,
    returnByValue: true,
    awaitPromise: true,
  });
  if (r.exceptionDetails) throw Error(JSON.stringify(r.exceptionDetails));
  return r.result.value;
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
await send("Page.enable");
await send("Emulation.setDeviceMetricsOverride", {
  width: 1600,
  height: 1200,
  deviceScaleFactor: 1,
  mobile: false,
});
await send("Page.navigate", { url: "http://127.0.0.1:8741" });
for (let i = 0; i < 50; i++) {
  if (await js("!!window.holdem && window.holdem.length > 0")) break;
  await sleep(100);
}
function assert(value, message) {
  if (!value) throw Error(message);
}
assert(await js("window.holdem.length > 20"), "Demo did not load");
await js("window.holdem.seek(10)");
await sleep(200);
const shot = await send("Page.captureScreenshot", {
  format: "png",
  captureBeyondViewport: false,
});
await fs.mkdir("renders", { recursive: true });
await fs.writeFile(
  "renders/broadcast-desktop.png",
  Buffer.from(shot.data, "base64"),
);
const tests = await js(`(() => {
 const results = [];
 const check = (value,message) => {if(!value) throw Error(message); results.push(message);};
 check(document.querySelectorAll('#board .card').length === 5,'five board slots');
 document.getElementById('next').click(); check(window.holdem.state.fi >= 0,'next decision');
 document.getElementById('cards-toggle').click();
 if(!window.holdem.state.f.done) check(document.querySelectorAll('.hole-cards .back').length === 4,'hole cards hidden');
 document.getElementById('cards-toggle').click(); check(document.querySelectorAll('.hole-cards .back').length === 0,'hole cards restored');
 document.querySelectorAll('.hand-tile')[2].click(); check(window.holdem.state.h.number === 3,'hand selection');
 document.getElementById('hand-filter').value='showdown'; document.getElementById('hand-filter').dispatchEvent(new Event('change'));
 check(document.querySelectorAll('.hand-tile').length < 12,'showdown filtering');
 document.getElementById('hand-filter').value='all'; document.getElementById('hand-filter').dispatchEvent(new Event('change'));
 document.getElementById('cinema').click(); check(document.body.classList.contains('cinema'),'cinema mode');
 document.getElementById('cinema').click();
 check(window.holdem.errors.length===0,'no browser errors');
 return results;
})()`);
console.log(tests);
await send("Emulation.setDeviceMetricsOverride", {
  width: 390,
  height: 844,
  deviceScaleFactor: 1,
  mobile: true,
});
await js("window.holdem.seek(10)");
await sleep(200);
assert(
  await js("document.documentElement.scrollWidth <= window.innerWidth"),
  "Mobile horizontal overflow",
);
const mobile = await send("Page.captureScreenshot", {
  format: "png",
  captureBeyondViewport: true,
});
await fs.writeFile(
  "renders/broadcast-mobile.png",
  Buffer.from(mobile.data, "base64"),
);
console.log("Mobile layout: no horizontal overflow");
await send("Emulation.setDeviceMetricsOverride", {
  width: 1920,
  height: 1080,
  deviceScaleFactor: 1,
  mobile: false,
});
await js('document.body.classList.add("cinema"); window.holdem.seek(10)');
await sleep(200);
const cinema = await send("Page.captureScreenshot", {
  format: "png",
  captureBeyondViewport: false,
});
await fs.writeFile(
  "renders/broadcast-cinema.png",
  Buffer.from(cinema.data, "base64"),
);
console.log("Saved desktop, mobile and cinema screenshots");
await js('document.body.classList.add("export"); window.holdem.seek(12)');
await sleep(200);
assert(
  await js(
    'document.getElementById("broadcast").getBoundingClientRect().height === 1080',
  ),
  "Export canvas height",
);
const exported = await send("Page.captureScreenshot", {
  format: "png",
  captureBeyondViewport: false,
});
await fs.writeFile(
  "renders/broadcast-export.png",
  Buffer.from(exported.data, "base64"),
);
assert(await js("window.holdem.errors.length === 0"), "No export errors");
console.log("Export canvas verified at 1920 × 1080");
ws.close();
