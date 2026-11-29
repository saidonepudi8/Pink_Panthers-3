# bridge.py 
# Purpose is to read the sensor data sent from Arduino UNO from serial port and publish to MQTT broker topic
import serial
import paho.mqtt.client as mqtt
import json, time
from datetime import datetime, timezone

PORT = "COM6"      # Arduino UNO on COM6
BAUD = 115200
TOPIC = "pest_images/"
ALERT_TOPIC = "pest/alert"

def on_connect(client, ser, flags, reason_code, properties):
    client.subscribe(ALERT_TOPIC)

def on_message(client, ser, msg):
    ser.write(b"ALERT\n")
    print("  -> alert sent to Arduino")

def main():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message

    with serial.Serial(PORT, BAUD, timeout=1) as ser:
        client.user_data_set(ser)          # lets callbacks reach serial port (LED alert :P)
        client.connect("localhost", 1883)
        client.loop_start()

        time.sleep(2)                                   # let the board settle after the port opens
        ser.write(f"T{int(time.time())}\n".encode())    # time sync w Arduino once bridge connected
        print(f"Sent time sync, listening on {PORT}...")

        while True:
            line = ser.readline().decode(errors="ignore").strip()
            if not line:
                continue
            print("Arduino:", line)

            # Send filename and timestamp to MQTT broker
            if line.startswith("SENDING:") and "|" in line:
                filename, timestamp = line.split(":", 1)[1].split("|", 1)
                payload = json.dumps({
                    "filename": filename.strip(),
                    "timestamp": timestamp.strip(),
                })
                client.publish(TOPIC, payload)
                print("  -> published", payload)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")