from flask import Flask
from flask_cors import CORS


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_mapping({
        "JSON_SORT_KEYS": False,
    })
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    from .api.routes import api_bp
    app.register_blueprint(api_bp, url_prefix="/api")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    return app
