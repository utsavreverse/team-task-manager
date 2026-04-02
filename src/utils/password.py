from pydantic import AfterValidator
import re
import secrets
import string
from typing import Annotated
from zxcvbn import zxcvbn


def validate_password_strength(password: str) -> str:
    # -------------------------------------------------------------------------------------------------------------
    # MANUAL VALIDATION: Check for at least one uppercase, lowercase, number, and special character using regex
    # -------------------------------------------------------------------------------------------------------------

    regex_pattern = r"^(?=.*[A-Z])(?=.*[a-z])(?=.*\d)(?=.*[!@#$%^&*(),.?\":{}|<>]).+$"

    # If manual validation fails return an error message indicating the password requirements
    if not re.match(regex_pattern, password):
        raise ValueError(
            "Password must contain at least one uppercase, lowercase, number, and special character."
        )

    # -------------------------------------------------------------------------------------------------------------
    # ZXCVBN VALIDATION: Check password strength using zxcvbn and ensure it meets a minimum score threshold
    # -------------------------------------------------------------------------------------------------------------

    result = zxcvbn(password)
    # Using .get() to prevent KeyErrors
    score = result.get("score", 0)

    if score < 3:
        feedback = result.get(
            "feedback", {}
        )  # Get feedback dictionary, default to empty if not present
        suggestions = feedback.get(
            "suggestions", []
        )  # Get suggestions list, default to empty if not present

        # Construct an error message that includes the zxcvbn suggestions if available, or a generic message if not
        msg = "Password is too weak. " + (
            " ".join(suggestions)
            if suggestions
            else "Please add unexpected words or phrases."
        )
        raise ValueError(msg.strip())

    return password


# Define a type alias for a password string that must pass the validate_password_strength
PasswordStrength = Annotated[str, AfterValidator(validate_password_strength)]


def generate_secure_password() -> str:
    """
    Generates a strong, random password that guarantees compliance with the
    validate_password_strength regex (uppercase, lowercase, number, special char).
    """

    alphabet = string.ascii_letters + string.digits + '!@#$%^&*(),.?":{}|<>'

    while True:
        # Generate a 16 character password
        password = "".join(secrets.choice(alphabet) for i in range(16))

        # Check against manual policy
        regex_pattern = (
            r"^(?=.*[A-Z])(?=.*[a-z])(?=.*\d)(?=.*[!@#$%^&*(),.?\":{}|<>]).+$"
        )
        if re.match(regex_pattern, password):
            # Check against zxcvbn policy
            result = zxcvbn(password)
            if result.get("score", 0) >= 3:
                return password
