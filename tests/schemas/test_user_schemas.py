import pytest
from pydantic import ValidationError
from src.schemas.user import UserCreate

def test_password_regex_failure():
    """Test password failing the regex validation (missing special char)."""

    with pytest.raises(ValidationError) as exc_info:
        UserCreate(email="test@example.com", password="Password123456")
    assert "at least one uppercase, lowercase, number, and special character" in str(exc_info.value)

def test_password_zxcvbn_weak(monkeypatch):
    """Test password that passes regex but fails zxcvbn strength check with suggestions."""

    mock_result = {
        "score": 1,
        "feedback": {
            "suggestions": ["Add another word or two.", "Uncommon words are better."]
        }
    }
    monkeypatch.setattr("src.schemas.user.zxcvbn", lambda x: mock_result)
    
    with pytest.raises(ValidationError) as exc_info:
        # Meets regex, but we mock zxcvbn to return weak score
        UserCreate(email="test@example.com", password="StrongPassword123!")
        
    assert "Password is too weak." in str(exc_info.value)
    assert "Add another word or two." in str(exc_info.value)

def test_password_zxcvbn_weak_no_suggestions(monkeypatch):
    """Test password that fails zxcvbn but has no specific feedback suggestions."""
    
    mock_result = {
        "score": 2,
        "feedback": {} # No suggestions
    }
    monkeypatch.setattr("src.schemas.user.zxcvbn", lambda x: mock_result)
    
    with pytest.raises(ValidationError) as exc_info:
        UserCreate(email="test@example.com", password="StrongPassword123!")
        
    assert "Please add unexpected words or phrases." in str(exc_info.value)
