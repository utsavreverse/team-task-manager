import pytest
from unittest.mock import MagicMock, AsyncMock
from uuid import uuid4, UUID
from datetime import datetime, timezone

from sqlmodel import select
from src.worker.tasks import (
    _create_audit_sync, 
    send_daily_digest, 
    send_task_assignment_email,
    create_audit_log_entry,
    _get_digest_data
)
from src.models.audit import Audit
from src.models.task import Task, Status
from src.models.user import User

@pytest.mark.asyncio
async def test_create_audit_sync_logic(db_session, admin_user):
    """Test the internal audit log creation logic."""

    task_id = str(uuid4())
    await _create_audit_sync(
        task_id=task_id,
        user_id=str(admin_user.id),
        previous_status=None,
        new_status="pending"
    )
    
    stmt = select(Audit).where(Audit.task_id == UUID(task_id))
    result = await db_session.execute(stmt)
    audit = result.scalar_one_or_none()
    
    assert audit is not None
    assert audit.user_id == admin_user.id
    assert audit.new_status == Status.pending

def test_create_audit_log_entry_success(monkeypatch):
    """Test that the audit log entry creation task runs without retrying on success."""

    def safe_run(coro):
        coro.close()
        return True
    mock_run = MagicMock(side_effect=safe_run)
    monkeypatch.setattr("src.worker.tasks.asyncio.run", mock_run)
    create_audit_log_entry("user_id", "task_id", "pending", "in_progress")
    assert mock_run.called

def test_create_audit_log_entry_retry(monkeypatch):
    """Test that the audit log entry creation task retries on database exceptions."""

    def safe_run(coro):
        coro.close()
        raise Exception("DB Error")
    mock_run = MagicMock(side_effect=safe_run)
    monkeypatch.setattr("src.worker.tasks.asyncio.run", mock_run)
    
    mock_retry = MagicMock(side_effect=Exception("Retry Triggered"))
    monkeypatch.setattr(create_audit_log_entry, "retry", mock_retry)
    
    with pytest.raises(Exception, match="Retry Triggered"):
        create_audit_log_entry("user_id", "task_id", "pending", "in_progress")

def test_send_task_assignment_email_rendering(monkeypatch):
    """Test that the task assignment email is rendered and sent correctly."""

    mock_send = MagicMock()
    monkeypatch.setattr("src.worker.tasks.send_email", mock_send)
    
    send_task_assignment_email(
        assignee_email="assignee@example.com",
        assigner_email="assigner@example.com",
        task_name="Email Test Task",
        due_date="2026-12-30T12:00:00+00:00",
        description="Test Description"
    )
    
    assert mock_send.called
    args, kwargs = mock_send.call_args
    assert kwargs["recipient"] == "assignee@example.com"
    assert "Email Test Task" in kwargs["html_content"]

def test_send_task_assignment_email_retry(monkeypatch):
    """Test that the task assignment email retries on sending exceptions."""

    mock_send = MagicMock(side_effect=Exception("SMTP Error"))
    monkeypatch.setattr("src.worker.tasks.send_email", mock_send)
    
    mock_retry = MagicMock(side_effect=Exception("Retry Triggered"))
    monkeypatch.setattr(send_task_assignment_email, "retry", mock_retry)
    
    with pytest.raises(Exception, match="Retry Triggered"):
        send_task_assignment_email(
            assignee_email="assignee@example.com",
            assigner_email="assigner@example.com",
            task_name="Task",
            due_date="2026-12-30T12:00:00+00:00",
            description="Desc"
        )

@pytest.mark.asyncio
async def test_get_digest_data_logic(monkeypatch, admin_user, member_user):
    """Test the internal logic of fetching digest data for the daily digest email."""

    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_session.exec.return_value = mock_result
    mock_result.all.return_value = [("Fake Task", member_user.email)]
    
    mock_session_maker = MagicMock()
    mock_session_maker.return_value.__aenter__.return_value = mock_session
    mock_session_maker.return_value.__aexit__.return_value = None
    
    monkeypatch.setattr("src.worker.tasks.AsyncSession", mock_session_maker)
    
    data = await _get_digest_data()
    assert len(data) == 1
    assert data[0][1] == member_user.email

def test_send_daily_digest_logic_mocked(monkeypatch, member_user):
    """Test the internal logic of sending the daily digest email with mocked data."""

    now = datetime.now(timezone.utc)
    task = Task(title="Digest Task", description="Mock Desc", due_date=now)
    mock_data = [(task, member_user.email)]
    
    def safe_run(coro):
        coro.close()
        return mock_data
    monkeypatch.setattr("src.worker.tasks.asyncio.run", lambda x: safe_run(x))
    
    mock_send = MagicMock()
    monkeypatch.setattr("src.worker.tasks.send_email", mock_send)
    
    send_daily_digest()
    
    assert mock_send.called
    args, kwargs = mock_send.call_args
    assert args[1] == member_user.email
    assert "Digest Task" in args[2]

def test_send_daily_digest_no_data(monkeypatch):
    """Test that the daily digest task handles the case where there is no data to send."""

    def safe_run(coro):
        coro.close()
        return []
    monkeypatch.setattr("src.worker.tasks.asyncio.run", lambda x: safe_run(x))
    # Should just return
    send_daily_digest()

def test_send_daily_digest_exception(monkeypatch, member_user):
    """Test that the daily digest task handles exceptions from the email sending logic gracefully."""

    
    now = datetime.now(timezone.utc)
    task = Task(title="Digest", description="D", due_date=now)
    
    def safe_run(coro):
        coro.close()
        return [(task, member_user.email)]
    monkeypatch.setattr("src.worker.tasks.asyncio.run", lambda x: safe_run(x))
    
    mock_send = MagicMock(side_effect=Exception("SMTP Err"))
    monkeypatch.setattr("src.worker.tasks.send_email", mock_send)
    
    # Needs to handle exception gracefully
    send_daily_digest()
