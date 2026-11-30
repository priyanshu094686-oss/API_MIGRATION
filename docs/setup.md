# Setup Guide

## Backend (Python 3.11+)
```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
# source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```
API docs available at `http://localhost:8000/docs`.

## Frontend (Node.js 18+)
```bash
cd frontend
npm install
copy .env.example .env
npm run dev
```
Frontend available at `http://localhost:5173`.

## Docker Compose
```bash
docker-compose up --build
```
