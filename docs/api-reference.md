# API Reference

Base path: `/api/v1`

## Core Endpoints

- `GET /health`
- `GET /metrics`

## Incident Endpoints

- `POST /incidents`
- `GET /incidents`
- `GET /incidents/{incident_id}`
- `POST /incidents/{incident_id}/investigate`
- `PATCH /incidents/{incident_id}`

## Investigation Endpoints

- `GET /investigations/{investigation_id}`
- `GET /investigations/{investigation_id}/trace`
- `GET /incidents/{incident_id}/investigations`

## Knowledge Endpoints

- `POST /knowledge/resolutions`
- `GET /knowledge/similar?error=...`
- `GET /knowledge/patterns`

## WebSocket

- `ws://localhost:8000/ws/investigations/{investigation_id}`
