"""Generate a private local env file once. Never print a secret."""

import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
env = root / ".env"
if not env.exists():
    text = (
        (root / ".env.example")
        .read_text()
        .replace("\nSECRET_KEY=\n", "\nSECRET_KEY=" + secrets.token_urlsafe(48) + "\n")
    )
    with env.open("x", encoding="utf-8") as f:
        f.write(text)
    env.chmod(0o600)
    print("Created local settings.")
else:
    print("Using existing .env file.")
