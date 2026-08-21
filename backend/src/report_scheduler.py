import argparse
import os
import time
from datetime import datetime

import schedule
from dotenv import load_dotenv

from reporting import generate_and_send_report


load_dotenv()


def run_report(send_email=True):
    try:
        report_path = generate_and_send_report(send_email=send_email)
        action = "genere et envoye" if send_email else "genere"
        print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] Rapport {action} : {report_path}")
    except Exception as error:
        print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] Erreur : {error}")


def run_monthly_report():
    configured_day = int(os.getenv("REPORT_MONTH_DAY", "1"))
    if datetime.now().day == configured_day:
        run_report()


def configure_schedule():
    frequency = os.getenv("REPORT_FREQUENCY", "weekly").lower()
    report_time = os.getenv("REPORT_TIME", "08:00")

    if frequency == "weekly":
        weekday = os.getenv("REPORT_WEEKDAY", "monday").lower()
        days = {
            "monday": schedule.every().monday,
            "tuesday": schedule.every().tuesday,
            "wednesday": schedule.every().wednesday,
            "thursday": schedule.every().thursday,
            "friday": schedule.every().friday,
            "saturday": schedule.every().saturday,
            "sunday": schedule.every().sunday,
        }
        if weekday not in days:
            raise ValueError("REPORT_WEEKDAY doit etre un jour anglais valide.")
        days[weekday].at(report_time).do(run_report)
        description = f"chaque {weekday} a {report_time}"
    elif frequency == "monthly":
        schedule.every().day.at(report_time).do(run_monthly_report)
        month_day = int(os.getenv("REPORT_MONTH_DAY", "1"))
        description = f"le jour {month_day} de chaque mois a {report_time}"
    else:
        raise ValueError("REPORT_FREQUENCY doit valoir weekly ou monthly.")

    print(f"Planificateur actif : rapport {description}.")


def main():
    parser = argparse.ArgumentParser(
        description="Genere et envoie les rapports Excel programmes."
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Execute le rapport immediatement puis termine.",
    )
    parser.add_argument(
        "--no-email",
        action="store_true",
        help="Genere le rapport sans envoyer d'email.",
    )
    args = parser.parse_args()

    if args.once:
        run_report(send_email=not args.no_email)
        return

    configure_schedule()
    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    main()
