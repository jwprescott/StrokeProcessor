# StrokeProcessor

DICOM processing server for stroke imaging with AI plugin support. Receives DICOM studies from CT/MRI scanners, processes them with configurable AI pipelines, and dispatches notifications to mobile applications.

## Architecture

```
CT Scanner ──C-STORE──> Orthanc PACS
                              │
                    OnStableStudy (webhook)
                              │
                              ▼
                ┌─────────────────────────┐
                │    StrokeProcessor      │
                │─────────────────────────│
                │  • Webhook receiver     │
                │  • Job queue (Celery)   │
                │  • AI plugin system     │
                │  • Notification hub     │
                └─────────────────────────┘
                              │
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
         Firebase         Webhooks        PostgreSQL
          (FCM)        (other apps)     (job tracking)
```

## Features

- **DICOM Integration**: Receives webhooks from Orthanc PACS when studies are ready
- **Async Processing**: Celery-based job queue for scalable processing
- **Plugin Architecture**: Extensible AI plugin system for different analysis types
- **Multi-App Notifications**: Firebase FCM + webhook support for multiple consumers
- **DICOMweb Client**: Fetches images from Orthanc for AI processing
- **Job Tracking**: PostgreSQL-backed status tracking and results storage

## Quick Start

### Prerequisites

- Python 3.11+
- Docker and Docker Compose
- Redis
- PostgreSQL

### Development Setup

```bash
# Clone the repository
git clone git@github.com:jwprescott/StrokeProcessor.git
cd StrokeProcessor

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/macOS
# or: venv\Scripts\activate  # Windows

# Install dependencies
pip install -e ".[dev]"

# Copy environment template
cp .env.example .env
# Edit .env with your configuration

# Run database migrations
alembic upgrade head

# Start the server
uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000
```

### Docker Compose (Recommended)

```bash
# Start all services
cd docker
docker-compose up -d

# View logs
docker-compose logs -f processing-server

# Stop services
docker-compose down
```

## Configuration

Environment variables (set in `.env` or system environment):

| Variable | Description | Default |
|----------|-------------|---------|
| `ORTHANC_URL` | Orthanc PACS URL | `http://localhost:8042` |
| `REDIS_URL` | Redis connection URL | `redis://localhost:6379` |
| `DATABASE_URL` | PostgreSQL connection URL | `postgresql://...` |
| `FIREBASE_CREDENTIALS_PATH` | Path to Firebase service account JSON | - |
| `FIREBASE_PROJECT_ID` | Firebase project ID | - |
| `LOG_LEVEL` | Logging level | `INFO` |

## API Endpoints

### Webhooks

```
POST /api/v1/webhooks/orthanc/stable-study
```

Receives notification from Orthanc when a study becomes stable.

**Request Body:**
```json
{
  "studyUid": "1.2.3.4.5.6789",
  "orthancId": "abc-123-def",
  "modality": "CT",
  "description": "CTA HEAD AND NECK",
  "studyDate": "20260125",
  "timestamp": "2026-01-25T12:00:00Z",
  "seriesCount": 3
}
```

**Response:** `202 Accepted`
```json
{
  "jobId": "uuid",
  "status": "queued"
}
```

### Status

```
GET /api/v1/studies/{studyUid}/status
```

Get processing status for a study.

**Response:**
```json
{
  "studyUid": "1.2.3.4.5.6789",
  "status": "completed",
  "queuedAt": "2026-01-25T12:00:00Z",
  "completedAt": "2026-01-25T12:00:05Z",
  "results": [
    {
      "plugin": "placeholder",
      "status": "processed",
      "message": "Study processed successfully"
    }
  ]
}
```

### Health

```
GET /health
```

Health check endpoint.

## AI Plugins

StrokeProcessor uses a plugin architecture for AI processing. Plugins implement the `AIPlugin` interface:

```python
from src.processing.plugins.base import AIPlugin, ProcessingResult

class MyPlugin(AIPlugin):
    @property
    def name(self) -> str:
        return "my_plugin"

    @property
    def supported_modalities(self) -> list[str]:
        return ["CT", "MR"]

    async def process(self, study_uid: str, orthanc_client) -> ProcessingResult:
        # Fetch images, run inference, return results
        ...
```

### Built-in Plugins

- **placeholder**: Mock plugin for testing (simulates processing delay)
- More plugins coming soon (LVO detection, ICH detection, etc.)

## Integration with StrokeApp

To connect StrokeProcessor with StrokeApp's Orthanc instance:

1. Update Orthanc's `notify_study.lua` to point to StrokeProcessor:

```lua
local webhook_url = os.getenv("STUDY_WEBHOOK_URL") or
  "http://stroke-processor:8000/api/v1/webhooks/orthanc/stable-study"
```

2. Configure Firebase credentials in StrokeProcessor to send notifications

3. StrokeApp will receive push notifications via FCM when processing completes

## Project Structure

```
StrokeProcessor/
├── src/
│   ├── api/                    # FastAPI application
│   │   ├── main.py             # App entry point
│   │   └── routes/             # API endpoints
│   ├── core/                   # Core utilities
│   │   ├── config.py           # Settings
│   │   └── logging.py          # Structured logging
│   ├── services/               # External services
│   │   ├── orthanc_client.py   # DICOMweb client
│   │   └── notification_hub.py # Notification dispatcher
│   ├── processing/             # Processing pipeline
│   │   ├── pipeline.py         # Job orchestrator
│   │   └── plugins/            # AI plugins
│   ├── models/                 # Data models
│   ├── db/                     # Database
│   └── worker/                 # Celery workers
├── tests/                      # Test suite
├── docker/                     # Docker configuration
├── alembic/                    # Database migrations
└── ai_models/                  # AI model files (gitignored)
```

## Development

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test file
pytest tests/unit/test_webhook.py
```

### Code Quality

```bash
# Format and lint
ruff check src tests --fix
ruff format src tests

# Type checking
mypy src
```

### Database Migrations

```bash
# Create new migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

## Security Considerations

- **No PHI in notifications**: Only study UIDs and metadata are transmitted
- **Audit logging**: All processing events are logged
- **Network isolation**: Deploy in same network as Orthanc, not exposed to internet
- **TLS**: Use HTTPS in production
- **Authentication**: API keys for webhook endpoints

## License

MIT License - see LICENSE file for details.

## Related Projects

- [StrokeApp](https://github.com/jwprescott/StrokeApp) - Flutter mobile app for stroke team image viewing
- [Orthanc](https://www.orthanc-server.com/) - Open-source DICOM server
