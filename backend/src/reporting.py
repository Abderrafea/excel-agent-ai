import html
import os
import smtplib
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from dotenv import load_dotenv

from tools import ExcelTools


load_dotenv()


BACKEND_DIR = Path(__file__).resolve().parent.parent


def format_amount(value):
    return f"{value:,.2f} DH".replace(",", " ")


def build_table(rows, columns):
    if not rows:
        return "<p>Aucune donnee disponible.</p>"

    header = "".join(f"<th>{html.escape(label)}</th>" for _, label in columns)
    body = []
    for row in rows:
        cells = "".join(
            f"<td>{html.escape(str(row.get(key, '')))}</td>"
            for key, _ in columns
        )
        body.append(f"<tr>{cells}</tr>")

    return (
        "<table><thead><tr>"
        f"{header}"
        "</tr></thead><tbody>"
        f"{''.join(body)}"
        "</tbody></table>"
    )


def build_report_html(excel_file):
    tools = ExcelTools(excel_file)
    total = tools.chiffre_affaires_total()
    clients = tools.meilleurs_clients()
    monthly = tools.evolution_mensuelle()
    sales = tools.top_ventes()

    if isinstance(total, str):
        raise ValueError(total)

    clients_table = build_table(
        clients[:5] if isinstance(clients, list) else [],
        [
            ("client", "Client"),
            ("chiffre_affaires", "Chiffre d'affaires"),
        ],
    )
    monthly_table = build_table(
        monthly if isinstance(monthly, list) else [],
        [
            ("mois", "Mois"),
            ("chiffre_affaires", "Chiffre d'affaires"),
        ],
    )
    sales_table = build_table(
        sales if isinstance(sales, list) else [],
        [
            ("date", "Date"),
            ("client", "Client"),
            ("produit", "Produit"),
            ("chiffre_affaires", "Chiffre d'affaires"),
        ],
    )

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    return f"""<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <title>Rapport des ventes</title>
  <style>
    body {{ font-family: Arial, sans-serif; color: #202124; margin: 32px; }}
    h1, h2 {{ color: #174a7e; }}
    .metric {{ font-size: 28px; font-weight: bold; margin: 16px 0 28px; }}
    table {{ border-collapse: collapse; width: 100%; margin-bottom: 28px; }}
    th, td {{ border: 1px solid #d9dee5; padding: 9px; text-align: left; }}
    th {{ background: #eef4fa; }}
    .footer {{ color: #68717d; font-size: 12px; }}
  </style>
</head>
<body>
  <h1>Rapport des ventes</h1>
  <p>Rapport genere automatiquement le {generated_at}.</p>
  <h2>Chiffre d'affaires total</h2>
  <div class="metric">{format_amount(total)}</div>
  <h2>Meilleurs clients</h2>
  {clients_table}
  <h2>Evolution mensuelle</h2>
  {monthly_table}
  <h2>Meilleures ventes individuelles</h2>
  {sales_table}
  <p class="footer">Rapport automatique de l'Agent IA pour Excel.</p>
</body>
</html>"""


def generate_report(excel_file, output_dir="reports"):
    report_dir = Path(output_dir)
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / f"rapport_ventes_{datetime.now():%Y%m%d_%H%M%S}.html"
    report_path.write_text(build_report_html(excel_file), encoding="utf-8")
    return report_path


def send_report_email(report_path):
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "465"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    email_from = os.getenv("EMAIL_FROM", smtp_user)
    recipients = [
        address.strip()
        for address in os.getenv("EMAIL_TO", "").split(",")
        if address.strip()
    ]

    missing = [
        name
        for name, value in {
            "SMTP_HOST": smtp_host,
            "SMTP_USER": smtp_user,
            "SMTP_PASSWORD": smtp_password,
            "EMAIL_FROM": email_from,
            "EMAIL_TO": recipients,
        }.items()
        if not value
    ]
    if missing:
        raise ValueError(
            "Configuration email manquante : " + ", ".join(missing)
        )

    message = EmailMessage()
    message["Subject"] = os.getenv(
        "REPORT_EMAIL_SUBJECT",
        "Rapport automatique des ventes",
    )
    message["From"] = email_from
    message["To"] = ", ".join(recipients)
    message.set_content(
        "Le rapport automatique des ventes est disponible en piece jointe."
    )
    report_content = Path(report_path).read_text(encoding="utf-8")
    message.add_alternative(report_content, subtype="html")
    message.add_attachment(
        report_content.encode("utf-8"),
        maintype="text",
        subtype="html",
        filename=Path(report_path).name,
    )

    use_ssl = os.getenv("SMTP_USE_SSL", "true").lower() == "true"
    if use_ssl:
        with smtplib.SMTP_SSL(smtp_host, smtp_port) as server:
            server.login(smtp_user, smtp_password)
            server.send_message(message)
    else:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(message)


def generate_and_send_report(send_email=True):
    excel_file = os.getenv("REPORT_EXCEL_FILE")
    if not excel_file:
        raise ValueError("REPORT_EXCEL_FILE est manquant dans le fichier .env.")

    path = Path(excel_file)
    if not path.is_absolute():
        path = BACKEND_DIR / path
    if not path.exists():
        raise FileNotFoundError(f"Fichier Excel introuvable : {path}")

    report_path = generate_report(path, BACKEND_DIR / "reports")
    if send_email:
        send_report_email(report_path)
    return report_path
