# AWS IoT to Lambda function that writes a detection to Firestore with the pest "action plan" for farmer.
# Action plan is a PDF stored in S3, and the URL is included in the Firestore document if it exists.

import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from urllib.parse import quote

API_KEY = os.environ["FIREBASE_API_KEY"]
PROJECT = os.environ["FIREBASE_PROJECT_ID"]
EMAIL = os.environ["FIREBASE_EMAIL"]
PASSWORD = os.environ["FIREBASE_PASSWORD"]
S3_BUCKET = os.environ["S3_BUCKET"]
S3_REGION = os.environ["S3_REGION"]
SPECIES_WITH_PDF = {"rodent"}          # species that have guides/<species>.pdf in S3

# Makes an HTTP request. Used later for sign-in
def _request(url, body, method="POST", token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        print("HTTP error", e.code, e.read().decode())
        raise

# Signs in to Firebase and returns an ID token for use in Firestore requests.
def _sign_in():
    url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={API_KEY}"
    data = _request(url, {"email": EMAIL, "password": PASSWORD, "returnSecureToken": True})
    return data["idToken"]

# Retrieves PDF URL for a pest if it exists aka action plan. TODO: Agents feature research & create new guide if PDF does not exist.
def pdf_url(pest):
    return f"https://{S3_BUCKET}.s3.{S3_REGION}.amazonaws.com/{quote(f'guides/{pest}.pdf')}"


def lambda_handler(event, context):
    pest, ts = event["pest"], event["timestamp"]
    doc_id = f"{pest}_{ts}"            # deterministic, so a redelivered message overwrites itself

    # Pest Data that is stored
    fields = {
        "pest": {"stringValue": pest},
        "confidence": {"doubleValue": float(event["confidence"])},
        "timestamp": {"stringValue": ts},
        "receivedAt": {"timestampValue": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")},
        "pdfUrl": {"stringValue": pdf_url(pest)} if pest in SPECIES_WITH_PDF else {"nullValue": None},
    }

    token = _sign_in()
    url = (f"https://firestore.googleapis.com/v1/projects/{PROJECT}"
           f"/databases/(default)/documents/detections/{quote(doc_id, safe='')}")
    _request(url, {"fields": fields}, method="PATCH", token=token)

    print(f"Wrote detections/{doc_id}")
    return {"ok": True, "id": doc_id}