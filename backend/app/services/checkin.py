"""Daily signed QR codes used to record member check-ins."""

import base64
import hashlib
import hmac
from datetime import date, datetime, time, timedelta

from app.services.auth import TOKEN_SECRET


def create_daily_checkin_code(today: date | None = None) -> tuple[str, datetime]:
    day = today or date.today()
    day_text = day.isoformat()
    signature = hmac.new(
        TOKEN_SECRET,
        f"gymai-checkin:{day_text}".encode(),
        hashlib.sha256,
    ).digest()[:18]
    encoded_signature = base64.urlsafe_b64encode(signature).rstrip(b"=").decode()
    expires_at = datetime.combine(day + timedelta(days=1), time.min).astimezone()
    return f"{day_text}.{encoded_signature}", expires_at


def is_valid_daily_checkin_code(code: str, today: date | None = None) -> bool:
    try:
        day_text, supplied_signature = code.split(".", 1)
        day = date.fromisoformat(day_text)
    except (AttributeError, TypeError, ValueError):
        return False

    if day != (today or date.today()):
        return False

    expected_code, _ = create_daily_checkin_code(day)
    expected_signature = expected_code.split(".", 1)[1]
    return hmac.compare_digest(supplied_signature, expected_signature)
