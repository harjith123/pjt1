import os, cv2, numpy as np, threading, logging, warnings, time
from flask import Flask, send_from_directory, request
from flask_socketio import SocketIO, emit
from flask_cors import CORS
from ultralytics import YOLO
import mediapipe as mp


# --- Import Cognitive Twin Engine ---
from backend.twin_state import (
    update_from_browser,
    update_from_camera,
    start_fusion_thread
)

# --- Silence logs ---
warnings.filterwarnings("ignore")
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
logging.getLogger("werkzeug").setLevel(logging.ERROR)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, "..", "frontend")
MODELS_DIR = os.path.join(BASE_DIR, "..", "models")

app = Flask(__name__, static_folder=FRONTEND_DIR)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

# ================================
#     MODEL LOADING
# ================================
print("🔄 Loading models...")
yolo_model = YOLO(os.path.join(MODELS_DIR, "yolov8n.pt"))
mp_face_mesh = mp.solutions.face_mesh.FaceMesh(
    static_image_mode=False,
    max_num_faces=1,
    refine_landmarks=True,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5
)
print("✅ Models ready!")

# ================================
#     GLOBAL STATE
# ================================
connected_clients = set()
last_ping = {"timestamp": time.time(), "focus": 1, "engagement": 0.0}

# ================================
#     GAZE DETECTION
# ================================
def compute_gaze_score(frame):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = mp_face_mesh.process(rgb)
    if not results.multi_face_landmarks:
        return 0.0

    h, w, _ = frame.shape
    lm = results.multi_face_landmarks[0].landmark

    left_eye = np.array([lm[33].x * w, lm[33].y * h])
    right_eye = np.array([lm[263].x * w, lm[263].y * h])
    nose = np.array([lm[1].x * w, lm[1].y * h])
    mouth = np.array([lm[13].x * w, lm[13].y * h])
    eye_center = (left_eye + right_eye) / 2

    horiz_dev = abs(eye_center[0] - nose[0]) / w
    eye_to_nose = abs(nose[1] - eye_center[1])
    nose_to_mouth = abs(mouth[1] - nose[1])
    vert_ratio = eye_to_nose / (nose_to_mouth + 1e-6)

    if vert_ratio < 1.0:
        vertical_penalty = (1.0 - vert_ratio) * 4.0
    elif vert_ratio > 1.6:
        vertical_penalty = (vert_ratio - 1.6) * 3.0
    else:
        vertical_penalty = 0.0

    total_dev = horiz_dev * 2.0 + vertical_penalty
    gaze_score = max(0.0, 1.0 - total_dev * 3.5)
    return round(gaze_score, 2)

# ================================
#     POSTURE DETECTION
# ================================
def compute_posture_score(frame):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = mp_face_mesh.process(rgb)
    if not results.multi_face_landmarks:
        return 0.0, "unknown"

    h, w, _ = frame.shape
    lm = results.multi_face_landmarks[0].landmark
    left_ear = np.array([lm[234].x * w, lm[234].y * h])
    right_ear = np.array([lm[454].x * w, lm[454].y * h])
    nose = np.array([lm[1].x * w, lm[1].y * h])

    ear_slope = abs(right_ear[1] - left_ear[1])
    ear_dist = np.linalg.norm(right_ear - left_ear)
    tilt_ratio = ear_slope / (ear_dist + 1e-6)
    center_offset = abs((nose[0] - w / 2) / w)

    if tilt_ratio < 0.02 and center_offset < 0.1:
        posture_label, posture_score = "good", 1.0
    elif tilt_ratio < 0.05 and center_offset < 0.2:
        posture_label, posture_score = "slightly_bad", 0.6
    else:
        posture_label, posture_score = "bad", 0.3

    return round(posture_score, 2), posture_label

# ================================
#     DISTRACTION DETECTION
# ================================
def detect_distraction(frame):
    results = yolo_model.predict(frame, verbose=False)
    for r in results:
        if r.boxes is not None:
            for c in r.boxes.cls.cpu().numpy().astype(int):
                label = yolo_model.names[c].lower()
                if any(k in label for k in ["phone", "laptop", "tv", "remote"]):
                    return True
    return False

