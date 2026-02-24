# BF Repository Preview

Dieses Repository besteht aus:
- `backend/`: FastAPI-Anwendung (MongoDB-basiert)
- `frontend/`: React-App mit CRACO

## Lokales Preview starten

### 1) Backend
```bash
python3 -m pip install -r backend/requirements.txt
python3 -m uvicorn backend.server:app --host 0.0.0.0 --port 8001
```

### 2) Frontend
In einem zweiten Terminal:
```bash
cd frontend
npm install
REACT_APP_BACKEND_URL=http://localhost:8001 npm start
```

Frontend läuft dann standardmäßig unter:
- http://localhost:3000

## Benötigte Umgebungsvariablen (optional/typisch)
- `MONGO_URL` (Default: `mongodb://localhost:27017`)
- `DB_NAME` (Default: `test_database`)
- `JWT_SECRET_KEY`
- `BACKEND_URL` (Default: `http://localhost:8001`)
- `REACT_APP_BACKEND_URL` (für das Frontend)

