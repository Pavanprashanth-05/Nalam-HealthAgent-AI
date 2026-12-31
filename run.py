"""Start the development server:  python run.py"""
import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    if os.getenv("PRELOAD_MODELS", "false").lower() in {"1", "true", "yes"}:
        app.extensions["agent"].warm_up()   # downloads/loads models before the first request
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")),
            debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
