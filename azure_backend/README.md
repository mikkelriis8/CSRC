# Azure Functions Backend — Campus Smart Room Control

## 1. Overview

This component provides the Azure cloud backend for the **Campus Smart Room Control (CSRC)** IoT project.

It receives IoT data from the Cloud Uploader, validates incoming messages, and stores them in **Azure Table Storage**.

It also provides HTTP APIs for reading the latest room state and historical events.

The current implementation focuses on **Room 111**.

## 2. Architecture

**MQTT Broker → Cloud Uploader → Azure Functions → Azure Table Storage**

The Dashboard can retrieve stored data through the Azure Functions read APIs.

## 3. Azure Table Storage

The backend uses two tables:

| Table | Purpose |
|---|---|
| `RoomEvents` | Stores historical IoT events |
| `RoomState` | Stores the latest known state for each source |

The backend accesses Azure Table Storage using `DefaultAzureCredential` and the `TABLE_SERVICE_URL` environment variable.

## 4. HTTP API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Basic service health |
| GET | `/api/storage-health` | Storage connectivity check |
| POST | `/api/ingest` | Validate and store incoming IoT messages |
| GET | `/api/rooms/111/state` | Retrieve the latest stored states |
| GET | `/api/rooms/111/history` | Retrieve the latest 20 historical events |
| POST | `/api/test-ingest` | Validate a test message without storing it |

All endpoints except `/api/health` require Azure Functions authentication.

The `/api/test-ingest` endpoint is for testing only. The Cloud Uploader must use `/api/ingest` for actual storage.

## 5. Local Setup

**Requirements:** Python, Azure Functions Core Tools v4, the required Python packages, and access to the Azure Storage account.

1. Create a Python virtual environment and install the packages from `requirements.txt`.
2. Copy `local.settings.example.json` to `local.settings.json`.
3. Configure `TABLE_SERVICE_URL` with the correct Azure Table Storage endpoint.
4. Authenticate with Azure using an identity authorized to access the storage tables.
5. Ensure that the `RoomEvents` and `RoomState` tables exist.
6. Start Azurite if using `UseDevelopmentStorage=true` for the Functions host.
7. Run `func start` to start the local Azure Functions host.

Local authentication can use Azure CLI credentials or another identity supported by `DefaultAzureCredential`.

## 6. Azure Deployment

The backend is deployed as an **Azure Function App**.

The deployed application uses a managed identity to access Azure Table Storage. The identity requires appropriate Azure RBAC permissions.

The Function App must have `TABLE_SERVICE_URL` configured in its application settings.

Example deployment command:

`func azure functionapp publish <FUNCTION_APP_NAME>`

Deploying replaces the Function App's application code. Verify the target before publishing.

## 7. Security

Function Keys must not be committed to GitHub.

Keep `local.settings.json`, Python virtual environments, and local development storage files outside version control.

Share the required Function Keys privately with authorized team members.

## 8. Integration with Other Components

**Cloud Uploader:** Sends validated IoT messages to `POST /api/ingest`.

**Local Dashboard:** Displays live room states from MQTT.

**Azure Historical Dashboard:** Retrieves the latest 20 historical events through `GET /api/rooms/111/history`.

The current historical API is limited to Room 111. Multi-room history and advanced analytics are outside the current implementation scope.