from flask import Blueprint, request, jsonify

import os
import traceback

import cv2
import numpy as np
import MySQLdb.cursors

from ai.skin_detection.detect import detect_skin_color
from database.db import mysql


# =========================================================
# BLUEPRINT
# =========================================================

skintone_bp = Blueprint(
    "skintone",
    __name__
)


# =========================================================
# BACKEND URL
# =========================================================

BACKEND_URL = "http://127.0.0.1:5000"


# =========================================================
# CREATE SKIN MASK
# =========================================================

def create_skin_mask(image_rgb):

    r = image_rgb[:, :, 0].astype(np.int16)
    g = image_rgb[:, :, 1].astype(np.int16)
    b = image_rgb[:, :, 2].astype(np.int16)

    skin_mask = (
        (r > 70) &
        (g > 40) &
        (b > 20) &
        (r > g) &
        (g > b) &
        ((r - g) > 8) &
        ((g - b) > 5)
    )

    return skin_mask


# =========================================================
# TEST ROUTE
# =========================================================

@skintone_bp.route(
    "/detect-skin-photo-test",
    methods=["GET"]
)
def detect_skin_photo_test():

    return jsonify({
        "status": "success",
        "success": True,
        "message": "Skin Tone API route is working correctly."
    })


# =========================================================
# DETECT SKIN TONE
# =========================================================

@skintone_bp.route(
    "/detect-skin-photo",
    methods=["POST"]
)
def detect_skin_photo():

    try:

        # -------------------------------------------------
        # CHECK FILE
        # -------------------------------------------------

        if "image" not in request.files:

            return jsonify({
                "status": "error",
                "success": False,
                "message": "Please upload an image."
            }), 400


        file = request.files["image"]


        # -------------------------------------------------
        # CHECK FILE NAME
        # -------------------------------------------------

        if file.filename == "":

            return jsonify({
                "status": "error",
                "success": False,
                "message": "No image selected."
            }), 400


        # -------------------------------------------------
        # CHECK FILE SIZE
        # -------------------------------------------------

        file.seek(0, 2)

        file_size = file.tell()

        file.seek(0)

        MAX_SIZE = 5 * 1024 * 1024


        if file_size > MAX_SIZE:

            return jsonify({
                "status": "error",
                "success": False,
                "message": (
                    "Image size is too large. "
                    "Maximum allowed size is 5 MB."
                )
            }), 400


        # -------------------------------------------------
        # READ IMAGE
        # -------------------------------------------------

        file_bytes = np.frombuffer(
            file.read(),
            np.uint8
        )


        image = cv2.imdecode(
            file_bytes,
            cv2.IMREAD_COLOR
        )


        if image is None:

            return jsonify({
                "status": "error",
                "success": False,
                "message": "Unable to read the uploaded image."
            }), 400


        # -------------------------------------------------
        # RESIZE
        # -------------------------------------------------

        height, width = image.shape[:2]

        max_width = 900


        if width > max_width:

            scale = max_width / width

            new_width = int(
                width * scale
            )

            new_height = int(
                height * scale
            )


            image = cv2.resize(
                image,
                (
                    new_width,
                    new_height
                )
            )


        # -------------------------------------------------
        # BGR → RGB
        # -------------------------------------------------

        image_rgb = cv2.cvtColor(
            image,
            cv2.COLOR_BGR2RGB
        )


        # -------------------------------------------------
        # SKIN MASK
        # -------------------------------------------------

        skin_mask = create_skin_mask(
            image_rgb
        )


        # -------------------------------------------------
        # SKIN PIXELS
        # -------------------------------------------------

        skin_pixels = image_rgb[
            skin_mask
        ]


        if len(skin_pixels) < 100:

            return jsonify({
                "status": "error",
                "success": False,
                "message": (
                    "Could not detect enough skin area. "
                    "Please upload a clear face photo "
                    "with good lighting."
                )
            }), 400


        # -------------------------------------------------
        # FILTER PIXELS
        # -------------------------------------------------

        brightness = np.mean(
            skin_pixels,
            axis=1
        )


        filtered_pixels = skin_pixels[
            (brightness > 45) &
            (brightness < 245)
        ]


        if len(filtered_pixels) >= 50:

            skin_pixels = filtered_pixels


        # -------------------------------------------------
        # MEDIAN RGB
        # -------------------------------------------------

        median_rgb = np.median(
            skin_pixels,
            axis=0
        ).astype(int)


        r = int(median_rgb[0])
        g = int(median_rgb[1])
        b = int(median_rgb[2])


        print()
        print("================================")
        print("AI SKIN TONE DETECTION")
        print("================================")
        print("R:", r)
        print("G:", g)
        print("B:", b)
        print("SKIN PIXELS:", len(skin_pixels))
        print("================================")
        print()


        # -------------------------------------------------
        # DETECT COLOR
        # -------------------------------------------------

        result = detect_skin_color(
            (r, g, b)
        )


        # -------------------------------------------------
        # RESPONSE
        # -------------------------------------------------

        return jsonify({

            "status": "success",

            "success": True,

            "detected_rgb": {
                "r": r,
                "g": g,
                "b": b
            },

            "skin_color": result[
                "skin_color"
            ],

            "recommended_colors":
                result[
                    "recommended_colors"
                ]

        }), 200


    except Exception as e:

        print()
        print("================================")
        print("SKIN TONE ERROR")
        print("================================")
        print(str(e))
        print("================================")
        print()

        traceback.print_exc()


        return jsonify({

            "status": "error",

            "success": False,

            "message": str(e)

        }), 500


