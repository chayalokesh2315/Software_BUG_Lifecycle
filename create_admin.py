"""Create the first administrator interactively; never accepts a plaintext password argument."""
import getpass
from app import create_app
from app.db import get_db
from werkzeug.security import generate_password_hash

app = create_app()
with app.app_context():
    username = input("Admin username: ").strip()
    email = input("Admin email: ").strip().lower()
    password = getpass.getpass("Admin password (minimum 12 characters): ")
    confirm = getpass.getpass("Confirm password: ")
    if not username or not email or len(password) < 12 or password != confirm:
        raise SystemExit("Invalid input: username/email required, passwords must match and be at least 12 characters.")
    db = get_db()
    if db.execute("SELECT id FROM users WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?)", (username, email)).fetchone():
        raise SystemExit("A user with that username or email already exists.")
    db.execute("INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, 'Admin')",
               (username, email, generate_password_hash(password)))
    db.commit()
    print("Administrator created successfully.")
