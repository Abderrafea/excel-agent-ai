# Backend Agent Excel

Backend Python autonome contenant FastAPI, l'agent Groq, les outils Excel, la
persistance PostgreSQL et les tests.

## Installation

Depuis la racine du projet :

```powershell
.\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

## API FastAPI

```powershell
.\venv\Scripts\python.exe -m uvicorn api.main:app --app-dir backend\src --reload --port 8000
```

Documentation : `http://localhost:8000/docs`.

## Tests

```powershell
.\venv\Scripts\python.exe -m pytest backend\tests -q
```

Les fichiers Excel sont conserves dans `backend/imports/` et les rapports
programmes dans `backend/reports/`.
