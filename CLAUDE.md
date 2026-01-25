# StrokeProcessor - AI Assistant Instructions

## CRITICAL RULES

1. **NEVER commit PHI or patient data** - Use anonymized test data only
2. **No PHI in logs** - Only log study UIDs, never patient names/IDs
3. **Run tests before committing**: `pytest`
4. **Code quality must pass**: `ruff check src tests`
5. **Type hints required**: All functions must have type annotations

## PROJECT CONTEXT

### Purpose

Backend processing server for stroke imaging. Receives DICOM studies from Orthanc PACS, processes them with AI plugins (e.g., LVO detection), and dispatches notifications to mobile apps like StrokeApp.

### Technology Stack

- **Framework**: FastAPI (async Python web framework)
- **Task Queue**: Celery + Redis
- **Database**: PostgreSQL + SQLAlchemy
- **DICOM**: pydicom for DICOM handling
- **Notifications**: Firebase Admin SDK (FCM)
- **HTTP Client**: httpx (async)

### Architecture

```
Orthanc PACS ──webhook──> FastAPI ──queue──> Celery Worker
                              │                    │
                              │                    ▼
                              │              AI Plugins
                              │                    │
                              ▼                    ▼
                         PostgreSQL ◄──── Results Storage
                              │
                              ▼
                      Notification Hub ──> Firebase/Webhooks
```

## BUILD & TEST COMMANDS

```bash
# Development
uvicorn src.api.main:app --reload --port 8000   # Run dev server
celery -A src.worker.celery_app worker -l info  # Run Celery worker

# Testing
pytest                          # Run all tests
pytest tests/unit/              # Unit tests only
pytest tests/integration/       # Integration tests only
pytest --cov=src               # With coverage

# Code quality
ruff check src tests            # Lint
ruff format src tests           # Format
mypy src                        # Type check

# Database
alembic upgrade head            # Apply migrations
alembic revision --autogenerate -m "message"  # Create migration

# Docker (development via devcontainer)
docker compose -f .devcontainer/docker-compose.yml up -d  # Start dev services
docker compose logs -f                                     # View logs
```

## PROJECT STRUCTURE

```
StrokeProcessor/
├── src/
│   ├── api/
│   │   ├── main.py             # FastAPI app, lifespan events
│   │   ├── deps.py             # Dependency injection
│   │   └── routes/
│   │       ├── webhook.py      # POST /api/v1/webhooks/orthanc/stable-study
│   │       ├── status.py       # GET /api/v1/studies/{uid}/status
│   │       └── health.py       # GET /health
│   ├── core/
│   │   ├── config.py           # Pydantic Settings (env vars)
│   │   └── logging.py          # structlog configuration
│   ├── services/
│   │   ├── orthanc_client.py   # DICOMweb client (httpx)
│   │   ├── notification_hub.py # Multi-consumer dispatcher
│   │   └── firebase_notifier.py # FCM push notifications
│   ├── processing/
│   │   ├── pipeline.py         # Job orchestration
│   │   └── plugins/
│   │       ├── base.py         # Abstract AIPlugin class
│   │       ├── placeholder.py  # Mock plugin for testing
│   │       └── registry.py     # Plugin discovery
│   ├── models/
│   │   ├── study.py            # Study webhook payload
│   │   └── job.py              # Processing job model
│   ├── db/
│   │   ├── database.py         # SQLAlchemy async engine
│   │   └── repositories/       # Data access layer
│   └── worker/
│       ├── celery_app.py       # Celery configuration
│       └── tasks.py            # Processing tasks
├── tests/
│   ├── unit/                   # Unit tests
│   ├── integration/            # Integration tests
│   └── fixtures/               # Test data
├── .devcontainer/
│   ├── devcontainer.json       # VS Code devcontainer config
│   ├── Dockerfile              # Development container
│   └── docker-compose.yml      # Development services
├── alembic/                    # Database migrations
│   └── versions/
└── ai_models/                  # Model files (gitignored)
```

## KEY PATTERNS

### Webhook Handler Pattern

```python
# src/api/routes/webhook.py
from fastapi import APIRouter, BackgroundTasks, Depends
from src.models.study import StableStudyWebhook
from src.worker.tasks import process_study

router = APIRouter()

@router.post("/orthanc/stable-study", status_code=202)
async def handle_stable_study(
    payload: StableStudyWebhook,
    background_tasks: BackgroundTasks,
) -> dict:
    # Queue the processing task
    task = process_study.delay(payload.study_uid, payload.model_dump())
    return {"jobId": task.id, "status": "queued"}
```

### AI Plugin Interface

