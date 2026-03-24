from pydantic import AfterValidator
import re
from typing import Annotated
from zxcvbn import zxcvbn


def validate_password_strength(password: str) -> str:
    # manual validation
    regex_pattern = r"^(?=.*[A-Z])(?=.*[a-z])(?=.*\d)(?=.*[!@#$%^&*(),.?\":{}|<>]).+$"

    if not re.match(regex_pattern, password):
        raise ValueError(
            "Password must contain at least one uppercase, lowercase, number, and special character."
        )

    # zxcvbn validation
    result = zxcvbn(password)
    # Using .get() to prevent KeyErrors
    score = result.get("score", 0)

    if score < 3:
        feedback = result.get("feedback", {})
        suggestions = feedback.get("suggestions", [])
        msg = "Password is too weak. " + (
            " ".join(suggestions)
            if suggestions
            else "Please add unexpected words or phrases."
        )
        raise ValueError(msg.strip())

    return password


PasswordStrength = Annotated[str, AfterValidator(validate_password_strength)]