# =========================================================
# COLOR KEYWORDS
# =========================================================

COLOR_KEYWORDS = {

    "royal blue": [
        "royal blue",
        "blue",
        "navy"
    ],

    "blue": [
        "blue",
        "royal blue",
        "navy"
    ],

    "navy": [
        "navy",
        "blue"
    ],

    "emerald green": [
        "emerald green",
        "emerald",
        "green"
    ],

    "green": [
        "green",
        "emerald"
    ],

    "purple": [
        "purple",
        "violet",
        "lavender"
    ],

    "violet": [
        "violet",
        "purple"
    ],

    "lavender": [
        "lavender",
        "purple"
    ],

    "burgundy": [
        "burgundy",
        "maroon",
        "wine"
    ],

    "maroon": [
        "maroon",
        "burgundy",
        "wine"
    ],

    "wine": [
        "wine",
        "burgundy",
        "maroon"
    ],

    "white": [
        "white",
        "ivory",
        "cream"
    ],

    "cream": [
        "cream",
        "white",
        "ivory"
    ],

    "ivory": [
        "ivory",
        "white",
        "cream"
    ],

    "black": [
        "black"
    ],

    "red": [
        "red"
    ],

    "pink": [
        "pink",
        "rose"
    ],

    "rose": [
        "rose",
        "pink"
    ],

    "yellow": [
        "yellow",
        "mustard"
    ],

    "mustard": [
        "mustard",
        "yellow"
    ],

    "brown": [
        "brown",
        "beige",
        "tan"
    ],

    "beige": [
        "beige",
        "brown",
        "tan"
    ],

    "tan": [
        "tan",
        "brown",
        "beige"
    ],

    "grey": [
        "grey",
        "gray"
    ],

    "gray": [
        "gray",
        "grey"
    ],

    "orange": [
        "orange",
        "peach"
    ],

    "peach": [
        "peach",
        "orange"
    ]

}


# =========================================================
# GET COLOR KEYWORDS
# =========================================================

def get_color_keywords(color_name):

    if not color_name:
        return []

    color_name = str(
        color_name
    ).strip().lower()


    return COLOR_KEYWORDS.get(
        color_name,
        [color_name]
    )


# =========================================================
# PRODUCT IMAGE URL
# =========================================================

def make_product_image_url(image):

    if not image:
        return ""


    value = str(
        image
    ).strip()


    if (
        value.startswith("http://") or
        value.startswith("https://")
    ):
        return value


    if value.startswith(
        "/api/product-image/"
    ):
        return (
            BACKEND_URL +
            value
        )


    if value.startswith(
        "api/product-image/"
    ):
        return (
            BACKEND_URL +
            "/" +
            value
        )


    filename = os.path.basename(
        value
    )


    return (
        BACKEND_URL +
        "/api/product-image/" +
        filename
    )


# =========================================================
# SKIN TONE PRODUCT RECOMMENDATION
# =========================================================

