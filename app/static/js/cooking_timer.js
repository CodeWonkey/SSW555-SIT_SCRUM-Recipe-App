function formatTime(totalSeconds) {
  const safe = Math.max(0, Math.floor(Number(totalSeconds) || 0));
  const minutes = Math.floor(safe / 60);
  const seconds = safe % 60;
  return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}

function parseDuration(minutesRaw, secondsRaw) {
  const minText = String(minutesRaw ?? "").trim();
  const secText = String(secondsRaw ?? "").trim();
  const minutes = minText === "" ? 0 : Number(minText);
  const seconds = secText === "" ? 0 : Number(secText);

  if (
    !Number.isInteger(minutes) ||
    !Number.isInteger(seconds) ||
    minutes < 0 ||
    seconds < 0 ||
    seconds > 59
  ) {
    return {
      valid: false,
      error: "Enter whole minutes (0 or more) and seconds (0 to 59).",
    };
  }

  const totalSeconds = minutes * 60 + seconds;
  if (totalSeconds <= 0) {
    return {
      valid: false,
      error: "Please set a cooking time greater than 0 seconds.",
    };
  }

  return { valid: true, totalSeconds };
}

function playAlertSound() {
  try {
    const AudioCtx = globalThis.AudioContext || globalThis.webkitAudioContext;
    if (!AudioCtx) {
      return;
    }
    const ctx = new AudioCtx();
    const oscillator = ctx.createOscillator();
    const gain = ctx.createGain();
    oscillator.type = "sine";
    oscillator.frequency.setValueAtTime(880, ctx.currentTime);
    gain.gain.setValueAtTime(0.15, ctx.currentTime);
    oscillator.connect(gain);
    gain.connect(ctx.destination);
    oscillator.start();
    oscillator.stop(ctx.currentTime + 0.4);
  } catch (_err) {
    // Ignore audio errors in environments without audio output.
  }
}

function initCookingTimer(root = document, options = {}) {
  const panel = root.getElementById("cooking-timer");
  if (!panel) {
    return null;
  }

  const minutesInput = root.getElementById("timer-minutes");
  const secondsInput = root.getElementById("timer-seconds");
  const displayEl = root.getElementById("timer-display");
  const statusEl = root.getElementById("timer-status");
  const errorEl = root.getElementById("timer-error");
  const startBtn = root.getElementById("timer-start");
  const pauseBtn = root.getElementById("timer-pause");
  const resetBtn = root.getElementById("timer-reset");

  const setIntervalFn = options.setIntervalFn || globalThis.setInterval.bind(globalThis);
  const clearIntervalFn = options.clearIntervalFn || globalThis.clearInterval.bind(globalThis);
  const onAlert = options.onAlert || playAlertSound;

  let remainingSeconds = 0;
  let intervalId = null;
  let isRunning = false;
  let isPaused = false;

  function syncPreviewFromInputs() {
    if (isRunning || isPaused) {
      return;
    }
    const parsed = parseDuration(minutesInput.value, secondsInput.value);
    remainingSeconds = parsed.valid ? parsed.totalSeconds : 0;
    displayEl.textContent = formatTime(remainingSeconds);
  }

  function clearError() {
    errorEl.hidden = true;
    errorEl.textContent = "";
  }

  function showError(message) {
    errorEl.textContent = message;
    errorEl.hidden = false;
  }

  function finishTimer() {
    if (intervalId !== null) {
      clearIntervalFn(intervalId);
      intervalId = null;
    }
    isRunning = false;
    isPaused = false;
    remainingSeconds = 0;
    displayEl.textContent = "00:00";
    statusEl.textContent = "Time's up! Your cooking timer has finished.";
    statusEl.setAttribute("role", "alert");
    panel.classList.add("timer-alert");
    startBtn.disabled = false;
    startBtn.textContent = "Start Timer";
    pauseBtn.disabled = true;
    minutesInput.disabled = false;
    secondsInput.disabled = false;
    onAlert();
  }

  function tick() {
    remainingSeconds -= 1;
    if (remainingSeconds > 0) {
      displayEl.textContent = formatTime(remainingSeconds);
    } else {
      finishTimer();
    }
  }

  function startTimer() {
    if (isRunning) {
      return;
    }

    if (!isPaused) {
      const parsed = parseDuration(minutesInput.value, secondsInput.value);
      if (!parsed.valid) {
        showError(parsed.error);
        return;
      }
      remainingSeconds = parsed.totalSeconds;
    }

    clearError();
    panel.classList.remove("timer-alert");
    statusEl.setAttribute("role", "status");
    statusEl.textContent = "Timer running...";
    displayEl.textContent = formatTime(remainingSeconds);

    isRunning = true;
    isPaused = false;
    startBtn.disabled = true;
    startBtn.textContent = "Start Timer";
    pauseBtn.disabled = false;
    minutesInput.disabled = true;
    secondsInput.disabled = true;

    intervalId = setIntervalFn(tick, 1000);
  }

  function pauseTimer() {
    if (!isRunning) {
      return;
    }
    if (intervalId !== null) {
      clearIntervalFn(intervalId);
      intervalId = null;
    }
    isRunning = false;
    isPaused = true;
    statusEl.textContent = "Paused";
    startBtn.disabled = false;
    startBtn.textContent = "Resume";
    pauseBtn.disabled = true;
  }

  function resetTimer() {
    if (intervalId !== null) {
      clearIntervalFn(intervalId);
      intervalId = null;
    }
    isRunning = false;
    isPaused = false;
    clearError();
    panel.classList.remove("timer-alert");
    statusEl.setAttribute("role", "status");
    statusEl.textContent = "Ready";
    minutesInput.disabled = false;
    secondsInput.disabled = false;
    startBtn.disabled = false;
    startBtn.textContent = "Start Timer";
    pauseBtn.disabled = true;
    syncPreviewFromInputs();
  }

  minutesInput.addEventListener("input", syncPreviewFromInputs);
  secondsInput.addEventListener("input", syncPreviewFromInputs);
  startBtn.addEventListener("click", startTimer);
  pauseBtn.addEventListener("click", pauseTimer);
  resetBtn.addEventListener("click", resetTimer);

  syncPreviewFromInputs();

  return {
    startTimer,
    pauseTimer,
    resetTimer,
    getRemainingSeconds: () => remainingSeconds,
  };
}

if (typeof document !== "undefined") {
  initCookingTimer(document);
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { formatTime, parseDuration, initCookingTimer };
}