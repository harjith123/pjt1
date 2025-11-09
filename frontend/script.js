// ======================================
// Digital Twin of Attention – Unified Final Version
// ======================================

const socket = io.connect("http://127.0.0.1:5000");

// --- State variables ---
let focusState = 1;
let scrollDepth = 0;
let mouseActivity = 0;
let lastActive = Date.now();

// =============================
// Focus + Visibility Tracking
// =============================

// React instantly to visibility changes
document.addEventListener("visibilitychange", () => {
  focusState = document.visibilityState === "visible" ? 1 : 0;
  console.log(focusState ? "🟢 Visible" : "🔴 Hidden");
});

// Window focus and blur detection
window.addEventListener("focus", () => {
  focusState = 1;
  console.log("🟢 Window focused");
});

window.addEventListener("blur", () => {
  focusState = 0;
  console.log("🔴 Window blurred");
});

// Heartbeat check every 2s for fallback (covers tab switch inactivity)
setInterval(() => {
  const now = Date.now();
  const inactiveTime = (now - lastActive) / 1000;

  // If tab hidden, window blurred, or inactive for >8s → focus lost
  if (!document.hasFocus() || document.hidden || inactiveTime > 8) {
    focusState = 0;
  } else {
    focusState = 1;
  }
}, 2000);

// =============================
// Scroll + Mouse Tracking
// =============================

// Normalized scroll depth (0.0 → 1.0)
window.addEventListener("scroll", () => {
  const scrollTop = window.scrollY || document.documentElement.scrollTop;
  const docHeight = document.documentElement.scrollHeight - window.innerHeight;
  scrollDepth = docHeight > 0 ? Math.min(scrollTop / docHeight, 1.0) : 0;
  lastActive = Date.now();
});

// Mouse movement activity
window.addEventListener("mousemove", () => {
  mouseActivity += 0.05;
  if (mouseActivity > 10) mouseActivity = 10; // clamp
  lastActive = Date.now();
});

// =============================
// Send Data to Backend
// =============================
setInterval(() => {
  const data = {
    focus: focusState,
    scroll: parseFloat(scrollDepth.toFixed(2)),
    mouse: parseFloat(mouseActivity.toFixed(2)),
  };
  socket.emit("behavior_data", data);
  mouseActivity *= 0.6; // decay
}, 2000);

// =============================
// Receive Backend Updates
// =============================
socket.on("engagement_update", (data) => {
  const focusEl = document.getElementById("focus");
  const scrollEl = document.getElementById("scroll");
  const mouseEl = document.getElementById("mouse");
  const engageEl = document.getElementById("engagement");

  if (focusEl) {
    focusEl.textContent = data.focus.toFixed(2);
    focusEl.style.color = data.focus === 0 ? "red" : "green";
  }
  if (scrollEl) scrollEl.textContent = data.scroll.toFixed(2);
  if (mouseEl) mouseEl.textContent = data.mouse.toFixed(2);
  if (engageEl) engageEl.textContent = data.engagement.toFixed(2);
});

// =============================
// Camera Attention Updates
// =============================
socket.on("camera_attention", (data) => {
  const gazeEl = document.getElementById("gaze");
  const postureEl = document.getElementById("posture");
  const distractionEl = document.getElementById("distraction");
  const attentionEl = document.getElementById("attention");

  if (gazeEl) gazeEl.innerText = data.gaze.toFixed(2);
  if (postureEl) postureEl.innerText = data.posture;
  if (distractionEl)
    distractionEl.innerText = data.distracted ? "Yes" : "No";
  if (attentionEl) {
    attentionEl.innerText = data.attention.toFixed(2);
    attentionEl.style.color =
      data.attention > 0.7
        ? "green"
        : data.attention > 0.4
        ? "orange"
        : "red";
  }
});
