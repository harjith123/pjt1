// ========================================
// Digital Twin Dashboard Integration
// ========================================

const socket = io.connect("http://127.0.0.1:5000");

// --- Browser engagement updates ---
socket.on("engagement_update", (data) => {
  document.getElementById("focus").textContent = data.focus.toFixed(2);
  document.getElementById("scroll").textContent = data.scroll.toFixed(2);
  document.getElementById("mouse").textContent = data.mouse.toFixed(2);
  document.getElementById("engagement").textContent = data.engagement.toFixed(2);
});

// --- Camera attention updates ---
socket.on("camera_attention", (data) => {
  document.getElementById("gaze").textContent = data.gaze.toFixed(2);
  document.getElementById("posture").textContent = data.posture;
  document.getElementById("distracted").textContent = data.distracted ? "Yes" : "No";
  document.getElementById("attention").textContent = data.attention.toFixed(2);

  // Change color dynamically based on attention
  const attElement = document.getElementById("attention");
  if (data.attention < 0.3) {
    attElement.style.color = "red";
  } else if (data.attention < 0.6) {
    attElement.style.color = "orange";
  } else {
    attElement.style.color = "green";
  }
});

// --- 🧠 Cognitive Twin updates ---
socket.on("twin_state_update", (data) => {
  // Update fatigue and cognitive load
  document.getElementById("fatigue").textContent = data.fatigue.toFixed(2);
  document.getElementById("cognitive_load").textContent = data.cognitive_load.toFixed(2);
  document.getElementById("status").textContent = data.status;

  // Apply color styling based on cognitive state
  const statusElement = document.getElementById("status");
  statusElement.classList.remove("good", "warn", "bad");

  if (data.status === "Focused") {
    statusElement.classList.add("good");
  } else if (data.status === "Unfocused") {
    statusElement.classList.add("warn");
  } else if (data.status === "Fatigued" || data.status === "Distracted") {
    statusElement.classList.add("bad");
  }

  // Fade attention box depending on fatigue
  const attBox = document.getElementById("attention-box");
  attBox.style.opacity = 1 - data.fatigue * 0.4;
});
