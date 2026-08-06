# Agent IA pour Excel

Mini-projet Python qui permet de poser des questions sur un fichier Excel a travers une interface web simple.

L'application utilise le Tool Calling natif de GroqCloud : le modele choisit directement une ou plusieurs fonctions Python, le projet execute ces fonctions, puis le modele reformule le resultat en reponse naturelle.

## Fonctionnalites

- Interface web avec Streamlit
- Upload obligatoire d'un fichier Excel depuis l'interface
- Import simultane d'un nombre quelconque de fichiers Excel
- Fichiers importes automatiquement dans `imports/` et recharges au demarrage
- Detection des doublons par contenu et gestion des noms identiques
- Zone de saisie pour poser une question
- Reponse en langage naturel
- Historique des echanges sauvegarde en JSON
- Details techniques optionnels : outil utilise et donnees brutes
- Choix des graphiques par le LLM avec l'outil `generate_chart`
- Alerte automatique si la baisse mensuelle du CA depasse le seuil configure
- Simulateur what-if du CA selon les variations du prix et de la quantite vendue
- Annotations persistantes sur une reponse, une donnee ou un graphique
- Partage d'une session par un lien temporaire en lecture seule
- Detection multi-fichiers des clients a risque avec explication naturelle par Groq
- Gestion des questions mal comprises avec propositions de reformulation
- Gestion des questions combinees avec plusieurs outils si necessaire
- Sessions organisees par fichier Excel, du plus recent au plus ancien
- Selection d'une session sauvegardee depuis la barre laterale
- Nom de session base sur la premiere question posee
- Sessions vides non sauvegardees ni affichees
- Memoire contextuelle avec les 5 derniers echanges envoyes au LLM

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
- `simuler_ca` : projette le CA apres une variation du prix et de la quantite vendue
- `clients_a_risque` : compare les deux mois les plus recents, calcule un score transparent et explique les causes du risque

Pour l'analyse des risques, selectionnez un ou plusieurs fichiers compatibles
dans le panneau `Clients a risque`. Python calcule les indicateurs et le score ;
Groq utilise ensuite uniquement ces resultats pour rediger l'explication.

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
APP_BASE_URL=http://localhost:8501
```

`GROQ_API_KEY` est obligatoire, car le projet utilise GroqCloud par defaut.

`APP_BASE_URL` doit contenir l'adresse publique de l'application apres son
deploiement afin que les liens partages soient accessibles aux destinataires.

## Execution

Lancer l'interface Streamlit :

```powershell
python -m streamlit run src\ui.py
```

Puis ouvrir :

```text
http://localhost:8501
```

Dans la barre laterale, l'utilisateur doit importer son propre fichier Excel avant de poser une question. Apres l'import, les sessions sauvegardees de ce fichier sont affichees et peuvent etre selectionnees.

Les fichiers selectionnes sont automatiquement copies dans `imports/`, sans
bouton de confirmation. Au prochain demarrage,
ils apparaissent automatiquement dans la liste `Fichier a analyser`. Un fichier
dont le contenu est deja present n'est pas copie une deuxieme fois. Si deux
fichiers differents portent le meme nom, un suffixe unique est ajoute au second.

## Memoire persistante

Les conversations sont sauvegardees dans :

```text
memory/conversation_history.json
```

La memoire est organisee par fichier Excel :

```json
{
  "files": {
    "ventes.xlsx": {
      "sessions": [
        {
          "session_id": "...",
          "file_name": "ventes.xlsx",
          "created_at": "2026-07-25 10:30:00",
          "updated_at": "2026-07-25 10:35:00",
          "exchanges": [
            {
              "question": "Qui est le meilleur client ?",
              "outil": "meilleurs_clients",
              "donnees_brutes": [],
              "reponse": "Le meilleur client est Client A."
            }
          ]
        }
      ]
    }
  }
}
```

Pour chaque fichier, les sessions sont triees du plus recent au plus ancien. Les sessions vides ne sont pas sauvegardees. Le nom affiche d'une session correspond a sa premiere question. Les 5 derniers echanges de la session courante sont envoyes au LLM comme contexte recent.
## Tests

Lancer les tests unitaires :

```powershell
python -m pytest tests -q
```

Les tests valident les fonctions principales de `src/tools.py` sur un petit jeu de donnees Excel cree en memoire.

## Rapports programmes

Configurer dans `.env` le fichier permanent a analyser, la frequence et les
parametres SMTP en suivant `.env.example`.

Tester la generation sans envoyer d'email :

```powershell
python src\report_scheduler.py --once --no-email
```

Tester la generation et l'envoi :

```powershell
python src\report_scheduler.py --once
```

Demarrer le planificateur continu :

```powershell
python src\report_scheduler.py
```

En mode `weekly`, le jour est defini par `REPORT_WEEKDAY`. En mode `monthly`,
le jour du mois est defini par `REPORT_MONTH_DAY`. Le processus Python doit
rester ouvert. Pour une execution independante, lancer la commande `--once`
avec le Planificateur de taches Windows ou cron.

## Structure du projet

```text
agent_excel_project/
|-- imports/
Ã¢â€â€š   Ã¢â€â€Ã¢â€â‚¬Ã¢â€â‚¬ ventes.xlsx
Ã¢â€Å“Ã¢â€â‚¬Ã¢â€â‚¬ src/
Ã¢â€â€š   Ã¢â€Å“Ã¢â€â‚¬Ã¢â€â‚¬ agent.py
Ã¢â€â€š   Ã¢â€Å“Ã¢â€â‚¬Ã¢â€â‚¬ main.py
Ã¢â€â€š   Ã¢â€Å“Ã¢â€â‚¬Ã¢â€â‚¬ tools.py
Ã¢â€â€š   Ã¢â€â€Ã¢â€â‚¬Ã¢â€â‚¬ ui.py
Ã¢â€Å“Ã¢â€â‚¬Ã¢â€â‚¬ tests/
Ã¢â€â€š   Ã¢â€â€Ã¢â€â‚¬Ã¢â€â‚¬ test_tools.py
Ã¢â€Å“Ã¢â€â‚¬Ã¢â€â‚¬ requirements.txt
Ã¢â€Å“Ã¢â€â‚¬Ã¢â€â‚¬ .env.example
Ã¢â€â€Ã¢â€â‚¬Ã¢â€â‚¬ README.md
```

## Role des fichiers

- `src/ui.py` : interface utilisateur Streamlit avec upload Excel obligatoire
- `src/agent.py` : logique principale de l'agent avec Tool Calling natif
- `src/tools.py` : fonctions Python appelees par le modele pour analyser le fichier Excel
- `tests/test_tools.py` : tests unitaires des outils Excel
- `src/main.py` : version terminal optionnelle
- `imports/` : fichiers Excel ajoutes depuis l'interface

## Exemples de questions

```text
Quel est le chiffre d'affaires total ?
Qui est le meilleur client ?
Quels sont les produits les moins vendus ?
Quels sont les clients inactifs ?
Affiche les meilleures ventes individuelles.
Analyse les ventes entre 2026-01-01 et 2026-02-28.
Compare janvier 2026 et fevrier 2026.
Quels clients sont a risque et pourquoi ?
```

## Remarque

Si une erreur GroqCloud apparait, verifier :

- que la cle `GROQ_API_KEY` existe dans `.env`
- que la connexion internet fonctionne
- que le modele indique dans `MODEL_NAME` est disponible sur GroqCloud
