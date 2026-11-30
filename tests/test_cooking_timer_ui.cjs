const test = require("node:test");
const assert = require("node:assert/strict");
const { formatTime, parseDuration, initCookingTimer } = require("../app/static/js/cooking_timer.js");

function createFakeDom(minutes = "5", seconds = "0") {
  const elements = new Map();

  function makeElement(id, initial = {}) {
    const listeners = {};
    const classes = new Set();
    const attrs = {};
    const el = {
      id,
      value: initial.value ?? "",
      textContent: initial.textContent ?? "",
      disabled: initial.disabled ?? false,
      hidden: initial.hidden ?? false,
      classList: {
        add: (c) => classes.add(c),
        remove: (c) => classes.delete(c),
        contains: (c) => classes.has(c),
      },
      setAttribute: (k, v) => {
        attrs[k] = v;
      },
      getAttribute: (k) => attrs[k],
      addEventListener: (event, handler) => {
        listeners[event] = listeners[event] || [];
        listeners[event].push(handler);
      },
      trigger: (event) => {
        for (const handler of listeners[event] || []) {
          handler();
        }
      },
    };
    elements.set(id, el);
    return el;
  }

  const panel = makeElement("cooking-timer");
  const minInput = makeElement("timer-minutes", { value: minutes });
  const secInput = makeElement("timer-seconds", { value: seconds });
  const display = makeElement("timer-display", { textContent: "05:00" });
  const status = makeElement("timer-status", { textContent: "Ready" });
  const error = makeElement("timer-error", { hidden: true });
  const startBtn = makeElement("timer-start", { textContent: "Start Timer" });
  const pauseBtn = makeElement("timer-pause", { disabled: true });
  const resetBtn = makeElement("timer-reset");

  const root = {
    getElementById: (id) => elements.get(id) || null,
  };

  return { root, panel, minInput, secInput, display, status, error, startBtn, pauseBtn, resetBtn };
}

test("formatTime formats seconds as MM:SS", () => {
  assert.equal(formatTime(300), "05:00");
  assert.equal(formatTime(65), "01:05");
  assert.equal(formatTime(9), "00:09");
  assert.equal(formatTime(0), "00:00");
});

test("parseDuration validates positive durations and rejects invalid inputs", () => {
  assert.deepEqual(parseDuration("2", "30"), { valid: true, totalSeconds: 150 });
  assert.equal(parseDuration("0", "0").valid, false);
  assert.equal(parseDuration("-1", "10").valid, false);
  assert.equal(parseDuration("1", "60").valid, false);
  assert.equal(parseDuration("abc", "0").valid, false);
});

test("timer counts down and alerts when reaching zero", () => {
  const dom = createFakeDom("0", "3");
  let tickCallback = null;
  let cleared = false;
  let alerted = false;

  initCookingTimer(dom.root, {
    setIntervalFn: (fn) => {
      tickCallback = fn;
      return 42;
    },
    clearIntervalFn: (id) => {
      if (id === 42) cleared = true;
    },
    onAlert: () => {
      alerted = true;
    },
  });

  assert.equal(dom.display.textContent, "00:03");

  dom.startBtn.trigger("click");
  assert.equal(dom.status.textContent, "Timer running...");
  assert.equal(dom.startBtn.disabled, true);
  assert.equal(dom.pauseBtn.disabled, false);

  tickCallback();
  assert.equal(dom.display.textContent, "00:02");

  tickCallback();
  assert.equal(dom.display.textContent, "00:01");

  tickCallback();
  assert.equal(dom.display.textContent, "00:00");
  assert.equal(cleared, true);
  assert.equal(alerted, true);
  assert.equal(dom.panel.classList.contains("timer-alert"), true);
  assert.equal(dom.status.getAttribute("role"), "alert");
  assert.match(dom.status.textContent, /Time's up/);
});

test("timer supports pause, resume, and reset", () => {
  const dom = createFakeDom("1", "0");
  let tickCallback = null;

  initCookingTimer(dom.root, {
    setIntervalFn: (fn) => {
      tickCallback = fn;
      return 7;
    },
    clearIntervalFn: () => {},
    onAlert: () => {},
  });

  dom.startBtn.trigger("click");
  tickCallback();
  assert.equal(dom.display.textContent, "00:59");

  dom.pauseBtn.trigger("click");
  assert.equal(dom.status.textContent, "Paused");
  assert.equal(dom.startBtn.textContent, "Resume");

  dom.resetBtn.trigger("click");
  assert.equal(dom.display.textContent, "01:00");
  assert.equal(dom.status.textContent, "Ready");
  assert.equal(dom.startBtn.textContent, "Start Timer");
});