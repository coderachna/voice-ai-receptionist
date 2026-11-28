"""Build secrets.env for the cloud deployment:  python make_secrets.py

Copies your keys from .env (skipping LIVEKIT_* which LiveKit Cloud provides itself)
and adds your Google key file as one line of text, GOOGLE_SERVICE_ACCOUNT_B64.
secrets.env is git-ignored. Never commit or share it.
"""
import base64
from pathlib import Path

from dotenv import dotenv_values

HERE = Path(__file__).parent
SKIP = {"LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET", "GOOGLE_SERVICE_ACCOUNT_FILE"}

values = {k: v for k, v in dotenv_values(HERE / ".env").items() if v and k not in SKIP}

key_file = HERE / "service_account.json"
if not key_file.exists():
    raise SystemExit("service_account.json not found in the project folder.")
values["GOOGLE_SERVICE_ACCOUNT_B64"] = base64.b64encode(key_file.read_bytes()).decode()

lines = [f"{k}={v}" for k, v in values.items()]
(HERE / "secrets.env").write_text("\n".join(lines) + "\n")
print(f"Wrote secrets.env with {len(lines)} secrets:")
for k in values:
    print("  -", k)
