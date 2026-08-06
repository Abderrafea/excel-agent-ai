from pathlib import Path


def main():
    print("=" * 60)
    print("        Agent IA pour Excel")
    print("=" * 60)

    imports_dir = Path(__file__).resolve().parent.parent / "imports"
    excel_files = sorted(
        [*imports_dir.glob("*.xlsx"), *imports_dir.glob("*.xls")],
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )

    if not excel_files:
        print("Aucun fichier Excel dans le dossier imports.")
        print("Importez d'abord un fichier depuis l'interface Streamlit.")
        return

    excel_file = excel_files[0]

    try:
        from agent import ExcelAgent

        agent = ExcelAgent(excel_file)
    except ModuleNotFoundError as e:
        print(f"Dependance manquante : {e.name}")
        print("Installez les dependances avec : pip install -r requirements.txt")
        return
    except Exception as e:
        print(f"Erreur pendant le chargement du fichier Excel :\n{e}")
        return

    print("\nFichier Excel charge avec succes.")
    print("Posez-moi une question sur vos donnees Excel.")
    print("Tapez 'quitter' pour fermer le programme.\n")

    while True:
        question = input("Vous : ").strip()

        if question.lower() in ["exit", "quit", "q", "quitter", "sortir"]:
            print("\nAu revoir !")
            break

        if question == "":
            print("Veuillez saisir une question.\n")
            continue

        try:
            response = agent.ask(question)
            print(f"\nAgent : {response}\n")

        except Exception as e:
            print(f"\nErreur : {e}\n")


if __name__ == "__main__":
    main()
