# Agent IA pour Excel

Mini-projet Python qui permet de poser des questions sur un fichier Excel a travers une interface web simple.

L'application utilise le Tool Calling natif de GroqCloud : le modele choisit directement une ou plusieurs fonctions Python, le projet execute ces fonctions, puis le modele reformule le resultat en reponse naturelle.

## Fonctionnalites

- Interface web avec Streamlit
- Upload obligatoire d'un fichier Excel depuis l'interface
- Zone de saisie pour poser une question
- Reponse en langage naturel
- Historique des echanges
- Details techniques optionnels : outil utilise et donnees brutes
- Gestion des questions mal comprises avec propositions de reformulation
- Gestion des questions combinees avec plusieurs outils si necessaire

## Fonctionnement

```text
Import du fichier Excel
        -> Question utilisateur
        -> GroqCloud choisit une ou plusieurs fonctions avec Tool Calling
        -> Python execute les fonctions sur le fichier Excel importe
        -> Les resultats sont renvoyes a GroqCloud
        -> Streamlit affiche la reponse naturelle
```

## Outils disponibles

L'agent peut appeler ces fonctions Python :

- `informations_generales` : affiche les lignes, colonnes, noms des colonnes et types de donnees
- `statistiques` : retourne les statistiques descriptives
- `chiffre_affaires_total` : calcule le chiffre d'affaires total
- `meilleurs_clients` : classe les clients par chiffre d'affaires
- `evolution_mensuelle` : calcule l'evolution mensuelle des ventes
- `produits_moins_vendus` : trouve les produits avec les ventes les plus faibles
- `clients_inactifs` : detecte les clients avec les achats les plus anciens
- `top_ventes` : affiche les meilleures ventes individuelles
- `ventes_par_periode` : analyse les ventes entre deux dates
- `comparaison_mois` : compare deux mois entre eux

## Installation

Installer les dependances :

```powershell
pip install -r requirements.txt
```

Ou avec l'environnement virtuel du projet :

```powershell
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Configuration

Creer un fichier `.env` a la racine du projet avec :

```env
GROQ_API_KEY=ta_cle_api_groq
MODEL_NAME=meta-llama/llama-4-scout-17b-16e-instruct
```

`GROQ_API_KEY` est obligatoire, car le projet utilise GroqCloud par defaut.

## Execution

Lancer l'interface Streamlit :

```powershell
python -m streamlit run src\ui.py
```

Puis ouvrir :

```text
http://localhost:8501
```

Dans la barre laterale, l'utilisateur doit importer son propre fichier Excel avant de poser une question.

## Tests

Lancer les tests unitaires :

```powershell
python -m pytest tests -q
```

Les tests valident les fonctions principales de `src/tools.py` sur un petit jeu de donnees Excel cree en memoire.

## Structure du projet

```text
agent_excel_project/
├── data/
│   └── ventes.xlsx
├── src/
│   ├── agent.py
│   ├── main.py
│   ├── tools.py
│   └── ui.py
├── tests/
│   └── test_tools.py
├── requirements.txt
├── .env.example
└── README.md
```

## Role des fichiers

- `src/ui.py` : interface utilisateur Streamlit avec upload Excel obligatoire
- `src/agent.py` : logique principale de l'agent avec Tool Calling natif
- `src/tools.py` : fonctions Python appelees par le modele pour analyser le fichier Excel
- `tests/test_tools.py` : tests unitaires des outils Excel
- `src/main.py` : version terminal optionnelle
- `data/ventes.xlsx` : fichier d'exemple pour les tests manuels

## Exemples de questions

```text
Quel est le chiffre d'affaires total ?
Qui est le meilleur client ?
Quels sont les produits les moins vendus ?
Quels sont les clients inactifs ?
Affiche les meilleures ventes individuelles.
Analyse les ventes entre 2026-01-01 et 2026-02-28.
Compare janvier 2026 et fevrier 2026.
```

## Remarque

Si une erreur GroqCloud apparait, verifier :

- que la cle `GROQ_API_KEY` existe dans `.env`
- que la connexion internet fonctionne
- que le modele indique dans `MODEL_NAME` est disponible sur GroqCloud
