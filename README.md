# Pest Terminator
> A solution to detect and alert farmers of pest infestation in farmlands.

Team Pink_Panthers-3
* Sai Donepudi - Team Lead
* Asmitha Dhamodharan - Team Member

Trello Board [Link](https://trello.com/b/RBRiEQpX/pinkpanthers-3)​

## What the project is

Animals like wild pigs, rodents, rabbits and birds can do serious damage to
crops before a farmer notices. Pest Terminator helps farmers find and deal with
them early:

1. **Spot.** When an animal is seen in a field, the app creates a **pest alert**
   with the field, crop, time and photo.
2. **Identify.** On the **Investigate** screen the farmer presses **Predict Pest**.
   The photo goes to a trained AI model, which names the animal and says how
   sure it is.
3. **Act.** If it's a real threat, the farmer presses **Spray pesticide**, and
   the backend tells an Arduino to switch on the sprayer.

The app is written in plain language for farmers, not for technical users.

## Architecture Diagram
![Architecture Diagram](./pest_terminator/assets/Pest_term_Arch_v10.jpg)

### How the pieces fit together

```
Flutter app  ──HTTP──▶  FastAPI backend  ──▶  AI model (pest_cls_v1.pt)
 (alerts,               (localhost:8000)  └─▶  Arduino over serial (COM3) ──▶ sprayer relay
  investigate,
  Firebase auth)
```

| Part | Folder | What it does |
|---|---|---|
| Mobile/web app | `pest_terminator/lib/` | Flutter + GetX UI: login, reports (alerts list), investigate screen |
| Backend API | `pest_terminator/backend/` | FastAPI server for model predictions and spray commands |
| AI model | `pest_terminator/assets/model/` | Trained pest classifier, training/evaluation scripts and test reports |
| Hardware | `pest_terminator/arduino/` | Arduino UNO code that switches the spray relay on serial commands |

## Firebase configuration

Create `pest_terminator/lib/.env` from `pest_terminator/lib/.env.example` and
fill it with the Firebase app settings for each platform. These are client
configuration values, not secrets: Flutter bundles the `.env` asset into the
application, so do not put service-account credentials or private keys there.
Restrict Firebase API keys in Google Cloud and secure Firebase data with
Authentication, Firestore Security Rules, and App Check as appropriate.

`lib/firebase_options.dart` reads the environment asset, and `main.dart` loads it before initializing Firebase. 

## How to run

From `pest_terminator/`, run:

```sh
flutter pub get
flutter run
```

### Run the backend

The backend uses [uv](https://docs.astral.sh/uv/) and Python 3.15. In a second
terminal, from `pest_terminator/backend/`:

```sh
uv sync
uv run fastapi run main.py
```

The API runs at `http://localhost:8000` (the Android emulator reaches it at
`http://10.0.2.2:8000`). To point the app somewhere else, use
`flutter run --dart-define=API_BASE_URL=http://<host>:8000`.

Restart the backend after changing Python code: `fastapi run` does not auto-reload.

| Endpoint | Method | Purpose |
|---|---|---|
| `/` | GET | Health check |
| `/api/predict` | POST | Upload an image (`file` form field) and get the predicted animal |
| `/api/spray` | GET | Send the spray signal to the Arduino on `COM6` |

## AI model connection (Sai Donepudi)

The **Predict Pest** button on the Investigate screen is connected to the
trained species classifier, so farmers get a real prediction instead of demo data.

### The model

- **`pest_cls_v1.pt`**: a YOLO11n-cls classifier (Ultralytics), fine-tuned on animal photos at 224 px.
- **11 classes:** beaver, bird, coyote, livestock, other wildlife, person, pet,
  rabbit, rodent, squirrel, wild pig.
- **Test results:** 81.0% top-1 accuracy and 0.813 macro F1 on 2,167 held-out
  images from camera locations it never saw in training. The full report is in
  `assets/model/reports/RESULTS.md`.

### How a prediction works

1. The farmer presses **Predict Pest** (or **Re-run Prediction**).
2. `AlertsController.runPrediction()` clears the old results and shows a loading spinner.
3. `AlertsRepository.classify()` loads the alert's photo and `PredictService`
   uploads it to `POST /api/predict`.
4. The backend (`backend/app/features/predict/classifier.py`) runs the model on
   the photo and returns the top 3 animals with their probabilities:

   ```json
   {
     "species": "beaver",
     "confidence": 0.9995452761650085,
     "top": [
       {"label": "beaver", "confidence": 0.9995452761650085},
       {"label": "other_wildlife", "confidence": 0.00029306209762580693},
       {"label": "rodent", "confidence": 8.418282232014462e-05}
     ]
   }
   ```

5. The app turns the result into plain language for farmers:

   | Row | Example |
   |---|---|
   | Animal spotted | Beaver |
   | How sure the app is | Very sure (99.95%) |
   | Risk to crops | High |
   | Could also be | *(only shown for animals with a 5% chance or more)* |

   A footer shows when the check ran and reminds the farmer that the app is
   right about 8 out of 10 times, so they should look at the photo before spraying.

### Design notes

- **Exact confidence:** the backend sends the model's raw probability. The app
  shows 2 decimals and cuts off extra digits instead of rounding, so 99.954%
  shows as 99.95%, never a misleading 100%.
- **Confidence vs. accuracy:** "How sure the app is" is the model's confidence
  for *this* photo. The 81% figure is how often the model is right overall.
  A very sure answer can still be wrong.
- **Fast first prediction:** the model starts loading in a background thread
  when the server starts (a cold load takes 10–30 s). After that, a prediction
  takes about 0.1 s on CPU.
- **Thread-safe loading:** the model is loaded only once, even if a request
  arrives while it is still loading.
- **Safe errors:** a non-image upload returns `400` instead of crashing, and
  Ultralytics is stopped from trying to `pip install` packages at runtime.
  The app shows farmer-friendly messages such as *"Couldn't reach the pest checker."*
- **Why `.pt` and not `.onnx`:** `onnxruntime` has no wheels for Python 3.15 yet,
  so the backend uses Ultralytics/PyTorch, the same setup as `evaluate.py`.

### Files

| File | Role |
|---|---|
| `backend/main.py` | `POST /api/predict` endpoint, background model warm-up, CORS for POST |
| `backend/app/features/predict/classifier.py` | Loads `pest_cls_v1.pt` and runs predictions |
| `lib/services/predict_service.dart` | Uploads the image and parses the response |
| `lib/features/reports/data/alerts_repository.dart` | Builds the farmer-friendly result rows |
| `lib/features/reports/controllers/alert_controller.dart` | Runs predictions, loading/error state, re-run timestamp |
| `lib/features/investigate/screens/investigate_screen.dart` | Results card, Predict / Re-run button, "Checked at" footer |

### Next steps

- Load alert photos from the camera / Firestore instead of bundled assets
  (only the first sample alert has a photo right now).
- Fill in the alert's species after a prediction.
- Test the model on real field-camera photos; it has only been tested on the dataset so far.

## Feature contributions (Asmitha D. aka RedShadow30)

### Firebase authentication

The app uses Firebase Authentication so users can register & sign in. Firebase manages the auth session.

| File | Role |
|---|---|
| `lib/services/auth_service.dart` | Firebase register, login, sign-out, and current-user methods |
| `lib/features/auth/login/screens/login.dart` | Login form and sign-in validation |
| `lib/features/auth/login/screens/register.dart` | Account registration screen |
| `lib/firebase_options.dart` | Platform-specific Firebase configuration loaded from the app environment |

### Reports and Investigate screens

The pest-alert experience: alert search and grouping by month, priority and status colors, summary counts, investigation details, and results cards.
The screens uses temporary alert data until Firestore is connected.

| File | Role |
|---|---|
| `lib/features/reports/models/pest_alert.dart` | Pest alert, priority, status, date, and search fields |
| `lib/features/reports/screens/report_screen.dart` | Alert search, summary, timeline, and monthly grouping |
| `lib/features/investigate/screens/investigate_screen.dart` | Alert details, prediction controls, results, and spray action |
| `lib/features/reports/controllers/alert_controller.dart` | Alert selection, filtering, loading, and prediction state |

### Spray button and Arduino control

The **Spray pesticide** button connects to FastAPI backend and then an Arduino relay. The app sends a spray request, the backend opens the Arduino serial connection, and the Arduino turns the relay (LED) on for a short time before turning it off.
Represents pesticide being sprayed.

| File | Role |
|---|---|
| `lib/services/spray_service.dart` | Calls `GET /api/spray` and reports request failures |
| `backend/main.py` | Opens the Arduino serial port and sends `1` / `0` spray commands |
| `arduino/spray.cpp` | Receives serial commands and controls the relay |

### MQTT and AWS pest detection pipeline

The edge-to-cloud alert pipeline: An Arduino publishes a pest image filename and timestamp through a Python bridge, an MQTT subscriber runs classification, and high-confidence detections are sent to AWS IoT and trigger a relay on Arduino (no Wifi here). MQTT keeps the detection queued when the network is unavailable (QoS1), while the bridge still signals the Arduino locally.

| File | Role |
|---|---|
| `arduino/dataSupply.cpp` | Sends image filenames and timestamps from the Arduino, relay (LED) alert |
| `backend/app/features/mqtt/bridge.py` | Reads Arduino serial data and publishes MQTT messages |
| `backend/app/features/mqtt/subscriber.py` | Runs the model and forwards confidence above 0.70 to AWS |
| `aws/lambda_func.py` | Writes the detection and optional S3 action-plan PDF URL to Firestore |

#### How to run this pipeline

Subscribe AWS IoT Core's MQTT Test Client to "pest/detections" topic.

Terminal 1 (PowerShell as Admin): Start Mosquitto Broker
```
net stop mosquitto
& "C:\Program Files\mosquitto\mosquitto.exe" -c "C:\Program Files\mosquitto\mosquitto.conf" -v
```
Terminal 2 (Bash): Optional - Monitor topic
```
"C:\Program Files\mosquitto\mosquitto_sub.exe" -h 127.0.0.1 -t "pest_images/" -v
```
Terminal 3 (Bash): Run MQTT Subscriber to pest_images topic
```
cd backend
python -m app.features.mqtt.subscriber
```
Terminal 4 (Bash): Run Arduino bridge
```
cd backend
python -m app.features.mqtt.bridge
```

Two bridges
- **Serial bridge** = `bridge.py` (Arduino ↔ MQTT)
- **Cloud bridge** = the built-in Mosquitto bridge (laptop broker <-> AWS IoT)

## The flow

```
Arduino ──USB serial──► bridge.py ──► Mosquitto (laptop) ──► subscriber.py
                                            │                      │
                                            │◄── pest/detections ──┘
                                            │
                                  cloud bridge (TLS, port 8883)
                                            ▼
                                      AWS IoT Core
```

### Step by step

1. **Arduino** reads its sensor and sends data as text over the USB serial port. Knows nothing about MQTT or the network.
2. **`bridge.py`** (the serial bridge) reads the serial port and publishes each reading as an MQTT message to the local Mosquitto broker. Translates serial into MQTT.
3. **Mosquitto**, running on the laptop, is the central message hub. Programs publish to named topics and others subscribe to them.
4. **`subscriber.py`** subscribes to the readings, applies the logic (for example, deciding whether it's a pest detection), and publishes the result to the topic `pest/detections` with QoS 1.
5. **The cloud bridge** is configured in `mosquitto.conf`. Any message published to `pest/detections` is automatically forwarded to AWS IoT Core over an encrypted TLS connection on port 8883, authenticated with a certificate. No Python code is involved in this step.
6. **AWS IoT Core** receives the message on `pest/detections`. From there it can be viewed in the MQTT test client and routed to AWS Lambda.
7. **AWS Lambda** reads all the messages in pest/detections. Uses pest species name to retrieve it's action plan from S3 bucket (if exists). Writes the pest alert + respective action to the "detections" collection in Firestore.
8. **App** updates the reports screen with the pest alerts from "detections" collection.

### Design Notes

- **Each piece does one job.** The Arduino senses, `bridge.py` translates, `subscriber.py` decides, and Mosquitto delivers. You can change one without touching the others.
- **Only Mosquitto talks to the cloud.** The scripts need no AWS code or certificates, and the certificates live in one place.
- **Offline tolerance.** With QoS 1, a persistent session, and `persistence true`, messages queue up in mosquitto.db (on laptop/edge) if the internet drops and are sent when it returns, up to the queue limit.
- **Security.** AWS only accepts connections with the right certificate, and the certificate's policy limits what the laptop is allowed to publish.
- **Other.** Arduino programs and AWS scripts do not run on app. They are added to repo for future reference.

### What's next
- Experiment ideal confidence score threshold. (adjusting threshold to find lowest False Negative/False Positive cases. Lower FN is more optimal in this use case because it means detected pest is not discarded.)
- Firestore to app connection for real-time alerts data in app (user-specific).
- ESP32-CAM connection for images to be sent rather than filename. (We tried before but try again harder lol)
- Agents triggered by AWS Lambda if the pest guide/action plan does not exist in S3. Agents research and create a pest-specific action plan for user and store in S3 for future detections.
- Spray API as POST request and connected to MQTT pest/alerts topic.