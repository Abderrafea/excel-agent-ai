from pathlib import Path


def main():
    print("=" * 60)
    print("        Agent IA pour Excel")
    print("=" * 60)

    excel_file = Path(__file__).resolve().parent.parent / "data" / "ventes.xlsx"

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