@skintone_bp.route(
    "/skin-tone-products",
    methods=["POST"]
)
def skin_tone_products():

    try:

        data = request.get_json(
            silent=True
        ) or {}


        colors = data.get(
            "colors",
            []
        )


        gender = data.get(
            "gender",
            ""
        )


        # =================================================
        # NORMALIZE GENDER
        # =================================================

        gender = str(
            gender
        ).strip().lower()


        if gender not in [
            "women",
            "men"
        ]:

            return jsonify({

                "success": False,

                "status": "error",

                "message":
                    "Please choose Women or Men.",

                "products": []

            }), 400


        # =================================================
        # NORMALIZE COLORS
        # =================================================

        if not isinstance(
            colors,
            list
        ):
            colors = [colors]


        color_names = []


        for color in colors:

            if not color:
                continue


            value = str(
                color
            ).strip().lower()


            if (
                value and
                value not in color_names
            ):

                color_names.append(
                    value
                )


        if not color_names:

            return jsonify({

                "success": False,

                "status": "error",

                "message":
                    "No recommended colors received.",

                "products": []

            }), 400


        print()
        print("================================")
        print("SKIN TONE PRODUCT SEARCH")
        print("================================")
        print("GENDER:", gender)
        print("COLORS:", color_names)
        print("================================")
        print()


        # =================================================
        # DATABASE
        # =================================================

        cursor = mysql.connection.cursor(
            MySQLdb.cursors.DictCursor
        )


        # =================================================
        # IMPORTANT:
        # GENDER FILTER IS DONE IN MYSQL
        # =================================================

        cursor.execute("""
            SELECT
                id,
                name,
                brand,
                description,
                image,
                price,
                discount,
                stock,
                colors,
                color,
                size,
                gender,
                occasion,
                rating
            FROM products
            WHERE stock > 0
            AND (
                LOWER(TRIM(gender)) = %s
                OR LOWER(TRIM(gender)) = 'unisex'
            )
            ORDER BY
                rating DESC,
                created_at DESC
            LIMIT 300
        """, (
            gender,
        ))


        products = cursor.fetchall()

        cursor.close()


        # =================================================
        # MATCH PRODUCTS
        # =================================================

        matched_products = []


        for product in products:

            product_color = str(
                product.get("color") or ""
            ).strip().lower()


            product_colors = str(
                product.get("colors") or ""
            ).strip().lower()


            product_name = str(
                product.get("name") or ""
            ).strip().lower()


            product_description = str(
                product.get("description") or ""
            ).strip().lower()


            searchable_text = " ".join([
                product_color,
                product_colors,
                product_name,
                product_description
            ])


            best_color = None
            best_score = 0


            # =================================================
            # COLOR MATCH
            # =================================================

            for selected_color in color_names:

                keywords = get_color_keywords(
                    selected_color
                )


                for keyword in keywords:

                    if not keyword:
                        continue


                    if keyword in searchable_text:

                        score = 70


                        if (
                            product_color ==
                            keyword
                        ):
                            score += 15


                        if keyword in product_colors:
                            score += 10


                        if keyword in product_name:
                            score += 5


                        score = min(
                            score,
                            99
                        )


                        if score > best_score:

                            best_score = score

                            best_color = (
                                selected_color
                            )


            # =================================================
            # ADD MATCHED PRODUCT
            # =================================================

            if best_color:

                product[
                    "matched_color"
                ] = best_color


                product[
                    "match_score"
                ] = best_score


                product[
                    "image"
                ] = make_product_image_url(
                    product.get("image")
                )


                matched_products.append(
                    product
                )


        # =================================================
        # SORT
        # =================================================

        matched_products.sort(

            key=lambda product: (

                int(
                    product.get(
                        "match_score",
                        0
                    )
                ),

                float(
                    product.get(
                        "rating",
                        0
                    ) or 0
                )

            ),

            reverse=True
        )


        # =================================================
        # MAX 20 PRODUCTS
        # =================================================

        matched_products = (
            matched_products[:20]
        )


        print(
            "GENDER FILTER:",
            gender
        )

        print(
            "MATCHED PRODUCTS:",
            len(matched_products)
        )


        # =================================================
        # RESPONSE
        # =================================================

        return jsonify({

            "success": True,

            "status": "success",

            "message":
                "Gender-based skin tone products found.",

            "gender":
                gender,

            "colors":
                color_names,

            "products":
                matched_products

        }), 200


    except Exception as e:

        print()
        print("================================")
        print("SKIN TONE PRODUCT ERROR")
        print("================================")
        print(str(e))
        print("================================")
        print()

        traceback.print_exc()


        return jsonify({

            "success": False,

            "status": "error",

            "message":
                "Unable to find recommended products.",

            "error":
                str(e),

            "products":
                []

        }), 500