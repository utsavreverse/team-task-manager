from celery.result import AsyncResult
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from src.api.dependencies import get_current_user
from src.models.user import User
from src.worker.celery_app import celery_app


router = APIRouter(prefix="/jobs", tags=["jobs"])


class JobStatus(BaseModel):
    job_id: str
    status: str
    result: str | None = None


@router.get("/{job_id}", response_model=JobStatus)
async def get_job_status(
    job_id: str,
    current_user: User = Depends(get_current_user),
):
    """
    Get the status of a Celery background job by its ID.
    Only authenticated users can check job history.
    """
    task_result = AsyncResult(job_id, app=celery_app)

    return JobStatus(
        job_id=job_id,
        # 'status' will be things like PENDING, SUCCESS, FAILURE, RETRY
        status=task_result.state,
        result=str(task_result.result) if task_result.result else None,
    )