```python
# src/processing/plugins/base.py
from abc import ABC, abstractmethod
from pydantic import BaseModel

class ProcessingResult(BaseModel):
    plugin: str
    status: str  # "positive" | "negative" | "error"
    confidence: float | None = None
    findings: list[str] = []
    message: str | None = None

class AIPlugin(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    @abstractmethod
    def supported_modalities(self) -> list[str]: ...

    @abstractmethod
    async def process(
        self,
        study_uid: str,
        orthanc_client: "OrthancClient",
    ) -> ProcessingResult: ...
```

### Celery Task Pattern

```python
# src/worker/tasks.py
from src.worker.celery_app import celery_app
from src.processing.pipeline import ProcessingPipeline

@celery_app.task(bind=True, max_retries=3)
def process_study(self, study_uid: str, webhook_data: dict):
    try:
        pipeline = ProcessingPipeline()
        results = pipeline.run(study_uid, webhook_data)
        # Send notifications
        return results
    except Exception as exc:
        self.retry(exc=exc, countdown=60)
```

### Configuration Pattern

```python
# src/core/config.py
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Orthanc
    orthanc_url: str = "http://localhost:8042"

    # Redis
    redis_url: str = "redis://localhost:6379"

    # Database
    database_url: str = "postgresql+asyncpg://..."

    # Firebase
    firebase_credentials_path: str | None = None
    firebase_project_id: str | None = None

    # Logging
    log_level: str = "INFO"

    class Config:
        env_file = ".env"

settings = Settings()
```

## API CONTRACTS

### Webhook Payload (from Orthanc)

```python
class StableStudyWebhook(BaseModel):
    study_uid: str = Field(alias="studyUid")
    orthanc_id: str = Field(alias="orthancId")
    modality: str
    description: str | None = None
    study_date: str | None = Field(alias="studyDate")
    timestamp: datetime
    series_count: int = Field(alias="seriesCount")
```

### Processing Status Response

```python
class ProcessingStatus(BaseModel):
    study_uid: str
    status: Literal["queued", "processing", "completed", "failed"]
    queued_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    results: list[ProcessingResult] = []
    error: str | None = None
```

## INTEGRATION WITH STROKEAPP

### Orthanc Lua Script Update

The Orthanc instance in StrokeApp needs `notify_study.lua` updated:

```lua
-- Change webhook URL to point to StrokeProcessor
local webhook_url = os.getenv("STUDY_WEBHOOK_URL") or
  "http://stroke-processor:8000/api/v1/webhooks/orthanc/stable-study"
```

### Notification Payload to Firebase

```python
# Sent to Firebase for FCM push
{
    "studyUid": "1.2.3.4.5",
    "type": "study_processed",
    "modality": "CT",
    "description": "CTA HEAD",
    "processingResults": {
        "lvo_detector": {
            "status": "positive",
            "confidence": 0.92,
            "findings": ["M1 occlusion detected"]
        }
    },
    "timestamp": "2026-01-25T12:00:00Z"
}
```

## TESTING GUIDELINES

### Unit Test Pattern

```python
# tests/unit/test_webhook.py
import pytest
from fastapi.testclient import TestClient
from src.api.main import app

client = TestClient(app)

def test_webhook_accepts_valid_payload():
    response = client.post(
        "/api/v1/webhooks/orthanc/stable-study",
        json={
            "studyUid": "1.2.3",
            "orthancId": "abc",
            "modality": "CT",
            "timestamp": "2026-01-25T12:00:00Z",
            "seriesCount": 1,
        },
    )
    assert response.status_code == 202
    assert "jobId" in response.json()
```

### Integration Test Pattern

```python
# tests/integration/test_pipeline.py
import pytest
from src.processing.pipeline import ProcessingPipeline

@pytest.mark.asyncio
async def test_pipeline_processes_study():
    pipeline = ProcessingPipeline()
    # Use test fixtures, mock Orthanc client
    ...
```

## SECURITY CHECKLIST

- [ ] No PHI in log messages
- [ ] Study UIDs only in notifications (no patient names)
- [ ] API key validation for webhook endpoints
- [ ] TLS enabled in production
- [ ] Database credentials in environment variables
- [ ] Firebase credentials in secure location
- [ ] Audit logging for all processing events

## COMMON TASKS

### Adding a New AI Plugin

1. Create `src/processing/plugins/my_plugin.py`
2. Implement `AIPlugin` interface
3. Register in `src/processing/plugins/registry.py`
4. Add tests in `tests/unit/test_my_plugin.py`

### Adding a New API Endpoint

1. Create route in `src/api/routes/`
2. Add router to `src/api/main.py`
3. Add Pydantic models if needed
4. Add tests

### Adding a Database Model

1. Create model in `src/models/`
2. Create migration: `alembic revision --autogenerate -m "add model"`
3. Apply: `alembic upgrade head`
