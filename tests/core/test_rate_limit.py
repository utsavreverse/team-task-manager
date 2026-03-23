import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from src.core.rate_limit import init_rate_limiter, settings

@pytest.mark.asyncio
async def test_init_rate_limiter():
    """Test the initialization of the rate limiter with Redis."""
    
    with patch("src.core.rate_limit.redis.from_url") as mock_from_url, \
         patch("src.core.rate_limit.FastAPILimiter.init", new_callable=AsyncMock) as mock_init:
         
        mock_conn = MagicMock()
        mock_from_url.return_value = mock_conn
        
        await init_rate_limiter()
        
        mock_from_url.assert_called_once_with(
            str(settings.REDIS_URL),
            encoding="utf-8",
            decode_responses=True
        )
        mock_init.assert_called_once_with(mock_conn)
