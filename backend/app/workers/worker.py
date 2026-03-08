# Placeholder for Celery worker tasks
from celery import Celery

celery_app = Celery("resume_assist", broker="redis://redis:6379/0", backend="redis://redis:6379/1")


@celery_app.task
def run_tailor(document_id: str, job_post_id: str) -> dict:
    # TODO: load inputs, call pipeline, persist outputs
    return {"status": "completed", "resume_version_id": "v1", "cover_letter_version_id": "v1"}
