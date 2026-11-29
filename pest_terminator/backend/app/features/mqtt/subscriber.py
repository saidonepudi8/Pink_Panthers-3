# subscriber.py
# Purpose is to subscribe to MQTT broker topic and classify the pest image sent from Arduino UNO.
# Sends high confidence pest payload (> 0.7 score) to AWS IoT for action plan.
import json
from pathlib import Path

import paho.mqtt.client as mqtt
from datetime import datetime, timezone

from app.features.predict.classifier import classify, get_model, InvalidImageError

TOPIC = "pest_images/"
AWS_TOPIC = "pest/detections"   # bridged to AWS IoT by mosquitto.conf
ALERT_TOPIC = "pest/alert"      # local only; bridge.py forwards it to the Arduino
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

    # Prepare output
    output = {
        "pest": result["species"],
        "confidence": round(result["confidence"], 2),
        "timestamp": sent_at,
    }

    if output["confidence"] > 0.7:
        print(f"High confidence pest detected: {output['pest']} ({output['confidence']})")

        # Publish locally with QoS 1. Mosquitto's bridge forwards it to AWS IoT if laptop online.
        # Else keeps it queued (on disk).
        info = client.publish(AWS_TOPIC, json.dumps(output), qos=1)
        print(f"Queued for AWS IoT (mid={info.mid}): {json.dumps(output)}")

        # Regardless of WiFi, trigger the buzzer/LED
        client.publish(ALERT_TOPIC, "ALERT", qos=0)
    else:
        print(f"Low confidence pest detected: {output['pest']} ({output['confidence']})")
        print("Discarded.")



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