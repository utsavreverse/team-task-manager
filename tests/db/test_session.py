import pytest
from src.db.session import get_db
from sqlalchemy.ext.asyncio import AsyncSession
from unittest.mock import patch, MagicMock, AsyncMock

@pytest.mark.asyncio
async def test_get_db_yields_session():
    """Test that get_db generator yields a session properly."""
    
    # We mock async_session_maker so we don't use the real DB engine 
    # that was bound at module load time.
    mock_session = AsyncMock(spec=AsyncSession)
    
    # Create an async context manager mock
    mock_session_maker = MagicMock()
    mock_session_maker.return_value.__aenter__.return_value = mock_session
    mock_session_maker.return_value.__aexit__.return_value = None

    with patch("src.db.session.async_session_maker", mock_session_maker):
        generator = get_db()
        session = await anext(generator)
        assert session is mock_session
