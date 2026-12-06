import os
from app import create_app

app = create_app()

if __name__ == "__main__":
    # Use a production WSGI server (for example Gunicorn) outside local development.
    app.run(host=os.environ.get("SBL_HOST", "127.0.0.1"),
            port=int(os.environ.get("SBL_PORT", "5000")), debug=False)
