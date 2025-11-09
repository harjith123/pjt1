const socket = io.connect("http://127.0.0.1:5000");

socket.on("engagement_update", (data) => {
  document.getElementById("focus").textContent = data.focus ? "Active" : "Inactive";
});

socket.on("camera_attention", (data) => {
  document.getElementById("attention").textContent = data.attention.toFixed(2);
  document.getElementById("distracted").textContent = data.distracted ? "Yes" : "No";
});

socket.on("twin_state_update", (data) => {
  document.getElementById("fatigue").textContent = data.fatigue.toFixed(2);
  document.getElementById("cognitive_load").textContent = data.cognitive_load.toFixed(2);

  const status = document.getElementById("status");
  status.textContent = data.status;

  // Color-coding based on status
  status.className = "value";
  if (data.status === "Focused") status.classList.add("good");
  else if (data.status === "Unfocused") status.classList.add("warn");
  else status.classList.add("bad");
});
