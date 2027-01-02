from flask import Flask, request, jsonify
from flask_cors import CORS
import os
from pathlib import Path
import requests
from dotenv import load_dotenv
from posture_rules import build_prompt, fallback_feedback

# Load environment variables from .env.local or .env
env_local_path = Path(__file__).parent.parent / ".env.local"
env_path = Path(__file__).parent / ".env"

if env_local_path.exists():
    load_dotenv(env_local_path)
    print(f"✓ Loaded environment from {env_local_path.name}")
elif env_path.exists():
    load_dotenv(env_path)
    print(f"✓ Loaded environment from {env_path.name}")
else:
    load_dotenv()

app = Flask(__name__)
CORS(app)

LETTA_URL = "https://api.letta.com"
LETTA_API_KEY = os.environ.get("LETTA_API_KEY")
LETTA_AGENT_ID = os.environ.get("LETTA_AGENT_ID")
letta_configured = bool(LETTA_API_KEY and LETTA_AGENT_ID)

if letta_configured:
    print("✓ Letta AI configured")
else:
    print("⚠️ LETTA_API_KEY or LETTA_AGENT_ID not found - AI feedback disabled")


def ask_letta(prompt):
    """Send a prompt to the Letta agent and return its reply."""
    response = requests.post(
        f"{LETTA_URL}/v1/agents/{LETTA_AGENT_ID}/messages",
        headers={"Authorization": f"Bearer {LETTA_API_KEY}"},
        json={"messages": [{"role": "user", "content": prompt}]},
        timeout=10
    )
    if response.status_code != 200:
        raise RuntimeError(f"Letta API error: {response.status_code} - {response.text}")

    # The reply also holds the agent's reasoning and tool calls, which must not be spoken.
    for message in reversed(response.json()["messages"]):
        if message.get("message_type") == "assistant_message":
            content = message["content"]
            if isinstance(content, list):
                content = " ".join(part["text"] for part in content)
            if content.strip():
                return content
    raise RuntimeError("Letta sent no assistant message")


def generate_posture_feedback(metrics):
    """
    Generate posture feedback with Letta AI, or from fixed rules when it is unavailable.

    Args:
        metrics: Dictionary returned by /api/get_metrics

    Returns:
        String with personalized feedback
    """
    if not letta_configured:
        return fallback_feedback(metrics)

    try:
        return ask_letta(build_prompt(metrics))
    except Exception as e:
        print(f"[ERROR] Letta AI failed: {e}")
        return fallback_feedback(metrics)


@app.route("/api/ai_feedback", methods=["POST"])
def get_ai_feedback():
    """
    Generate AI feedback for posture metrics.

    Request body: the reply of /api/get_metrics, for example
    {
        "posture": 0,
        "eye_strain": 6.2,
        "neck_strain": 1.5,
        "chest_roll": 12.0,
        "chest_pitch": 3.1
    }
    """
    try:
        metrics = request.get_json()

        if not metrics:
            return jsonify({"error": "No metrics provided"}), 400

        feedback = generate_posture_feedback(metrics)

        return jsonify({
            "success": True,
            "feedback": feedback,
            "metrics": metrics,
            "using_ai": letta_configured
        })

    except Exception as e:
        print(f"[ERROR] Failed to generate feedback: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/ai_feedback/health", methods=["GET"])
def health_check():
    """Check if AI feedback service is working."""
    return jsonify({
        "status": "healthy",
        "letta_available": letta_configured,
        "letta_api_key_set": bool(LETTA_API_KEY)
    })


if __name__ == '__main__':
    print("Starting AI Feedback Service on http://localhost:5001")
    app.run(port=5001, debug=True)
