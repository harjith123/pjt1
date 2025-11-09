import threading, time, torch
from backend.model_engine import DigitalTwinEngine

# ================================
#     GLOBAL FUSION STATE
# ================================
fusion_state = {
    "focus": 1.0,
    "scroll": 0.0,
    "mouse": 0.0,
    "engagement": 1.0,
    "attention": 1.0,
    "gaze": 1.0,
    "posture": "good",
    "distracted": False,
    "fatigue": 0.0,
    "cognitive_load": 0.0,
    "status": "Focused"
}

lock = threading.Lock()
engine = DigitalTwinEngine()  # ✅ ML model for adaptive learning

# ================================
#     UPDATE FROM BROWSER
# ================================
def update_from_browser(data: dict):
    with lock:
        fusion_state["focus"] = data.get("focus", 0)
        fusion_state["scroll"] = data.get("scroll", 0)
        fusion_state["mouse"] = data.get("mouse", 0)
        fusion_state["engagement"] = data.get("engagement", 0)


# ================================
#     UPDATE FROM CAMERA
# ================================
def update_from_camera(data: dict):
    with lock:
        fusion_state["attention"] = data.get("attention", 0)
        fusion_state["gaze"] = data.get("gaze", 0)
        fusion_state["posture"] = data.get("posture", "unknown")
        fusion_state["distracted"] = data.get("distracted", False)


# ================================
#     NUMERIC ENCODING FOR MODEL
# ================================
def encode_inputs():
    """Convert fusion_state to numeric feature vector of length 8."""
    emo_map = {"good": 1.0, "slightly_bad": 0.5, "bad": 0.0, "unknown": 0.3}
    return [
        float(fusion_state.get("focus", 0.0)),
        float(fusion_state.get("scroll", 0.0)),
        float(fusion_state.get("mouse", 0.0)),
        float(fusion_state.get("engagement", 0.0)),
        float(fusion_state.get("attention", 0.0)),
        float(fusion_state.get("gaze", 0.0)),
        1.0 if fusion_state.get("distracted", False) else 0.0,
        emo_map.get(fusion_state.get("posture", "unknown"), 0.3),
    ]


# ================================
#     COMPUTE COGNITIVE METRICS
# ================================
def compute_cognitive_metrics():
    att = fusion_state["attention"]
    eng = fusion_state["engagement"]
    focus = fusion_state["focus"]
    distracted = fusion_state["distracted"]

    # Fatigue: rises when attention/engagement stay low
    fatigue = max(0.0, (1.0 - att) * 0.6 + (1.0 - eng) * 0.4)

    # Cognitive load: mix of divided focus + low attention
    cognitive_load = min(1.0, (0.5 * (1 - att) + 0.5 * (1 - focus)))

    # Status logic
    if distracted:
        status = "Distracted"
    elif fatigue > 0.6:
        status = "Fatigued"
    elif att < 0.4 or focus < 0.4:
        status = "Unfocused"
    else:
        status = "Focused"

    fusion_state["fatigue"] = round(fatigue, 2)
    fusion_state["cognitive_load"] = round(cognitive_load, 2)
    fusion_state["status"] = status

    return fusion_state


# ================================
#     BACKGROUND FUSION LOOP
# ================================
def start_fusion_thread(socketio):
    """Runs continuous fusion and adaptive training."""
    def fusion_loop():
        while True:
            with lock:
                current = compute_cognitive_metrics()

                print("🧠 Emitting twin state:", current)  # ✅ add this
                socketio.emit("twin_state_update", current)

                # --- Adaptive Learning ---
                try:
                    X = torch.tensor([encode_inputs()], dtype=torch.float32)
                    y = torch.tensor([
                        [current["fatigue"], current["cognitive_load"]]
                    ], dtype=torch.float32)

                    loss = engine.train_on_batch(X, y)
                    # Optional: uncomment below to debug
                    # print(f"🧠 Adaptive step: loss={loss:.4f}")

                except Exception as e:
                    print(f"⚠️ Adaptive learning skipped: {e}")

                # --- Emit updated twin state to dashboard ---
                socketio.emit("twin_state_update", current)

            socketio.sleep(3)  # Update interval (every 3 sec)

    threading.Thread(target=fusion_loop, daemon=True).start()
