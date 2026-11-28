# subscriber.py
# Purpose is to subscribe to MQTT broker topic and classify the pest image sent from Arduino UNO.
# Sends high confidence pest payload (> 0.7 score) to AWS IoT for action plan.
import json
from pathlib import Path

import paho.mqtt.client as mqtt
from datetime import datetime, timezone

from app.features.predict.classifier import classify, get_model, InvalidImageError

TOPIC = "pest_images/"
ASSETS = Path(__file__).resolve().parents[4] / "assets"

# Subscribe to MQTT broker
def on_connect(client, userdata, flags, reason_code, properties):
    print("Connected, subscribing to", TOPIC)
    client.subscribe(TOPIC)


def on_message(client, userdata, msg):
    raw = msg.payload.decode().strip()

    # Get filename and timestamp from MQTT broker
    try:
        data = json.loads(raw)
        filename = data["filename"]
        sent_at = data["timestamp"]
    except (json.JSONDecodeError, KeyError, TypeError):
        filename = raw
        sent_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    path = ASSETS / Path(filename).name

    # Check if file exists
    if not path.is_file():
        print(f"File not found: {path}")
        return

    # Predict pest
    try:
        result = classify(path.read_bytes())
    except InvalidImageError as e:
        print(f"{filename}: {e}")
        return

    # Print result for now. TODO: Connect to AWS IoT
    output = {
        "pest": result["species"],
        "confidence": round(result["confidence"], 2),
        "timestamp": sent_at,
    }
    print(json.dumps(output))


def main():
    print("Loading model...")
    get_model()                 # warm up so first message isn't slow
    print("Model ready.")

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect("localhost", 1883)
    client.loop_forever()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")