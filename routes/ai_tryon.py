from flask import Blueprint, jsonify, request
import os
import base64
import cv2
import numpy as np

tryon_bp = Blueprint("tryon_bp", __name__)

UPLOAD_FOLDER = os.path.join(os.getcwd(), 'static', 'uploads')

@tryon_bp.route("/virtual-tryon", methods=["POST"])
def virtual_tryon():
    try:
        data = request.json
        user_image_data = data.get("user_image") # Base64 string of user photo
        garment_filename = data.get("garment_image") # Filename from product table

        if not user_image_data or not garment_filename:
            return jsonify({
                "success": False,
                "error": "User image and garment image are required."
            }), 400

        # 1. Decode user uploaded base64 image
        if "," in user_image_data:
            user_image_data = user_image_data.split(",")[1]
        
        user_bytes = base64.b64decode(user_image_data)
        np_user_arr = np.frombuffer(user_bytes, np.uint8)
        user_img = cv2.imdecode(np_user_arr, cv2.IMREAD_COLOR)

        if user_img is None:
            return jsonify({
                "success": False,
                "error": "Failed to decode the uploaded user image."
            }), 400

        # 2. Clean up garment filename / path safely
        if "uploads/" in garment_filename:
            garment_filename = garment_filename.split("uploads/")[-1]
        
        # Remove leading slashes if any
        garment_filename = garment_filename.lstrip("/")
        
        garment_path = os.path.join(UPLOAD_FOLDER, garment_filename)

        # Fallback check if file exists directly or inside static folder
        if not os.path.exists(garment_path):
            # Try alternative path resolution
            alt_path = os.path.join(os.getcwd(), garment_filename)
            if os.path.exists(alt_path):
                garment_path = alt_path
            else:
                return jsonify({
                    "success": False,
                    "error": f"Garment image not found on server at: {garment_path}"
                }), 404

        garment_img = cv2.imread(garment_path, cv2.IMREAD_UNCHANGED)

        if garment_img is None:
            return jsonify({
                "success": False,
                "error": f"Could not read image file at {garment_path}. It might be corrupted."
            }), 400

        # 3. Blending / Fitting Processing
        u_h, u_w, _ = user_img.shape
        g_h, g_w = garment_img.shape[:2]

        target_width = int(u_w * 0.55)
        aspect_ratio = g_h / g_w
        target_height = int(target_width * aspect_ratio)

        resized_garment = cv2.resize(garment_img, (target_width, target_height), interpolation=cv2.INTER_AREA)

        x_offset = int((u_w - target_width) / 2)
        y_offset = int(u_h * 0.32)

        if y_offset + target_height > u_h:
            target_height = u_h - y_offset
            resized_garment = resized_garment[:target_height, :]

        result_img = user_img.copy()
        for c in range(0, 3):
            if resized_garment.shape[2] == 4:
                alpha = resized_garment[:, :, 3] / 255.0 * 0.90
                result_img[y_offset:y_offset+target_height, x_offset:x_offset+target_width, c] = \
                    (alpha * resized_garment[:, :, c] + (1 - alpha) * result_img[y_offset:y_offset+target_height, x_offset:x_offset+target_width, c])
            else:
                result_img[y_offset:y_offset+target_height, x_offset:x_offset+target_width, c] = \
                    (0.85 * resized_garment[:, :, c] + 0.15 * result_img[y_offset:y_offset+target_height, x_offset:x_offset+target_width, c])

        # 4. Encode result back to Base64
        _, buffer = cv2.imencode('.jpg', result_img)
        encoded_result = base64.b64encode(buffer).decode('utf-8')
        generated_image_url = f"data:image/jpeg;base64,{encoded_result}"

        return jsonify({
            "success": True,
            "generated_image": generated_image_url
        })

    except Exception as e:
        print("Virtual Try-On Error:", str(e))
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500