"""
live_gradcam_e2e_verification.py — Full live E2E verification of Grad-CAM on Render deployment.
"""

import io
import json
import time
import urllib.request
import urllib.parse
import urllib.error
import numpy as np
from PIL import Image

BACKEND_URL = "https://ihas-backend.onrender.com"
FRONTEND_URL = "https://ihas-frontend.onrender.com"


def make_test_lesion_image() -> bytes:
    # Generate synthetic lesion RGB image
    arr = np.full((224, 224, 3), 180, dtype=np.uint8)
    # Dark central circle
    y, x = np.ogrid[:224, :224]
    mask = (x - 112) ** 2 + (y - 112) ** 2 <= 50 ** 2
    arr[mask] = [70, 40, 30]
    img = Image.fromarray(arr)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def http_post_multipart(url: str, fields: dict, files: list, headers: dict) -> dict:
    boundary = "----WebKitFormBoundary7MA4YWxkTrZu0gW"
    body = bytearray()

    for k, v in fields.items():
        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode("utf-8"))
        body.extend(f"{v}\r\n".encode("utf-8"))

    for field_name, filename, file_bytes, content_type in files:
        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode("utf-8"))
        body.extend(f"Content-Type: {content_type}\r\n\r\n".encode("utf-8"))
        body.extend(file_bytes)
        body.extend(b"\r\n")

    body.extend(f"--{boundary}--\r\n".encode("utf-8"))

    req_headers = {
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Content-Length": str(len(body)),
        **headers
    }
    req = urllib.request.Request(url, data=bytes(body), headers=req_headers, method="POST")
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    print(f"=== 1. Checking Live Backend Health at {BACKEND_URL} ===")
    health_req = urllib.request.Request(f"{BACKEND_URL}/api/v1/health")
    with urllib.request.urlopen(health_req) as resp:
        health_data = json.loads(resp.read().decode("utf-8"))
        print(f"Health check status: {resp.status}, data: {health_data}")
        assert health_data["status"] == "healthy"
        assert health_data["database"] == "connected"
        assert health_data["ml_model_version"] == "v1.0.0-mobilenetv3s"

    print("\n=== 2. Patient Demo Login / Provision ===")
    patient_email = "demo.patient@health.internal"
    patient_pass = "Password123!"

    # Try login, if 401 try register then login
    login_payload = json.dumps({"email": patient_email, "password": patient_pass}).encode("utf-8")
    login_req = urllib.request.Request(
        f"{BACKEND_URL}/api/v1/auth/login",
        data=login_payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    patient_token = None
    try:
        with urllib.request.urlopen(login_req) as resp:
            patient_auth = json.loads(resp.read().decode("utf-8"))
            patient_token = patient_auth["access_token"]
    except urllib.error.HTTPError:
        print("Registering demo patient...")
        reg_payload = json.dumps({
            "email": patient_email,
            "password": patient_pass,
            "full_name": "Alice Johnson (Demo Patient)",
            "role": "PATIENT"
        }).encode("utf-8")
        reg_req = urllib.request.Request(
            f"{BACKEND_URL}/api/v1/auth/register",
            data=reg_payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(reg_req) as resp:
            pass
        with urllib.request.urlopen(login_req) as resp:
            patient_auth = json.loads(resp.read().decode("utf-8"))
            patient_token = patient_auth["access_token"]

    print(f"Patient login success! Token prefix: {patient_token[:15]}...")

    print("\n=== 3. Creating Skin Assessment (Patient Flow) ===")
    img_bytes = make_test_lesion_image()
    fields = {
        "duration_weeks": "4",
        "duration_not_sure": "false",
        "itching": "YES",
        "pain_score": "2",
        "pain_not_sure": "false",
        "spontaneous_bleeding": "NO",
        "rapid_growth_or_change": "NO",
        "elevation_change": "NO",
        "additional_notes": "Automated Grad-CAM live test"
    }
    files = [("images", "lesion_sample.jpg", img_bytes, "image/jpeg")]
    
    assessment_res = http_post_multipart(
        f"{BACKEND_URL}/api/v1/assessments",
        fields=fields,
        files=files,
        headers={"Authorization": f"Bearer {patient_token}"}
    )
    assessment_id = assessment_res["id"]
    pred_details = assessment_res.get("prediction_details")
    print(f"Assessment created: ID = {assessment_id}")
    print(f"Triage status = {assessment_res.get('triage_status')}")
    print(f"Prediction details = {pred_details}")

    print("\n=== 4. Verifying Patient Grad-CAM Isolation ===")
    # Confirm Grad-CAM is NOT generated or exposed in the patient assessment creation response
    if pred_details:
        assert pred_details.get("gradcam_overlay") is None, "Grad-CAM must NOT be present in patient assessment result!"
        print("PASS: Grad-CAM overlay is correctly absent from patient response (Patient isolation confirmed).")

    # Fetch assessment detail as patient
    patient_get_req = urllib.request.Request(
        f"{BACKEND_URL}/api/v1/assessments/{assessment_id}",
        headers={"Authorization": f"Bearer {patient_token}"}
    )
    with urllib.request.urlopen(patient_get_req) as resp:
        patient_detail = json.loads(resp.read().decode("utf-8"))
        p_pred = patient_detail.get("prediction_details")
        if p_pred:
            assert p_pred.get("gradcam_overlay") is None, "Grad-CAM must NOT be present in patient detail get!"
            print("PASS: Grad-CAM overlay is correctly absent from GET /api/v1/assessments/{id} for patient.")

    print("\n=== 5. Patient Shares Assessment with Doctor ===")
    # Get doctor directory
    doc_dir_req = urllib.request.Request(
        f"{BACKEND_URL}/api/v1/reviews/doctors",
        headers={"Authorization": f"Bearer {patient_token}"}
    )
    docs = []
    with urllib.request.urlopen(doc_dir_req) as resp:
        docs = json.loads(resp.read().decode("utf-8"))

    # If no doctor in directory yet, register demo doctor first
    doc_email = "demo.doctor@health.internal"
    doc_pass = "Password123!"
    doc_token = None
    
    doc_login_payload = json.dumps({"email": doc_email, "password": doc_pass}).encode("utf-8")
    doc_login_req = urllib.request.Request(
        f"{BACKEND_URL}/api/v1/auth/login",
        data=doc_login_payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(doc_login_req) as resp:
            doc_auth = json.loads(resp.read().decode("utf-8"))
            doc_token = doc_auth["access_token"]
    except urllib.error.HTTPError:
        print("Registering demo doctor...")
        doc_reg_payload = json.dumps({
            "email": doc_email,
            "password": doc_pass,
            "full_name": "Dr. Sarah Mitchell, MD",
            "role": "DOCTOR",
            "license_number": "MD-DERM-2026-991",
            "specialization": "Dermatology & Cutaneous Oncology",
            "clinic_name": "Metro Dermatology & Skin Surgery Center"
        }).encode("utf-8")
        doc_reg_req = urllib.request.Request(
            f"{BACKEND_URL}/api/v1/auth/register",
            data=doc_reg_payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(doc_reg_req) as resp:
            pass
        with urllib.request.urlopen(doc_login_req) as resp:
            doc_auth = json.loads(resp.read().decode("utf-8"))
            doc_token = doc_auth["access_token"]

    # Re-fetch doctor directory
    with urllib.request.urlopen(doc_dir_req) as resp:
        docs = json.loads(resp.read().decode("utf-8"))
        assert len(docs) > 0, "No doctors available in directory"
        target_doc = docs[0]
        doctor_id = target_doc["id"]
        print(f"Target doctor: {target_doc['full_name']} (ID: {doctor_id})")

    share_payload = json.dumps({
        "assessment_id": assessment_id,
        "doctor_id": doctor_id,
        "patient_consent": True,
        "patient_notes": "Please evaluate this lesion with AI explainability."
    }).encode("utf-8")
    share_req = urllib.request.Request(
        f"{BACKEND_URL}/api/v1/reviews/share",
        data=share_payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {patient_token}"
        },
        method="POST"
    )
    with urllib.request.urlopen(share_req) as resp:
        referral_res = json.loads(resp.read().decode("utf-8"))
        referral_id = referral_res["id"]
        print(f"Referral shared successfully! Referral ID = {referral_id}")

    print("\n=== 6. Clinician Demo Login Verified ===")
    print(f"Doctor login success! Token prefix: {doc_token[:15]}...")

    print("\n=== 7. Doctor Opens Clinical Review (On-Demand Grad-CAM Verification) ===")
    doc_review_req = urllib.request.Request(
        f"{BACKEND_URL}/api/v1/doctor/reviews/{referral_id}",
        headers={"Authorization": f"Bearer {doc_token}"}
    )
    
    gradcam_overlay = None
    ai_screening = None
    doc_review = None
    
    for attempt in range(1, 15):
        with urllib.request.urlopen(doc_review_req) as resp:
            doc_review = json.loads(resp.read().decode("utf-8"))
            ai_screening = doc_review.get("ai_screening")
            gradcam_overlay = ai_screening.get("gradcam_overlay") if ai_screening else None
            
            if gradcam_overlay:
                print(f"Doctor review status: {doc_review.get('status')}")
                print(f"AI Screening detail: predicted_class = {ai_screening.get('predicted_class')}, confidence = {ai_screening.get('confidence')}")
                break
            else:
                print(f"Attempt {attempt}/14: Waiting for new deployment rollout on Render (10s)...")
                time.sleep(10)
    
    assert gradcam_overlay is not None, "Doctor review MUST contain on-demand Grad-CAM overlay!"
    assert gradcam_overlay.startswith("data:image/jpeg;base64,"), "Grad-CAM overlay must be a valid JPEG data URI!"
    assert ai_screening.get("explanation_type") == "Grad-CAM model attention visualization"
    print(f"PASS: On-demand Grad-CAM overlay successfully generated for Doctor Review!")
    print(f"Overlay data URI length: {len(gradcam_overlay)} characters")
    print(f"Explanation type: {ai_screening.get('explanation_type')}")
    print(f"Disclaimer: {doc_review.get('disclaimer')}")

    print("\n=== 8. Doctor Submits Professional Review ===")
    review_update_payload = json.dumps({
        "status": "REVIEWED",
        "professional_notes": "Grad-CAM verified focal pattern in central lesion region.",
        "patient_visible_notes": "Clinical review complete. Continue standard skin tracking.",
        "recommended_action": "Routine annual skin check."
    }).encode("utf-8")
    review_update_req = urllib.request.Request(
        f"{BACKEND_URL}/api/v1/doctor/reviews/{referral_id}",
        data=review_update_payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {doc_token}"
        },
        method="POST"
    )
    with urllib.request.urlopen(review_update_req) as resp:
        updated_review = json.loads(resp.read().decode("utf-8"))
        assert updated_review["status"] == "REVIEWED"
        print(f"PASS: Doctor professional review saved with status '{updated_review['status']}'")

    print("\n=== 9. Frontend HTML & Bundle Verification ===")
    frontend_req = urllib.request.Request(FRONTEND_URL)
    with urllib.request.urlopen(frontend_req) as resp:
        html = resp.read().decode("utf-8")
        assert "<!doctype html>" in html.lower()
        print(f"Frontend Static Site HTTP {resp.status} verified at {FRONTEND_URL}")

    print("\n=======================================================")
    print("ALL LIVE END-TO-END GRAD-CAM VERIFICATIONS PASSED 100%!")
    print("=======================================================")


if __name__ == "__main__":
    main()