# ================================
#     COMBINED ATTENTION
# ================================
def compute_attention_index(frame):
    gaze = compute_gaze_score(frame)
    posture_score, posture_label = compute_posture_score(frame)
    distracted = detect_distraction(frame)
    if distracted or gaze < 0.3:
        attention = 0.0
    else:
        attention = 0.7 * gaze + 0.3 * posture_score
    return round(attention, 2), gaze, posture_label, distracted

# ================================
#     FLASK ROUTES
# ================================
@app.route("/")
def serve_activity():
    return send_from_directory(FRONTEND_DIR, "activity.html")

@app.route("/dashboard")
def serve_dashboard():
    return send_from_directory(FRONTEND_DIR, "dashboard.html")

@app.route("/<path:path>")
def serve_static(path):
    return send_from_directory(FRONTEND_DIR, path)

# ================================
#     SOCKET EVENTS
# ================================
@socketio.on("connect")
def on_connect():
    sid = request.sid
    connected_clients.add(sid)
    print(f"🟢 Client connected: {sid}")

@socketio.on("disconnect")
def on_disconnect():
    sid = request.sid
    if sid in connected_clients:
        connected_clients.remove(sid)
    print(f"🔴 Client disconnected: {sid}")
    emit("engagement_update", {
        "focus": 0, "scroll": 0, "mouse": 0, "engagement": 0.0
    })

@socketio.on("behavior_data")
def handle_behavior_data(data):
    global last_ping
    now = time.time()
    last_ping["timestamp"] = now
    last_ping["focus"] = data.get("focus", 1)

    focus = data.get("focus", 0)
    scroll = data.get("scroll", 0)
    mouse = data.get("mouse", 0)
    engagement = (focus * 0.5 + scroll * 0.3 + mouse * 0.2)

    emit("engagement_update", {
        "focus": focus,
        "scroll": scroll,
        "mouse": mouse,
        "engagement": round(engagement, 2)
    }, broadcast=True)

    # 🧠 Update Cognitive Twin
    update_from_browser({
        "focus": focus,
        "scroll": scroll,
        "mouse": mouse,
        "engagement": engagement
    })

# --- Background heartbeat monitor ---
def focus_monitor():
    while True:
        now = time.time()
        if connected_clients and now - last_ping["timestamp"] > 240:
            socketio.emit("engagement_update", {
                "focus": 0, "scroll": 0, "mouse": 0, "engagement": 0.0
            })
            update_from_browser({"focus": 0, "scroll": 0, "mouse": 0, "engagement": 0.0})
        socketio.sleep(3)

threading.Thread(target=focus_monitor, daemon=True).start()

# ================================
#     CAMERA STREAM
# ================================
def camera_stream():
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("❌ Camera not found.")
        return
    print("🎥 Camera active. Press 'Q' to quit.")

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        focus_val = last_ping.get("focus", 0)

        # 🧩 FOCUS GATING: If tab not focused, attention = 0
        if focus_val == 0:
            attention, gaze, posture, distracted = 0.0, 0.0, "unfocused", False
        else:
            attention, gaze, posture, distracted = compute_attention_index(frame)

        socketio.emit("camera_attention", {
            "attention": attention,
            "gaze": gaze,
            "posture": posture,
            "distracted": distracted
        })

        # 🧠 Update Cognitive Twin
        update_from_camera({
            "attention": attention,
            "gaze": gaze,
            "posture": posture,
            "distracted": distracted
        })

        socketio.sleep(0.01)

        # Overlay
        cv2.putText(frame, f"Gaze: {gaze:.2f}", (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)
        cv2.putText(frame, f"Posture: {posture}", (20, 80),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
        cv2.putText(frame, f"Distraction: {float(distracted):.1f}", (20, 120),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        cv2.putText(frame, f"Attention Index: {attention:.2f}", (20, 160),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

        cv2.imshow("Digital Twin - Attention Feed", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()

# ================================
#     RUN SERVER
# ================================
if __name__ == "__main__":

    # 🧠 Start Fusion Engine
    start_fusion_thread(socketio)

    # Start Camera Stream
    t = threading.Thread(target=camera_stream, daemon=True)
    t.start()

    socketio.run(app, host="127.0.0.1", port=5000, debug=False)
    
