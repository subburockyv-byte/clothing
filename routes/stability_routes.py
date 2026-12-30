
import os
import re
import uuid
from pathlib import Path

import requests
from dotenv import load_dotenv
from flask import (
    Blueprint,
    jsonify,
    request,
    send_from_directory,
    url_for,
)

stability_bp = Blueprint("stability_3d", __name__)

# Tripo API v3
TRIPO_BASE_URL = "https://openapi.tripo3d.ai/v3"

TRIPO_UPLOAD_URL = f"{TRIPO_BASE_URL}/files"
TRIPO_GENERATE_URL = f"{TRIPO_BASE_URL}/generation/image-to-model"

MAX_IMAGE_BYTES = 20 * 1024 * 1024

ALLOWED_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"

UPLOAD_DIR = (
    Path(__file__).resolve().parent.parent
    / "uploads"
    / "3d"
)

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

TIMEOUT = 120

MODEL_VERSION = "v3.5-20261108"


def load_api_key():
    load_dotenv(ENV_PATH, override=True)
    return (os.getenv("TRIPO_API_KEY") or "").strip().strip("\"'")


def api_headers():
    key = load_api_key()

    return {
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
    }


def parse_response(response):
    try:
        return response.json()
    except ValueError:
        return {
            "message": response.text[:1500]
        }


def tripo_error(response, data):
    return {
        "status": "error",
        "message": (
            data.get("message")
            or data.get("suggestion")
            or "Tripo API request failed."
        ),
        "details": data,
        "http_status": response.status_code,
    }


def validate_tripo_response(response, data):
    if not response.ok:
        return False

    if data.get("code", 0) != 0:
        return False

    return True


@stability_bp.route("/3d/key-status", methods=["GET"])
def key_status():
    key = load_api_key()

    return jsonify({
        "status": "success" if key else "error",
        "key_loaded": bool(key),
        "provider": "Tripo",
        "message": (
            "Tripo API key configured."
            if key
            else "Add TRIPO_API_KEY to backend/.env."
        )
    }), (200 if key else 500)


@stability_bp.route("/3d/models/<filename>", methods=["GET"])
def serve_model(filename):
    # Only permit generated GLB filenames.
    if not re.fullmatch(r"[a-f0-9-]+\.glb", filename):
        return jsonify({
            "status": "error",
            "message": "Invalid model filename."
        }), 400

    return send_from_directory(
        UPLOAD_DIR,
        filename,
        mimetype="model/gltf-binary",
        as_attachment=False
    )


