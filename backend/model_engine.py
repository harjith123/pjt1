import os
import torch
import torch.nn as nn
import torch.optim as optim
import pandas as pd
from datetime import datetime

# ======================================
#  DIGITAL TWIN MODEL ARCHITECTURE
# ======================================
class DigitalTwinModel(nn.Module):
    """8 → 32 → 2 feed-forward neural net"""
    def __init__(self):
        super().__init__()
        self.fc1 = nn.Linear(8, 32)
        self.relu = nn.ReLU()
        self.fc2 = nn.Linear(32, 2)  # Output: [fatigue, cognitive_load]

    def forward(self, x):
        x = self.relu(self.fc1(x))
        return self.fc2(x)


# ======================================
#  MODEL ENGINE
# ======================================
class DigitalTwinEngine:
    def __init__(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.model_path = os.path.join(base_dir, "..", "models", "digital_twin_model.pt")
        self.log_path = os.path.join(base_dir, "..", "results", "metrics", "Session_log.csv")

        # Create directories if missing
        os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)

        self.model = DigitalTwinModel()
        self.optimizer = optim.Adam(self.model.parameters(), lr=0.001)
        self.criterion = nn.MSELoss()

        # Load pretrained weights (if available)
        if os.path.exists(self.model_path) and os.path.getsize(self.model_path) > 0:
            try:
                self.model.load_state_dict(torch.load(self.model_path))
                print("✅ Loaded existing Digital Twin model weights.")
            except Exception as e:
                print(f"⚠️ Could not load model weights: {e}")
        else:
            print("🆕 Initializing new Digital Twin model.")

        # Time tracking for autosave
        self.last_save_time = datetime.now()
        self.batch_count = 0

    # --------------------------------------
    # Forward prediction (for inspection)
    # --------------------------------------
    def predict(self, X):
        self.model.eval()
        with torch.no_grad():
            out = self.model(X)
        return out.numpy()

    # --------------------------------------
    # Incremental learning (live adaptation)
    # --------------------------------------
    def train_on_batch(self, X, y):
        """
        Perform one adaptive learning step:
        - X → 8-dimensional sensor/behavior input
        - y → [fatigue, cognitive_load] true labels
        """
        self.model.train()
        self.optimizer.zero_grad()

        pred = self.model(X)
        loss = self.criterion(pred, y)
        loss.backward()
        self.optimizer.step()

        # Log batch
        self.batch_count += 1
        self._log_to_csv(X, y, pred, loss.item())

        # Save model every 3 minutes (180 sec)
        now = datetime.now()
        if (now - self.last_save_time).total_seconds() > 30:
            self.save_model()
            self.last_save_time = now

        # 🧩 Print training status to terminal
        print(f"🧠 [Batch {self.batch_count}] Loss: {loss.item():.5f}")
        print(f"   Inputs: {[round(float(i), 3) for i in X[0].tolist()]}")
        print(f"   → Predicted Fatigue={pred[0][0]:.3f}, CognitiveLoad={pred[0][1]:.3f}\n")

        return loss.item()

    # --------------------------------------
    # Save model checkpoint
    # --------------------------------------
    def save_model(self):
        try:
            torch.save(self.model.state_dict(), self.model_path)
            print(f"💾 Model checkpoint saved → {self.model_path}")
        except Exception as e:
            print(f"⚠️ Could not save model: {e}")

    # --------------------------------------
    # Log each batch to CSV
    # --------------------------------------
    def _log_to_csv(self, X, y, pred, loss):
        try:
            os.makedirs(os.path.dirname(self.log_path), exist_ok=True)

            data = {
                "timestamp": [datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
                "focus": float(X[0][0]),
                "scroll": float(X[0][1]),
                "mouse": float(X[0][2]),
                "engagement": float(X[0][3]),
                "attention": float(X[0][4]),
                "gaze": float(X[0][5]),
                "distracted": float(X[0][6]),
                "posture_enc": float(X[0][7]),
                "fatigue_true": float(y[0][0]),
                "cognitive_true": float(y[0][1]),
                "fatigue_pred": float(pred[0][0]),
                "cognitive_pred": float(pred[0][1]),
                "loss": float(loss),
            }

            df = pd.DataFrame(data)
            df.to_csv(self.log_path, mode="a", header=not os.path.exists(self.log_path), index=False)

            print(f"📊 Session logged at {datetime.now().strftime('%H:%M:%S')} (loss={loss:.4f})")

        except Exception as e:
            print(f"⚠️ Logging failed: {e}")
