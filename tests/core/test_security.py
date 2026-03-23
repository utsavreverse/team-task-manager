import pytest
import jwt
from uuid import uuid4
from datetime import timedelta
from src.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    TokenType
)

def test_create_tokens_with_expires_delta():
    """Test token creation with a custom expiration delta."""

    uid = uuid4()
    delta = timedelta(minutes=5)
    
    access_token = create_access_token(subject=uid, expires_delta=delta)
    refresh_token = create_refresh_token(subject=uid, expires_delta=delta)
    
    assert isinstance(access_token, str)
    assert isinstance(refresh_token, str)

def test_decode_token_type_mismatch():
    """Test decoding an access token while expecting a refresh token."""

    from src.core.config import get_settings
    from datetime import datetime, timezone
    settings = get_settings()
    
    payload = {
        "sub": str(uuid4()),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        "type": TokenType.access,
        "jti": str(uuid4())
    }
    mismatched_token = jwt.encode(payload, settings.JWT_SECRET_REFRESH, algorithm=settings.JWT_ALGORITHM)
    
    with pytest.raises(jwt.InvalidTokenError, match="Token type mismatch"):
        decode_token(mismatched_token, type=TokenType.refresh)

def test_decode_token_invalid():
    """Test decoding an entirely invalid string."""

    with pytest.raises(jwt.InvalidTokenError):
        decode_token("not.a.real.token")

def test_decode_token_expired():
    """Test decoding an expired token."""
    
    uid = uuid4()
    # Create an already expired token
    delta = timedelta(seconds=-10)
    access_token = create_access_token(subject=uid, expires_delta=delta)
    
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_token(access_token, type=TokenType.access)
