import pytest
from unittest.mock import patch, MagicMock
from src.utils.email import send_email

def test_send_email_success():
    """Test successful email sending logic."""

    with patch("src.utils.email.smtplib.SMTP") as mock_smtp, \
         patch("src.utils.email.ssl.create_default_context") as mock_ssl:
         
        # Mock the SMTP server context manager
        mock_server = MagicMock()
        mock_smtp.return_value.__enter__.return_value = mock_server
        
        send_email(
            subject="Test Subject", 
            recipient="test@example.com", 
            html_content="<p>HTML</p>", 
            text_content="TEXT"
        )
        
        # Verify server interactions
        mock_server.starttls.assert_called_once()
        mock_server.login.assert_called_once()
        mock_server.send_message.assert_called_once()

def test_send_email_exception():
    """Test email sending failure and exception handling."""
    
    with patch("src.utils.email.smtplib.SMTP") as mock_smtp, \
         patch("src.utils.email.ssl.create_default_context"):
         
        mock_server = MagicMock()
        mock_smtp.return_value.__enter__.return_value = mock_server
        
        # Make send_message raise an exception
        mock_server.send_message.side_effect = Exception("SMTP Debug Error")
        
        with pytest.raises(Exception, match="SMTP Debug Error"):
            send_email(
                subject="Test Subject", 
                recipient="test@example.com", 
                html_content="<p>HTML</p>", 
                text_content="TEXT"
            )
