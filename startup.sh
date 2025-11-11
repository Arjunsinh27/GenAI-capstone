#!/bin/bash
# Startup script for Azure App Service

echo "Starting Manufacturing IoT Chat API..."
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 2