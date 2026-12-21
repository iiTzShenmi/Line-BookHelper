"""Serve the existing web app with an isolated BookHelper forwarding route."""
import requests
from flask import request, Response, abort
import re
from apps.web.main import app, port
from waitress import serve


@app.post("/bookhelper/callback")
def bookhelper_callback():
    try:
        response = requests.post(
            "http://127.0.0.1:5187/callback",
            data=request.get_data(),
            headers={"Content-Type": "application/json",
                     "X-Line-Signature": request.headers.get("X-Line-Signature", "")},
            timeout=25,
        )
        return "", response.status_code
    except requests.RequestException:
        return "", 503


@app.get("/bookhelper/images/<key>.png")
def book_image_gateway(key):
    if not re.fullmatch("[0-9a-f]{48}", key):
        abort(404)
    r = requests.get(f"http://127.0.0.1:5187/images/{key}.png", timeout=5)
    if r.status_code != 200:
        abort(404)
    return Response(r.content, mimetype="image/png", headers={"Cache-Control": "private, no-store"})


if __name__ == "__main__":
    serve(app, host="0.0.0.0", port=port(), threads=8)
