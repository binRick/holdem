"use strict";
const $ = (id) => document.getElementById(id);
const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const num = (n) => Number(n).toLocaleString("en-US");
const signed = (n) => `${n > 0 ? "+" : n < 0 ? "−" : ""}${num(Math.abs(n))}`;
const suits = { s: "♠", h: "♥", d: "♦", c: "♣" };
let tape,
  frames = [],
  cursor = 0,
  playing = false,
  timer,
  visible = true,
  following = false,
  imported = false,
  revision = "";
let errors = [];
window.addEventListener("error", (event) => errors.push(event.message));
function card(c, hidden = false) {
  if (!c) return '<div class="card empty">♠</div>';
  if (hidden) return '<div class="card back" aria-label="Hidden card"></div>';
  return `<div class="card ${"hd".includes(c[1]) ? "red" : ""}" aria-label="${esc(c)}"><span class="rank">${c[0] === "T" ? "10" : esc(c[0])}</span><span class="small-suit">${suits[c[1]]}</span><span class="suit">${suits[c[1]]}</span></div>`;
}
function notify(text) {
  $("notice").textContent = text;
  $("notice").hidden = false;
  setTimeout(() => ($("notice").hidden = true), 5000);
}
function isTape(data) {
  return (
    data &&
    data.version === 1 &&
    Array.isArray(data.players) &&
    data.players.length === 2 &&
    Array.isArray(data.hands) &&
    data.hands.every(
      (h) =>
        Array.isArray(h.frames) &&
        Array.isArray(h.mapping) &&
        h.mapping.length === 2 &&
        h.frames.every(
          (f) =>
            Array.isArray(f.holes) &&
            f.holes.length === 2 &&
            Array.isArray(f.board) &&
            Array.isArray(f.stacks) &&
            Array.isArray(f.equity),
        ),
    )
  );
}
function load(data, preserve = false) {
  if (!isTape(data)) throw Error("This file is not a Hold’em Lab match tape.");
  tape = data;
  frames = tape.hands.flatMap((h, hi) =>
    h.frames.map((f, fi) => ({ h, f, hi, fi })),
  );
  if (following) cursor = Math.max(0, frames.length - 1);
  else if (!preserve) cursor = 0;
  cursor = Math.min(cursor, Math.max(0, frames.length - 1));
  $("seek").max = Math.max(0, frames.length - 1);
  $("mode").textContent = tape.demo ? "SIMULATED DEMO" : "RECORDED MODEL MATCH";
  $("match-label").textContent = tape.demo
    ? "EXHIBITION MATCH"
    : "CLAUDE vs CHATGPT";
  render();
  renderHands();
  renderScore();
}
function render() {
  if (!tape) return;
  $("status").textContent =
    following && tape.status === "running"
      ? "LIVE"
      : tape.status === "paused"
        ? "PAUSED"
        : "REPLAY";
  $("live").textContent = following ? "● Following live" : "Follow live";
  $("live").classList.toggle("active", following);
  $("prev").disabled = cursor === 0;
  $("next").disabled = cursor === frames.length - 1 || !frames.length;
  if (!frames.length) {
    $("caption").textContent = "Waiting for the first deal…";
    return;
  }
  const { h, f, fi } = frames[cursor];
  const latest = (seat) =>
    h.frames
      .slice(0, fi + 1)
      .map((x) => x.event)
      .filter((e) => e && e.seat === seat)
      .at(-1);
  const openingBet = (event) => {
    if (!event || event.action !== "raise") return false;
    const index = h.frames.findIndex((frame) => frame.event === event);
    const before = h.frames[index - 1];
    return (
      before && before.street === event.street && Math.max(...before.bets) === 0
    );
  };
  for (let seat = 0; seat < 2; seat++) {
    const model = tape.players[h.mapping[seat]],
      e = latest(seat),
      active = f.actor === seat;
    const panel = $("player" + seat);
    panel.className = `player-panel ${h.mapping[seat] === 1 ? "blue" : ""} ${active ? "active" : ""}`;
    const action = e
      ? `${openingBet(e) ? "BET " + num(e.amount) : e.action.toUpperCase() + (e.action === "raise" ? " TO " + num(e.amount) : "")}`
      : "BLINDS POSTED";
    panel.innerHTML = `<div class="player-top"><div class="avatar">${h.mapping[seat] === 0 ? "✳" : "◎"}</div><span class="seat">${seat === f.button ? "BUTTON / SB" : "BIG BLIND"}</span></div><h2 class="player-name">${esc(model.name)}</h2><div class="model-name">${esc(model.model)}</div><div class="hole-cards">${f.holes[seat].map((c) => card(c, !visible && !f.done)).join("")}</div><div class="stack-label"><span>CHIP STACK</span><b>${f.done ? signed(f.net[seat]) : active ? "● TO ACT" : "WAITING"}</b></div><div class="stack-value">${num(f.stacks[seat])}<small>${(f.stacks[seat] / 20).toFixed(1)} BB</small></div><div class="decision-pill"><strong>${esc(action)}</strong><span>${e ? e.seconds.toFixed(1) + "s" : "—"}</span></div><p class="quote">${e ? "“" + esc(e.say) + "”" : "The cards are dealt. The experiment begins."}</p>`;
  }
  $("hand-label").textContent = `HAND ${String(h.number).padStart(2, "0")}`;
  $("pair-label").textContent =
    `PAIRED DEAL ${String(h.pair).padStart(2, "0")} · LEG ${h.leg} OF 2`;
  $("pot").textContent = num(f.pot);
  $("pot-bb").textContent = `${(f.pot / 20).toFixed(1)} BB`;
  $("board").innerHTML = Array.from({ length: 5 }, (_, i) =>
    card(f.board[i]),
  ).join("");
  $("table-bets").innerHTML =
    f.bets
      .map((b, i) =>
        b && !f.done
          ? `<span class="table-bet ${i ? "right" : "left"} ${h.mapping[i] === 1 ? "blue" : "orange"}"><i class="chip"></i>${num(b)}</span>`
          : "",
      )
      .join("") +
    `<span class="dealer ${f.button ? "right" : "left"}">D</span>`;
  $("table-message").textContent = f.done ? f.result : "";
  $("streets").innerHTML = ["preflop", "flop", "turn", "river"]
    .map(
      (s) =>
        `<span class="${s === f.street ? "current" : ""}">${s.toUpperCase()}</span>`,
    )
    .join("");
  $("caption").textContent =
    !f.done && openingBet(f.event)
      ? `${tape.players[h.mapping[f.event.seat]].name} bets ${num(f.event.amount)}`
      : f.caption;
  const showEquity = visible || f.done;
  $("eq0").textContent = showEquity ? `${f.equity[0].toFixed(1)}%` : "—";
  $("eq1").textContent = showEquity ? `${f.equity[1].toFixed(1)}%` : "—";
  $("equity-fill").style.width = `${showEquity ? f.equity[0] : 50}%`;
  $("equity-note").textContent = showEquity
    ? `Both hands known · ${f.board.length >= 4 ? "exact" : "240 sampled runouts"}`
    : "Hidden with hole cards";
  $("bottom-context").textContent = tape.demo
    ? "DEMO BOTS · NOT MODEL PERFORMANCE"
    : "FIXED BLINDS 10 / 20 · 100 BB";
  $("decision-label").textContent =
    `DECISION ${h.frames.slice(0, fi + 1).filter((frame) => frame.event).length} / ${h.events.length}`;
  $("seek").value = cursor;
  $("position").textContent =
    `HAND ${h.number} · ${f.street.toUpperCase()}${f.done ? " · RESULT" : ""}`;
  $("progress-text").textContent = `${cursor + 1} / ${frames.length}`;
  document
    .querySelectorAll(".hand-tile")
    .forEach((el) =>
      el.classList.toggle("selected", Number(el.dataset.hand) === h.number),
    );
}
function renderHands() {
  let hands = [...tape.hands];
  if ($("hand-filter").value === "big")
    hands.sort(
      (a, b) => (b.frames.at(-1)?.pot ?? 0) - (a.frames.at(-1)?.pot ?? 0),
    );
  if ($("hand-filter").value === "showdown")
    hands = hands.filter(
      (h) => h.complete && h.frames.at(-1).result !== "Won uncontested",
    );
  $("hand-list").innerHTML =
    hands
      .map((h) => {
        const end = h.frames.at(-1);
        if (!end) return "";
        const winner =
          end.winner === null
            ? "Split pot"
            : tape.players[h.mapping[end.winner]].name + " wins";
        return `<button class="hand-tile ${frames[cursor]?.h.number === h.number ? "selected" : ""}" data-hand="${h.number}"><div><span>HAND ${String(h.number).padStart(2, "0")}</span><span>${h.complete ? num(end.pot) + " POT" : "IN PLAY"}</span></div><strong>${esc(h.complete ? winner : "Hand in progress")}</strong><span>PAIR ${h.pair} · LEG ${h.leg}</span><span class="mini-cards">${h.complete ? esc(end.board.map((c) => (c[0] === "T" ? "10" : c[0]) + suits[c[1]]).join(" ")) : ""}</span></button>`;
      })
      .join("") || "<p>No hands in this view yet.</p>";
  document.querySelectorAll(".hand-tile").forEach(
    (el) =>
      (el.onclick = () => {
        following = false;
        pause();
        cursor = frames.findIndex(
          (x) => x.h.number === Number(el.dataset.hand),
        );
        render();
      }),
  );
}
function renderScore() {
  const score = tape.score;
  $("score").innerHTML =
    tape.players
      .map(
        (p, i) =>
          `<div class="score-row"><span>${esc(p.name)}</span><span>${signed(score.profit[i] / 20)} BB</span></div>`,
      )
      .join("") +
    `<div class="score-row"><span>Completed paired deals</span><span>${score.pairs}</span></div>`;
  let message = tape.demo
    ? "Exhibition only. These are scripted demo players, not results from either language model."
    : `${tape.players[0].name}: ${signed(score.bb100)} BB / 100 hands on completed pairs. ` +
      (score.interval
        ? `Approximate 95% interval: ${signed(score.interval[0])} to ${signed(score.interval[1])}. ${score.interval[0] > 0 || score.interval[1] < 0 ? "An observed edge in this run; replicate across seeds." : "The interval includes zero; no clear edge yet."}`
        : "Too few independent pairs to estimate an edge. A short match cannot establish which model is better.");
  if (tape.status === "paused")
    message += " Match paused: " + (tape.error || "operator interruption");
  $("verdict").textContent = message;
}
function pause() {
  playing = false;
  clearTimeout(timer);
  $("play").textContent = "▶";
  $("play").setAttribute("aria-label", "Play replay");
}
function tick() {
  if (!playing) return;
  if (cursor >= frames.length - 1) {
    pause();
    return;
  }
  cursor++;
  render();
  timer = setTimeout(tick, Number($("speed").value));
}
$("play").onclick = () => {
  following = false;
  if (playing) return pause();
  if (!frames.length) return;
  if (cursor >= frames.length - 1) cursor = 0;
  playing = true;
  $("play").textContent = "Ⅱ";
  $("play").setAttribute("aria-label", "Pause replay");
  render();
  timer = setTimeout(tick, Number($("speed").value));
};
$("prev").onclick = () => {
  following = false;
  pause();
  cursor = Math.max(0, cursor - 1);
  render();
};
$("next").onclick = () => {
  following = false;
  pause();
  cursor = Math.min(frames.length - 1, cursor + 1);
  render();
};
$("seek").oninput = () => {
  following = false;
  pause();
  cursor = Number($("seek").value);
  render();
};
$("speed").onchange = () => {
  if (playing) {
    clearTimeout(timer);
    timer = setTimeout(tick, Number($("speed").value));
  }
};
$("cards-toggle").onclick = () => {
  visible = !visible;
  $("cards-toggle").textContent = visible
    ? "◉ Cards visible"
    : "○ Cards hidden";
  $("cards-toggle").setAttribute("aria-pressed", String(visible));
  render();
};
$("hand-filter").onchange = renderHands;
$("cinema").onclick = () => document.body.classList.toggle("cinema");
$("live").onclick = () => {
  if (imported)
    return notify(
      "Open a server match to follow live. Reload the page to reconnect.",
    );
  following = !following;
  pause();
  if (following) cursor = Math.max(0, frames.length - 1);
  render();
};
$("import").onclick = () => $("file").click();
$("file").onchange = async () => {
  const file = $("file").files[0];
  if (!file) return;
  try {
    const data = JSON.parse(await file.text());
    pause();
    load(data);
    imported = true;
    following = false;
    $("episode-link").hidden = true;
    notify("Opened " + file.name);
  } catch (e) {
    notify(e.message);
  }
  $("file").value = "";
};
document.addEventListener("keydown", (e) => {
  if (/INPUT|SELECT|BUTTON/.test(e.target.tagName)) return;
  if (e.code === "Space") {
    e.preventDefault();
    $("play").click();
  }
  if (e.code === "ArrowRight") $("next").click();
  if (e.code === "ArrowLeft") $("prev").click();
  if (e.code === "Escape") document.body.classList.remove("cinema");
});
async function refresh() {
  if (imported) return;
  try {
    const res = await fetch("/api/match", { cache: "no-store" });
    if (!res.ok)
      throw Error(
        "No match tape found. Start a demo or model match from the terminal.",
      );
    const text = await res.text();
    if (text !== revision) {
      const data = JSON.parse(text);
      load(data, !!tape);
      revision = text;
    }
  } catch (e) {
    if (!tape) {
      $("caption").textContent = e.message;
      $("status").textContent = "WAITING";
    }
  }
}
// Deterministic seek hook for the offline video renderer and visual checks.
window.holdem = {
  seek(index) {
    pause();
    cursor = Math.max(0, Math.min(frames.length - 1, index));
    render();
  },
  get length() {
    return frames.length;
  },
  get errors() {
    return errors;
  },
  get state() {
    return frames[cursor];
  },
};
if (new URLSearchParams(location.search).has("cinema"))
  document.body.classList.add("cinema");
refresh();
setInterval(refresh, 2000);
