# Frontend Angular Agent Excel

Application Angular autonome connectee a l'API REST FastAPI par le chemin
relatif `/api/v1`.

## Developpement

Demarrer d'abord FastAPI sur le port `8000`, puis lancer :

```powershell
cd frontend
npm install
npm start
```

Le proxy de developpement transmet `/api` vers `http://127.0.0.1:8000`.
L'application est disponible sur `http://localhost:4200`.

## Production

Le `Dockerfile` compile Angular puis sert les fichiers avec Nginx. Nginx
transmet `/api` au service Docker `api` et conserve le fallback Angular pour
les liens `/shared/{report_id}`.

```powershell
docker build -t agent-excel-frontend .
```

La compilation locale reste disponible avec `npm run build`. Les fichiers
generes sont places dans `dist/frontend/`.
