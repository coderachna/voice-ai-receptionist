"""WhatsApp messages via Meta's WhatsApp Cloud API (free test number for demos).

Settings in .env (if missing, messages are simply skipped and booking still works):
  WHATSAPP_TOKEN            access token from developers.facebook.com (WhatsApp > API Setup)
  WHATSAPP_PHONE_NUMBER_ID  the "Phone number ID" shown on the same page (NOT the phone number)
  OWNER_WHATSAPP            clinic owner's number, e.g. +919876543210
  DEFAULT_COUNTRY_CODE      added to 10-digit numbers, default 91 (India)
  WHATSAPP_API_VERSION      optional, e.g. v23.0 (blank = your app's default version)

Test-number rules: only the up to 5 numbers you added as recipients receive messages,
and a free-text message only arrives if that phone sent the test number a message
in the last 24 hours (send "hi" before a demo).
"""
import json
import logging
import os
import re
import urllib.error
import urllib.request

log = logging.getLogger("notify")

HINTS = {
    131030: "this phone is not in your test recipient list. Add it in Meta > WhatsApp > API Setup > 'To'.",
    131047: "24-hour window closed. From that phone, send 'hi' to the Meta test number on WhatsApp, then try again.",
    190: "access token expired or invalid. Generate a new token and update WHATSAPP_TOKEN.",
    100: "a setting is wrong. Check WHATSAPP_PHONE_NUMBER_ID (it is the ID, not the phone number).",
}


def _cfg(name: str) -> str:
    return os.getenv(name, "").strip()


def enabled() -> bool:
    return bool(_cfg("WHATSAPP_TOKEN") and _cfg("WHATSAPP_PHONE_NUMBER_ID"))


def to_e164(phone: str) -> str | None:
    """'98765 43210', '098765-43210', '+91 98765 43210' -> '+919876543210'. None if unusable."""
    if not phone:
        return None
    plus = phone.strip().startswith("+")
    digits = re.sub(r"\D", "", phone)
    if plus:
        return "+" + digits if 8 <= len(digits) <= 15 else None
    cc = _cfg("DEFAULT_COUNTRY_CODE") or "91"
    digits = digits.lstrip("0")
    if len(digits) == 10:
        return f"+{cc}{digits}"
    if digits.startswith(cc) and len(digits) == len(cc) + 10:
        return "+" + digits
    return None


def send_whatsapp(phone: str, text: str) -> bool:
    """Send one WhatsApp text. Returns True on success. Never raises."""
    if not enabled():
        log.info("WhatsApp not configured; skipped")
        return False
    to = to_e164(phone)
    if not to:
        log.warning("WhatsApp skipped: can't read phone number %r", phone)
        return False
    version = _cfg("WHATSAPP_API_VERSION")
    base = f"https://graph.facebook.com/{version + '/' if version else ''}"
    url = f"{base}{_cfg('WHATSAPP_PHONE_NUMBER_ID')}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": to.lstrip("+"),
        "type": "text",
        "text": {"body": text, "preview_url": False},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        method="POST",
        headers={"Authorization": f"Bearer {_cfg('WHATSAPP_TOKEN')}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            msg_id = (json.loads(r.read()).get("messages") or [{}])[0].get("id")
            log.info("WhatsApp sent to %s (%s)", to, msg_id)
            return True
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace")
        try:
            err = json.loads(raw).get("error", {})
        except ValueError:
            err = {}
        code = err.get("code")
        hint = HINTS.get(code, "")
        log.warning("WhatsApp to %s failed: HTTP %s, code %s: %s %s",
                    to, e.code, code, err.get("message", raw[:200]), ("-> " + hint) if hint else "")
    except Exception as e:
        log.warning("WhatsApp to %s failed: %s", to, e)
    return False


def send_template(phone: str, name: str = "hello_world", lang: str = "en_US") -> bool:
    """Send an approved template (works even when the 24-hour window is closed)."""
    to = to_e164(phone)
    if not (enabled() and to):
        return False
    version = _cfg("WHATSAPP_API_VERSION")
    url = f"https://graph.facebook.com/{version + '/' if version else ''}{_cfg('WHATSAPP_PHONE_NUMBER_ID')}/messages"
    payload = {"messaging_product": "whatsapp", "to": to.lstrip("+"), "type": "template",
               "template": {"name": name, "language": {"code": lang}}}
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {_cfg('WHATSAPP_TOKEN')}",
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            log.info("Template '%s' sent to %s (%s)", name, to, r.read().decode()[:200])
            return True
    except urllib.error.HTTPError as e:
        log.warning("Template to %s failed: HTTP %s %s", to, e.code, e.read().decode(errors="replace")[:300])
    except Exception as e:
        log.warning("Template to %s failed: %s", to, e)
    return False


def notify_owner(text: str) -> bool:
    owner = _cfg("OWNER_WHATSAPP")
    return send_whatsapp(owner, text) if owner else False


if __name__ == "__main__":
    # Test:  python notify.py                 (text to OWNER_WHATSAPP)
    #        python notify.py 9876543210      (text to that number)
    #        python notify.py template        (Meta's "hello_world" template to OWNER_WHATSAPP)
    import sys
    from dotenv import load_dotenv

    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = sys.argv[1:]
    use_template = "template" in args
    args = [a for a in args if a != "template"]
    target = args[0] if args else _cfg("OWNER_WHATSAPP")
    print("Sending to:", to_e164(target))
    if not enabled():
        print("NOT SENT - add WHATSAPP_TOKEN and WHATSAPP_PHONE_NUMBER_ID to .env first")
    elif use_template:
        ok = send_template(target)
        print("SENT (template)" if ok else "NOT SENT - see the line above for the reason")
    else:
        ok = send_whatsapp(target, "Test message from your AI receptionist. WhatsApp is working!")
        print("SENT" if ok else "NOT SENT - see the line above for the reason")