# Agent Excel

Application d'analyse commerciale composee de deux projets independants :

- `frontend/` : interface Angular avec modes clair et sombre ;
- `backend/` : API FastAPI, agent Groq et outils d'analyse Excel.

PostgreSQL conserve les conversations, alertes, annotations et rapports.

## Architecture

```text
Navigateur
    -> frontend/ (Angular + Nginx, port 4200)
    -> /api/v1
    -> backend/ (FastAPI, port 8000)
    -> PostgreSQL (port Windows 5433)
    -> GroqCloud
```

Nginx sert Angular et transmet automatiquement les requetes `/api` au backend.
Le frontend ne contient aucune logique Python et le backend ne contient aucun
fichier Angular.

## Structure

```text
agent_excel_project/
|-- backend/
|   |-- src/
|   |   |-- api/
|   |   |-- agent.py
|   |   |-- tools.py
|   |   `-- database.py
|   |-- tests/
|   |-- imports/
|   |-- reports/
|   |-- Dockerfile
|   |-- requirements.txt
|   `-- README.md
|-- frontend/
|   |-- src/
|   |-- Dockerfile
|   |-- nginx.conf
|   |-- proxy.conf.json
|   |-- package.json
|   `-- README.md
|-- compose.yaml
|-- .env
|-- .env.example
`-- README.md
```

## Demarrage avec Docker

Configurer `GROQ_API_KEY` dans `.env`, puis lancer depuis la racine :

```powershell
docker compose up -d --build
```

Adresses disponibles :

```text
Application Angular  http://localhost:4200
API FastAPI          http://localhost:8000
Documentation API   http://localhost:8000/docs
PostgreSQL           localhost:5433
```

Arreter les services sans supprimer les donnees PostgreSQL :

```powershell
docker compose down
```

## Developpement local

Installer les dependances Python :

```powershell
.\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Demarrer PostgreSQL et FastAPI :

```powershell
docker compose up -d postgres
.\venv\Scripts\python.exe -m uvicorn api.main:app --app-dir backend\src --reload --port 8000
```

Dans un deuxieme terminal, demarrer Angular :

```powershell
cd frontend
npm install
npm start
```

Le proxy Angular transmet `/api` vers `http://127.0.0.1:8000`.

## Fonctionnalites

- Import de plusieurs fichiers Excel et detection des doublons par contenu.
- Bibliotheque persistante dans `backend/imports/`.
- Questions en langage naturel avec Tool Calling natif de Groq.
- Memoire contextuelle et sessions classees par fichier Excel.
- Graphiques en barres, lignes, camembert et histogramme.
- Comparaison de fichiers et simulation what-if.
- Detection et explication des clients a risque.
- Alertes sur la baisse mensuelle du chiffre d'affaires.
- Annotations persistantes.
- Rapports temporaires consultables sur `/shared/{report_id}`.
- Interface Angular responsive avec themes clair et sombre.

## Analyser un classeur multi-feuilles

1. Dans **Fichiers**, importez le classeur et sélectionnez-le. Dans **Colonnes et feuilles**, choisissez la feuille de ventes, vérifiez les colonnes proposées puis enregistrez. Pour joindre une feuille Clients ou Produits, indiquez la clé des ventes, la clé de la feuille liée et la colonne à afficher. Les clés en double dans une feuille liée doivent être résolues avant l’enregistrement.
2. **Analyser avec l’IA** envoie uniquement les noms des feuilles et des colonnes à Groq pour proposer une correspondance. Vérifiez la proposition avant de l’enregistrer. Les correspondances locales et la saisie manuelle fonctionnent sans clé Groq.
3. **Qualité des données** indique les valeurs manquantes ou invalides, les doublons, les montants atypiques et les références non trouvées. Les calculs écartent les valeurs invalides dont ils dépendent. Les doublons et les montants atypiques restent inclus.
4. Dans **Diagnostic**, comparez deux mois et ouvrez les sources d’une contribution du graphique ou du tableau. Les sources sont également disponibles pour les montants de la vue d’ensemble et les questions sur les ventes dans le chat.
5. Dans **Prévisions**, comparez la dernière valeur observée avec le lissage exponentiel. Le modèle est choisi selon la MAE sur des mois passés. La série doit contenir au moins douze mois consécutifs. Le modèle saisonnier est évalué à partir de 32 mois afin de disposer d’au moins 24 mois d’entraînement à chaque étape. Un intervalle empirique par horizon est affiché dès que dix erreurs de validation sont disponibles pour cet horizon.

Le test `backend/tests/test_advanced_workbook_api.py` génère un classeur de démonstration et vérifie le parcours de l’import à la prévision.

## Routes principales

```text
GET    /api/v1/health
GET    /api/v1/files
POST   /api/v1/files
DELETE /api/v1/files/{file_name}
GET    /api/v1/files/{file_name}/structure
POST   /api/v1/files/{file_name}/suggest-mapping
PUT    /api/v1/files/{file_name}/mapping
GET    /api/v1/files/{file_name}/quality
GET    /api/v1/files/{file_name}/sessions
GET    /api/v1/sessions/{session_id}
POST   /api/v1/questions
GET    /api/v1/analysis/overview
POST   /api/v1/analysis/sources
POST   /api/v1/analysis/diagnosis
POST   /api/v1/analysis/forecast
POST   /api/v1/analysis/comparison
POST   /api/v1/analysis/simulation
POST   /api/v1/analysis/risks
GET    /api/v1/alerts
POST   /api/v1/alerts
DELETE /api/v1/alerts/{alert_id}
POST   /api/v1/alerts/evaluate
GET    /api/v1/annotations
POST   /api/v1/annotations
DELETE /api/v1/annotations/{annotation_id}
GET    /api/v1/reports
POST   /api/v1/reports
GET    /api/v1/reports/{report_id}
DELETE /api/v1/reports/{report_id}
```

## Tests

Backend :

```powershell
.\venv\Scripts\python.exe -m pytest backend\tests -q
```

Frontend :

```powershell
cd frontend
npm run build
```

## Rapports programmes

Configurer les variables `REPORT_*` et `SMTP_*` dans `.env`. Le chemin
`REPORT_EXCEL_FILE` est relatif a `backend/`, par exemple :

```env
REPORT_EXCEL_FILE=imports/ventes.xlsx
```

Executer une generation sans email :

```powershell
.\venv\Scripts\python.exe backend\src\report_scheduler.py --once --no-email
```

Executer immediatement une generation avec envoi par email :

```powershell
.\venv\Scripts\python.exe backend\src\report_scheduler.py --once
```

Demarrer le planificateur hebdomadaire ou mensuel :

```powershell
.\venv\Scripts\python.exe backend\src\report_scheduler.py
```

Le planificateur est un processus independant de FastAPI et n'est pas lance par
`docker compose up`. Son terminal doit rester ouvert, ou il faut le configurer
comme service/tache planifiee. Plusieurs destinataires peuvent etre indiques
dans `EMAIL_TO`, separes par des virgules.

Les rapports generes sont places dans `backend/reports/`.
