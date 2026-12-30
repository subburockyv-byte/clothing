# clothing
# FASHN AI: Fashion Recommendation and Virtual Styling System

A web application that combines online fashion browsing with AI-assisted styling tools.

## 1. Problem
Online shoppers often cannot tell which size, colour or outfit will suit them before buying.

## 2. Solution
FASHN AI brings styling help into the shopping experience: recommendations, size and skin tone tools, virtual try-on and 3D previews.

## 3. Features
| Feature | What it does |
|---|---|
| Stylist chatbot | Matches requests for occasion, colour and budget with catalogue items |
| Size prediction | Suggests an approximate size from measurements, with optional photo help |
| Skin tone detection | Analyses a photo and suggests colours |
| Virtual try-on | Previews a garment on the user's photo |
| AI wardrobe | Builds outfits from photos of the user's clothes |
| 3D studio | Creates a 3D model from a product photo |
| Weather and occasion | Suggests clothing to suit conditions and events |
| Shopping | Products, wishlist, cart, checkout and orders |
| Admin | Dashboard for managing the store |

## 4. Technology
| Area | Tools |
|---|---|
| Frontend | React, Vite, React Router, Three.js, Framer Motion |
| Backend | Python, Flask |
| Database | MySQL |
| Image processing and ML | OpenCV, MediaPipe, scikit-learn |
| External services | Gemini, YouCam, Stability AI, Open-Meteo; OpenAI or Ollama for chat |

## 5. How it works
The React frontend sends requests to a Flask API. The API reads store data from MySQL and runs local image processing or calls an external AI service, then returns the result to the page.

## 6. Run it locally
Requirements: Python, Node.js and MySQL.

1. Create a database named `major_project` and import `backend/database/schema.sql`. Set the connection details in `backend/app.py`.
2. Create `backend/.env` with your own API keys.
3. Start the backend:
```bash
cd backend
pip install -r requirements.txt
python app.py
```
4. Start the frontend in a second terminal:
```bash
cd frontend
npm install
npm run dev
```

https://github.com/user-attachments/assets/a2a36f20-5737-4eb1-bc20-d8710682677a


## 8. Limitations
- Several features depend on third-party services and need API keys.
- Size suggestions are estimates.

## 9. Future work
- Online deployment
- Testing recommendation and size accuracy with users
