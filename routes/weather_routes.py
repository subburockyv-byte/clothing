from flask import Blueprint, request, jsonify
import requests

from ai.weather_ai.weather import weather_recommend


# =====================================================
# WEATHER BLUEPRINT
# =====================================================

weather_bp = Blueprint(
    "weather",
    __name__
)


# =====================================================
# WEATHER OUTFIT API
# =====================================================

@weather_bp.route(
    "/weather-outfit",
    methods=["POST"]
)
def weather_outfit():

    try:

        data = request.get_json()

        if not data:

            return jsonify({
                "status": "error",
                "message": "No data received"
            }), 400


        # =================================================
        # GET WEATHER CONDITION
        # =================================================

        weather_condition = data.get(
            "condition",
            ""
        ).strip().lower()


        temperature = None


        # =================================================
        # CURRENT WEATHER USING GPS
        # =================================================

        if weather_condition == "current":

            latitude = data.get("latitude")
            longitude = data.get("longitude")


            if latitude is None or longitude is None:

                return jsonify({
                    "status": "error",
                    "message": "Location permission required"
                }), 400


            # -------------------------------------------------
            # Open-Meteo API
            # -------------------------------------------------

            weather_url = (
                "https://api.open-meteo.com/v1/forecast"
                f"?latitude={latitude}"
                f"&longitude={longitude}"
                "&current=temperature_2m,weather_code"
            )


            response = requests.get(
                weather_url,
                timeout=10
            )


            if response.status_code != 200:

                return jsonify({
                    "status": "error",
                    "message": "Unable to fetch current weather"
                }), 500


            weather_data = response.json()


            # -------------------------------------------------
            # Current Weather
            # -------------------------------------------------

            current = weather_data.get(
                "current",
                {}
            )


            temperature = current.get(
                "temperature_2m"
            )


            weather_code = current.get(
                "weather_code"
            )


            # -------------------------------------------------
            # Convert weather code
            # -------------------------------------------------

            weather_condition = get_weather_condition(
                weather_code
            )


        # =================================================
        # MANUAL WEATHER
        # =================================================

        else:

            temperature = None


        # =================================================
        # ALLOWED CONDITIONS
        # =================================================

        allowed_conditions = [
            "rainy",
            "snow",
            "sunny",
            "cloudy",
            "clear",
            "winter"
        ]


        if weather_condition not in allowed_conditions:

            return jsonify({

                "status": "error",

                "message":
                    "Invalid weather condition",

                "allowed":
                    allowed_conditions

            }), 400


        # =================================================
        # AI WEATHER RECOMMENDATION
        # =================================================

        recommendations = weather_recommend(
            weather_condition
        )


        # =================================================
        # RESPONSE
        # =================================================

        return jsonify({

            "status": "success",

            "condition":
                weather_condition,

            "temperature":
                temperature,

            "recommendations":
                recommendations

        }), 200


    except Exception as e:

        print(
            "Weather Recommendation Error:",
            str(e)
        )


        return jsonify({

            "status": "error",

            "message":
                str(e)

        }), 500


# =====================================================
# OPEN-METEO WEATHER CODE CONVERSION
# =====================================================

def get_weather_condition(code):


    if code is None:

        return "cloudy"


    # =================================================
    # Clear sky
    # =================================================

    if code == 0:

        return "clear"


    # =================================================
    # Mainly clear / partly cloudy
    # =================================================

    if code in [1, 2]:

        return "sunny"


    # =================================================
    # Overcast
    # =================================================

    if code == 3:

        return "cloudy"


    # =================================================
    # Fog
    # =================================================

    if code in [45, 48]:

        return "cloudy"


    # =================================================
    # Drizzle / Rain
    # =================================================

    if code in [
        51, 53, 55,
        56, 57,
        61, 63, 65,
        66, 67,
        80, 81, 82
    ]:

        return "rainy"


    # =================================================
    # Snow
    # =================================================

    if code in [
        71, 73, 75,
        77,
        85, 86
    ]:

        return "snow"


    # =================================================
    # Thunderstorm
    # =================================================

    if code in [
        95, 96, 99
    ]:

        return "rainy"


    # =================================================
    # Default
    # =================================================

    return "cloudy"