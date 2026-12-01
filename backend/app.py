
import os
import hmac

from pathlib import Path
from flask import Flask, send_from_directory, request, Response

from backend.database import initialize_database
from backend.routes import api


BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = Flask(
    __name__,
    static_folder=str(FRONTEND_DIR),
    static_url_path=""
)

app.register_blueprint(api)

initialize_database()


# ==========================================
# PORTFOLIO DEMO ACCESS PROTECTION
# ==========================================

@app.before_request
def require_demo_auth():

    # Authentication is enabled only for the
    # portfolio deployment.
    if os.environ.get("DEPLOYMENT_MODE") != "portfolio":
        return None

    # Allow Render to check whether the app is healthy.
    if request.path == "/health":
        return None

    username = os.environ.get("DEMO_USERNAME")
    password = os.environ.get("DEMO_PASSWORD")

    # Fail closed if deployment credentials are missing.
    if not username or not password:
        return Response(
            "Demo access is not configured.",
            status=503,
            mimetype="text/plain"
        )

    credentials = request.authorization

    if credentials is None:
        return Response(
            "Authentication required.",
            status=401,
            headers={
                "WWW-Authenticate":
                    'Basic realm="Universal Web Scraper Demo"'
            }
        )

    supplied_username = credentials.username or ""
    supplied_password = credentials.password or ""

    username_valid = hmac.compare_digest(
        supplied_username.encode("utf-8"),
        username.encode("utf-8")
    )

    password_valid = hmac.compare_digest(
        supplied_password.encode("utf-8"),
        password.encode("utf-8")
    )

    if not username_valid or not password_valid:
        return Response(
            "Invalid demo credentials.",
            status=401,
            headers={
                "WWW-Authenticate":
                    'Basic realm="Universal Web Scraper Demo"'
            }
        )

    return None


# ==========================================
# HEALTH CHECK
# ==========================================

@app.route("/health")
def health():
    return {"status": "healthy"}, 200


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def home():
    return send_from_directory(FRONTEND_DIR, "index.html")


if __name__ == "__main__":
    app.run(debug=True)
