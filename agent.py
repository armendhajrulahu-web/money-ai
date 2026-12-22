#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
MONEY AI V5.1 - VERSION CORRIGEE

Recherche automatique d'opportunites :
- Budget : 0 CHF
- Transport et logistique exclus
- Missions independantes prioritaires
- Contrats temporaires en deuxieme position
- Emplois salaries secondaires
- Suppression des doublons
- Rapport automatique GitHub
- Aucune transaction automatique
"""

import datetime as dt
import html
import json
import re
import urllib.request
from pathlib import Path


# ==================================================
# CONFIGURATION
# ==================================================

VERSION = "MONEY AI V5.1"

REPORT = "rapport.md"

MAX_AGE_DAYS = 45
MAX_RESULTS = 25
MAX_EMPLOYMENT = 5

TIMEOUT = 25


# ==================================================
# DOMAINES EXCLUS
# ==================================================

EXCLUDED = (
    "transport",
    "transports",
    "transporteur",
    "logistique",
    "logistics",
    "logistic",
    "chauffeur",
    "camion",
    "poids lourd",
    "disponent",
    "livreur",
    "supply chain",
    "supply-chain",
    "freight",
    "shipping",
    "warehouse",
    "warehousing",
    "fleet",
    "trucking",
    "dispatch",
    "spediteur",
    "spedition",
    "lieferkette",
    "lieferverkehr",
    "güterverkehr",
)


# ==================================================
# LOCALISATIONS AUTORISEES
# ==================================================

REMOTE_LOCATIONS = (
    "worldwide",
    "anywhere",
    "global",
    "europe",
    "switzerland",
    "suisse",
    "remote - worldwide",
)

SWISS_LOCATIONS = (
    "switzerland",
    "suisse",
    "schweiz",
    "lausanne",
    "geneva",
    "genève",
    "zurich",
    "zürich",
    "vaud",
    "basel",
    "bâle",
    "bern",
    "berne",
    "fribourg",
    "neuchâtel",
    "valais",
    "sion",
    "renens",
)


# ==================================================
# COMPETENCES RECHERCHEES
# ==================================================

SKILLS = (
    "freelance",
    "contract",
    "consultant",
    "design",
    "marketing",
    "writing",
    "content",
    "web",
    "software",
    "data",
    "excel",
    "finance",
    "sales",
    "support",
    "administration",
    "assistant",
    "education",
    "automation",
    "artificial intelligence",
    "immobilier",
)


# ==================================================
# NETTOYAGE DU TEXTE
# ==================================================

def clean(value):

    text = str(value or "")

    text = re.sub(
        r"<[^>]+>",
        " ",
        text
    )

    text = html.unescape(text)

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


def md(value):

    text = clean(value)

    return text.replace("|", "\\|")


# ==================================================
# RECUPERATION DES DONNEES
# ==================================================

def get_json(url):

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 MONEY-AI"
        }
    )

    with urllib.request.urlopen(
        request,
        timeout=TIMEOUT
    ) as response:

        return json.load(response)


# ==================================================
# GESTION DES DATES
# ==================================================

def parse_date(value):

    try:

        if isinstance(value, (int, float)):

            return dt.datetime.fromtimestamp(
                value,
                tz=dt.timezone.utc
            )

        text = str(value).replace(
            "Z",
            "+00:00"
        )

        date = dt.datetime.fromisoformat(text)

        if date.tzinfo is None:

            date = date.replace(
                tzinfo=dt.timezone.utc
            )

        return date.astimezone(
            dt.timezone.utc
        )

    except (
        ValueError,
        TypeError,
        OverflowError,
        OSError
    ):

        return None


# ==================================================
# VERIFICATION DES ANNONCES
# ==================================================

def eligible(item):

    title = item["title"].casefold()

    description = item.get(
        "description",
        ""
    ).casefold()

    text = title + " " + description

    if any(
        word in text
        for word in EXCLUDED
    ):

        return False

    if not item["url"].startswith("https://"):

        return False

    date = parse_date(
        item.get("date")
    )

    if date is None:

        return False

    now = dt.datetime.now(
        dt.timezone.utc
    )

    age = (now - date).days

    if age < 0 or age > MAX_AGE_DAYS:

        return False

    location = item["location"].casefold()

    if item["source"] == "Remotive":

        if not any(
            word in location
            for word in REMOTE_LOCATIONS
        ):

            return False

    else:

        swiss = any(
            word in location
            for word in SWISS_LOCATIONS
        )

        remote = (
            item["remote"]
            and any(
                word in location
                for word in REMOTE_LOCATIONS
            )
        )

        if not swiss and not remote:

            return False

    item["age"] = age

    return True


# ==================================================
# SOURCE 1 : REMOTIVE
# ==================================================

def remotive():

    url = (
        "https://remotive.com/api/"
        "remote-jobs?limit=300"
    )

    payload = get_json(url)

    for row in payload.get("jobs", []):

        yield {

            "source": "Remotive",

            "title": clean(
                row.get("title")
            ),

            "company": clean(
                row.get("company_name")
            ),

            "location": clean(
                row.get("candidate_required_location")
            ),

            "url": row.get("url") or "",

            "date": row.get("publication_date"),

            "salary": clean(
                row.get("salary")
            ),

            "type": clean(
                row.get("job_type")
            ),

            "description": clean(
                row.get("description")
            ),

            "remote": True,

        }


# ==================================================
# SOURCE 2 : ARBEITNOW
# ==================================================

def arbeitnow():

    url = (
        "https://www.arbeitnow.com/"
        "api/job-board-api"
    )

    payload = get_json(url)

    for row in payload.get("data", []):

        job_types = row.get(
            "job_types"
        ) or []

        yield {

            "source": "Arbeitnow",

            "title": clean(
                row.get("title")
            ),

            "company": clean(
                row.get("company_name")
            ),

            "location": clean(
                row.get("location")
            ),

            "url": row.get("url") or "",

            "date": row.get("created_at"),

            "salary": "",

            "type": ", ".join(
                map(str, job_types)
            ),

            "description": clean(
                row.get("description")
            ),

            "remote": bool(
                row.get("remote")
            ),

        }


# ==================================================
# CLASSIFICATION DES CONTRATS
# ==================================================

def classify(item):

    title = item["title"].casefold()

    kind = item["type"].casefold()

    permanent = (
        "permanent",
        "unbefristet",
        "full_time",
        "full time",
        "vollzeit",
        "indefinite",
        "festanstellung",
        "employee",
    )

    if any(
        word in kind
        for word in permanent
    ):

        return "Emploi salarie / permanent"

    independent = (
        "freelance",
        "contractor",
        "independent contractor",
        "indépendant",
        "selbständig",
        "freiberuf",
        "mandat",
    )

    if any(
        word in title or word in kind
        for word in independent
    ):

        return "Mission independante potentielle"

    temporary = (
        "contract",
        "befristet",
        "temporary",
        "fixed term",
    )

    if any(
        word in kind
        for word in temporary
    ):

        return "Contrat temporaire - statut a verifier"

    return "Emploi ou contrat non precise"


# ==================================================
# CALCUL DU SCORE
# ==================================================

def score(item):

    text = (
        item["title"]
        + " "
        + item["type"]
    ).casefold()

    classification = classify(item)

    if classification == (
        "Mission independante potentielle"
    ):

        points = 20

    elif classification.startswith(
        "Contrat temporaire"
    ):

        points = 10

    else:

        points = 1

    points += sum(
        1
        for skill in SKILLS
        if skill in text
    )

    if item["age"] <= 7:

        points += 3

    if item["salary"]:

        points += 1

    return points


# ==================================================
# SUPPRESSION DES DOUBLONS
# ==================================================

def duplicate_key(item):

    def compact(value):

        value = value.casefold()

        value = re.sub(
            r"$$[^)]*$$|$$[^]]*$$",
            " ",
            value
        )

        return re.sub(
            r"[^a-z0-9]+",
            "",
            value
        )

    return (
        compact(item["company"]),
        compact(item["title"])
    )


# ==================================================
# COLLECTE DES ANNONCES
# ==================================================

def collect_jobs():

    results = []

    errors = []

    seen = set()

    sources = (
        ("Remotive", remotive),
        ("Arbeitnow", arbeitnow),
    )

    for source, reader in sources:

        print(
            "Recherche sur",
            source,
            flush=True
        )

        try:

            for item in reader():

                if not item["title"]:

                    continue

                if not eligible(item):

                    continue

                key = duplicate_key(item)

                if key in seen:

                    continue

                seen.add(key)

                item["classification"] = classify(item)

                item["score"] = score(item)

                results.append(item)

        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
        ) as error:

            errors.append(
                source
                + " : "
                + type(error).__name__
            )

    return results, errors


# ==================================================
# CLASSEMENT DES RESULTATS
# ==================================================

def select_results(results):

    results.sort(
        key=lambda item: (
            -item["score"],
            item["age"],
            item["title"]
        )
    )

    missions = []

    contracts = []

    employment = []

    for item in results:

        classification = item["classification"]

        if classification == (
            "Mission independante potentielle"
        ):

            missions.append(item)

        elif classification.startswith(
            "Contrat temporaire"
        ):

            contracts.append(item)

        else:

            employment.append(item)

    selected = (
        missions
        + contracts
        + employment[:MAX_EMPLOYMENT]
    )

    return selected[:MAX_RESULTS]


# ==================================================
# CREATION DU RAPPORT
# ==================================================

def generate_report(results, errors):

    today = dt.datetime.now(
        dt.timezone.utc
    ).strftime("%d/%m/%Y")

    lines = [

        "# MONEY AI V5.1",

        "",

        "## Rapport du " + today,

        "",

        "**Budget : 0 CHF**",

        "",

        "**Transport et logistique exclus**",

        "",

        "**Aucune transaction automatique**",

        "",

        "Les annonces doivent etre verifiees "
        "sur les plateformes d'origine.",

        "",

        "## Annonces selectionnees",

        "",

        "Nombre : " + str(len(results)),

        "",

    ]

    if not results:

        lines.extend([

            "Aucune annonce ne correspond "
            "aux criteres aujourd'hui.",

            "",

        ])

    for index, item in enumerate(
        results,
        start=1
    ):

        title = md(item["title"])

        company = md(item["company"])

        location = md(item["location"])

        classification = md(
            item["classification"]
        )

        salary = md(
            item["salary"] or "Non indiquee"
        )

        contract = md(
            item["type"] or "Non precise"
        )

        url = item["url"]

        lines.extend([

            "### " + str(index) + ". " + title,

            "",

            "**Entreprise :** " + company,

            "",

            "**Source :** " + item["source"],

            "",

            "**Localisation :** " + location,

            "",

            "**Type :** " + classification,

            "",

            "**Contrat :** " + contract,

            "",

            "**Remuneration :** " + salary,

            "",

            "**Anciennete :** "
            + str(item["age"])
            + " jour(s)",

            "",

            "**Indice de pertinence :** "
            + str(item["score"]),

            "",

            "**Annonce :** " + url,

            "",

            "**Actions recommandees :**",

            "",

            "1. Verifier que l'annonce est disponible.",

            "2. Verifier les conditions depuis la Suisse.",

            "3. Verifier le type de contrat.",

            "4. Confirmer la remuneration.",

            "5. Preparer une proposition personnalisee.",

            "6. Demander validation avant tout envoi.",

            "",

            "---",

            "",

        ])

    lines.extend([

        "## Securite",

        "",

        "- Aucun achat automatique.",

        "- Aucune transaction financiere.",

        "- Aucun message commercial automatique.",

        "- Aucun revenu garanti.",

        "- Aucune mission independante certifiee.",

        "- Verification humaine obligatoire.",

        "",

    ])

    if errors:

        lines.extend([

            "## Erreurs de sources",

            "",

        ])

        for error in errors:

            lines.append(
                "- " + md(error)
            )

        lines.append("")

    return "\n".join(lines) + "\n"


# ==================================================
# ENREGISTREMENT DU RAPPORT
# ==================================================

def save_report(report):

    Path(REPORT).write_text(
        report,
        encoding="utf-8"
    )

    print(
        "Rapport enregistre :",
        REPORT,
        flush=True
    )


# ==================================================
# PROGRAMME PRINCIPAL
# ==================================================

def main():

    print("=" * 50)

    print(VERSION)

    print("Budget : 0 CHF")

    print("Transport exclu")

    print("=" * 50)

    results, errors = collect_jobs()

    selected = select_results(results)

    report = generate_report(
        selected,
        errors
    )

    save_report(report)

    print()

    print("Recherche terminee.")

    print(
        "Annonces retenues :",
        len(selected)
    )

    print(
        "Sources en erreur :",
        len(errors)
    )

    print(
        "Aucune transaction effectuee."
    )


if __name__ == "__main__":

    main()