@stability_bp.route("/3d/generate", methods=["POST"])
def generate_3d_model():

    api_key = load_api_key()

    if not api_key:
        return jsonify({
            "status": "error",
            "message": "TRIPO_API_KEY is missing from backend/.env."
        }), 500

    image = request.files.get("image")

    if image is None or not image.filename:
        return jsonify({
            "status": "error",
            "message": "Upload an image using the image field."
        }), 400

    mimetype = image.mimetype

    if mimetype not in ALLOWED_TYPES:
        return jsonify({
            "status": "error",
            "message": "Only JPG, PNG and WebP images are supported."
        }), 400

    image_bytes = image.read(MAX_IMAGE_BYTES + 1)

    if not image_bytes:
        return jsonify({
            "status": "error",
            "message": "The uploaded image is empty."
        }), 400

    if len(image_bytes) > MAX_IMAGE_BYTES:
        return jsonify({
            "status": "error",
            "message": "Image must be smaller than 20 MB."
        }), 400

    filename = f"{uuid.uuid4().hex}{ALLOWED_TYPES[mimetype]}"

    headers = api_headers()

    try:
        # STEP 1: Upload image directly to Tripo.
        # No public image URL or PUBLIC_BASE_URL required.

        upload_response = requests.post(
            TRIPO_UPLOAD_URL,
            headers=headers,
            files={
                "file": (
                    filename,
                    image_bytes,
                    mimetype
                )
            },
            timeout=TIMEOUT
        )

        upload_data = parse_response(upload_response)

        if not validate_tripo_response(
            upload_response,
            upload_data
        ):
            print(
                "TRIPO UPLOAD ERROR:",
                upload_response.status_code,
                upload_data
            )

            return jsonify(
                tripo_error(upload_response, upload_data)
            ), 502

        file_token = (
            upload_data.get("data", {}).get("file_token")
        )

        if not file_token:
            return jsonify({
                "status": "error",
                "message": "Tripo did not return a file token.",
                "details": upload_data
            }), 502

        # STEP 2: Submit image-to-3D generation task.

        payload = {
            "input": file_token,
            "model": MODEL_VERSION,
            "texture": True,
            "pbr": True,
            "texture_quality": "standard"
        }

        generate_response = requests.post(
            TRIPO_GENERATE_URL,
            headers={
                **headers,
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=TIMEOUT
        )

        generate_data = parse_response(generate_response)

        if not validate_tripo_response(
            generate_response,
            generate_data
        ):
            print(
                "TRIPO GENERATION ERROR:",
                generate_response.status_code,
                generate_data
            )

            return jsonify(
                tripo_error(
                    generate_response,
                    generate_data
                )
            ), 502

        task_id = (
            generate_data.get("data", {}).get("task_id")
        )

        if not task_id:
            return jsonify({
                "status": "error",
                "message": "Tripo did not return a task ID.",
                "details": generate_data
            }), 502

        # STEP 3: Return task ID to frontend.
        # Frontend checks /3d/status/<job_id>.

        return jsonify({
            "status": "pending",
            "job_id": task_id,
            "task_id": task_id,
            "backend": "Tripo",
            "message": "3D generation started."
        }), 200

    except requests.Timeout:
        return jsonify({
            "status": "error",
            "message": "Tripo API request timed out."
        }), 504

    except requests.RequestException as exc:
        print("TRIPO CONNECTION ERROR:", str(exc))

        return jsonify({
            "status": "error",
            "message": "Could not connect to Tripo API."
        }), 502

    except Exception as exc:
        print("3D GENERATION ERROR:", repr(exc))

        return jsonify({
            "status": "error",
            "message": "Unexpected 3D generation error."
        }), 500


@stability_bp.route("/3d/status/<job_id>", methods=["GET"])
def check_3d_status(job_id):

    api_key = load_api_key()

    if not api_key:
        return jsonify({
            "status": "error",
            "message": "TRIPO_API_KEY is missing."
        }), 500

    # Prevent malformed task IDs from entering the API URL.
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", job_id):
        return jsonify({
            "status": "error",
            "message": "Invalid Tripo task ID."
        }), 400

    task_url = f"{TRIPO_BASE_URL}/tasks/{job_id}"

    try:
        response = requests.get(
            task_url,
            headers=api_headers(),
            timeout=TIMEOUT
        )

        data = parse_response(response)

        if not validate_tripo_response(response, data):
            print(
                "TRIPO STATUS ERROR:",
                response.status_code,
                data
            )

            return jsonify(
                tripo_error(response, data)
            ), 502

        task = data.get("data", {})

        tripo_status = task.get("status", "queued")
        progress = task.get("progress", 0)

        # STEP 1: Generation still running.

        if tripo_status in ("queued", "running"):
            return jsonify({
                "status": "pending",
                "job_id": job_id,
                "progress": progress,
                "message": "3D model is being generated."
            }), 200

        # STEP 2: Generation failed.

        if tripo_status in ("failed", "cancelled"):
            return jsonify({
                "status": "failed",
                "job_id": job_id,
                "message": (
                    task.get("message")
                    or "Tripo 3D generation failed."
                ),
                "details": task
            }), 200

        # STEP 3: Generation succeeded.

        if tripo_status == "success":

            output = task.get("output", {})
            remote_model_url = output.get("model_url")

            if not remote_model_url:
                return jsonify({
                    "status": "error",
                    "job_id": job_id,
                    "message": "Tripo completed the task but returned no GLB URL.",
                    "details": task
                }), 502

            # Save generated GLB locally so the existing
            # frontend viewer can load it from this backend.

            local_filename = f"{job_id}.glb"
            local_path = UPLOAD_DIR / local_filename

            if not local_path.exists():

                model_response = requests.get(
                    remote_model_url,
                    timeout=TIMEOUT,
                    stream=True
                )

                if not model_response.ok:
                    return jsonify({
                        "status": "error",
                        "job_id": job_id,
                        "message": "Could not download the generated GLB."
                    }), 502

                temp_path = UPLOAD_DIR / f"{job_id}.tmp"

                try:
                    with open(temp_path, "wb") as model_file:
                        for chunk in model_response.iter_content(
                            chunk_size=1024 * 1024
                        ):
                            if chunk:
                                model_file.write(chunk)

                    if not temp_path.exists() or temp_path.stat().st_size == 0:
                        raise OSError("Downloaded GLB is empty.")

                    temp_path.replace(local_path)

                finally:
                    if temp_path.exists():
                        temp_path.unlink()

            glb_url = (
                request.host_url.rstrip("/")
                + url_for(
                    "stability_3d.serve_model",
                    filename=local_filename
                )
            )

            return jsonify({
                "status": "done",
                "job_id": job_id,
                "progress": 100,
                "glb_url": glb_url,
                "viewer_url": glb_url,
                "backend": "Tripo",
                "message": "3D model generated successfully."
            }), 200

        return jsonify({
            "status": "pending",
            "job_id": job_id,
            "progress": progress,
            "message": f"Tripo task status: {tripo_status}"
        }), 200

    except requests.Timeout:
        return jsonify({
            "status": "error",
            "message": "Tripo status request timed out."
        }), 504

    except requests.RequestException as exc:
        print("TRIPO STATUS CONNECTION ERROR:", str(exc))

        return jsonify({
            "status": "error",
            "message": "Could not connect to Tripo."
        }), 502

    except Exception as exc:
        print("TRIPO STATUS ERROR:", repr(exc))

        return jsonify({
            "status": "error",
            "message": "Could not retrieve the generated 3D model."
        }), 500
