"""Input validation and normalization helpers."""

import re
from typing import Any, Dict, Optional, Tuple


PHONE_ALLOWED_RE = re.compile(r"^[+\d\s().-]+$")
GENDER_MAP = {
    "male": "Male",
    "female": "Female",
    "other": "Other",
}


def normalize_lookup_id(raw_id: str) -> str:
    """Normalize an Application ID or Certificate ID for case-insensitive lookup."""
    cleaned = raw_id.strip().lstrip("#").upper()
    return cleaned


def validate_application_payload(data: Any) -> Tuple[Optional[Dict[str, str]], Dict[str, str]]:
    """Validate POST /api/applications request body.

    Returns (cleaned_data, errors). If errors is non-empty, cleaned_data is None.
    """
    if not isinstance(data, dict):
        return None, {"body": "Request body must be a JSON object."}

    errors: Dict[str, str] = {}
    cleaned: Dict[str, str] = {}

    for field in ("name", "phone", "gender", "city", "state"):
        raw_val = data.get(field)
        if not isinstance(raw_val, str) or not raw_val.strip():
            errors[field] = f"{field.capitalize()} is required."
        else:
            cleaned[field] = raw_val.strip()

    if "name" in cleaned and len(cleaned["name"]) > 120:
        errors["name"] = "Name must be 120 characters or fewer."

    if "phone" in cleaned:
        phone = cleaned["phone"]
        digits = sum(ch.isdigit() for ch in phone)
        if not PHONE_ALLOWED_RE.match(phone) or digits < 7 or digits > 15:
            errors["phone"] = "Phone must contain 7 to 15 digits and valid phone characters."

    if "gender" in cleaned:
        raw_gender = cleaned["gender"]
        normalized_gender = GENDER_MAP.get(raw_gender.lower())
        if not normalized_gender:
            errors["gender"] = "Gender must be Male, Female, or Other."
        else:
            cleaned["gender"] = normalized_gender

    if "city" in cleaned and len(cleaned["city"]) > 100:
        errors["city"] = "City must be 100 characters or fewer."

    if "state" in cleaned and len(cleaned["state"]) > 100:
        errors["state"] = "State must be 100 characters or fewer."

    if errors:
        return None, errors
    return cleaned, {}


def validate_login_payload(data: Any) -> Tuple[Optional[Tuple[str, str]], Dict[str, str]]:
    """Validate POST /api/admin/login request body."""
    if not isinstance(data, dict):
        return None, {"body": "Request body must be a JSON object."}

    errors: Dict[str, str] = {}
    username = data.get("username")
    password = data.get("password")

    if not isinstance(username, str) or not username.strip():
        errors["username"] = "Username is required."
    if not isinstance(password, str) or not password.strip():
        errors["password"] = "Password is required."

    if errors:
        return None, errors
    return (username.strip(), password), {}


def validate_reject_payload(data: Any) -> Tuple[Optional[str], Dict[str, str]]:
    """Validate optional reason field in PATCH /api/admin/applications/:id/reject."""
    if data is None:
        return None, {}
    if not isinstance(data, dict):
        return None, {"body": "Request body must be a JSON object."}
    reason = data.get("reason")
    if reason is None:
        return None, {}
    if not isinstance(reason, str):
        return None, {"reason": "Reason must be a string."}
    stripped = reason.strip()
    if len(stripped) > 500:
        return None, {"reason": "Reason must be 500 characters or fewer."}
    return (stripped or None), {}
