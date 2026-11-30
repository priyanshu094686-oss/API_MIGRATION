# MigrationIQ — The Self-Healing API Migration Agent

MigrationIQ reads an API changelog and a Python repository, detects deprecated API calls using Python's `ast` module, generates `LibCST` patches, runs `pytest` in a Docker sandbox, self-corrects failures (max 3 attempts), and outputs a diff and migration report.

## Running the Backend & Tests (Windows)

### 1. Setup & Run Backend
```powershell
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```
- Health check: `http://localhost:8000/health`
- API docs: `http://localhost:8000/docs`

### 2. Run Milestone 1 Unit Tests
```powershell
cd backend
venv\Scripts\activate
pytest -v
```

### 3. Run Demo Project Baseline Tests
```powershell
cd backend\demo_project
..\venv\Scripts\pytest.exe -v
```
