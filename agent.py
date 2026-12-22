#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""MONEY AI V5 : annonces reelles, sans cle API ni depense."""

import datetime as dt
import html
import json
import re
import urllib.request
from pathlib import Path

VERSION = "MONEY AI V5.1"
REPORT = "rapport.md"
MAX_AGE_DAYS = 45
MAX_RESULTS = 25
TIMEOUT = 25

EXCLUDED = (
    "transport",
    "logistique",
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
    "logistics",
    "logistic",
    "lieferkette",
    "lieferverkehr",
    "güterverkehr",
    "speditions",
)

REMOTE_LOCATIONS = (
    "worldwide",
    "anywhere",
    "global",
    "europe",
    "eu",
    "switzerland",
    "suisse",
    "remote - worldwide",
)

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
    "ai",
    "automation",
    "immobilier",
)


def clean(value):
    return re.sub(
        r"\s+",
        " ",
        html.unescape(
            re.sub(r"<[^>]+>", " ", str(value or ""))
        ),
    ).strip()


def md(value):
    return re.sub(
        r"(#+.!|>])",
        r"\\\1",
        clean(value),
    )


def get_json(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (MONEY-AI-V5)"},
    )

    with urllib.request.urlopen(
        request,
        timeout=TIMEOUT,
    ) as response:
        return json.load(response)


def parse_date(value):
    try:
        if isinstance(value, (int, float)):
            return dt.datetime.fromtimestamp(
                value,
                tz=dt.timezone.utc,
            )

        parsed = dt.datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            return parsed.replace(
                tzinfo=dt.timezone.utc
            )

        return parsed.astimezone(dt.timezone.utc)

    except (ValueError, TypeError, OverflowError, OSError):
        return None


def eligible(item):
    title = item["title"].casefold()

    if any(word in title for word in EXCLUDED):
        return False

    if not item["url"].startswith("https://"):
        return False

    date = parse_date(item.get("date"))

    if date is None:
        return False

    age = (
        dt.datetime.now(dt.timezone.utc) - date
    ).days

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
        if not (
            "switzerland" in location
            or "suisse" in location
            or "lausanne" in location
            or "geneva" in location
            or "genève" in location
            or "zurich" in location
            or "zürich" in location
            or "vaud" in location
            or (
                item["remote"]
                and any(
                    word in location
                    for word in REMOTE_LOCATIONS
                )
            )
        ):
            return False

    item["age"] = age
    return True


def remotive():
    payload = get_json(
        "https://remotive.com/api/remote-jobs?limit=300"
    )

    for row in payload.get("jobs", []):
        yield {
            "source": "Remotive",
            "title": clean(row.get("title")),
            "company": clean(row.get("company_name")),
            "location": clean(
                row.get("candidate_required_location")
            ),
            "url": row.get("url") or "",
            "date": row.get("publication_date"),
            "salary": clean(row.get("salary")),
            "type": clean(row.get("job_type")),
            "remote": True,
        }


def arbeitnow():
    payload = get_json(
        "https://www.arbeitnow.com/api/job-board-api"
    )

    for row in payload.get("data", []):
        yield {
            "source": "Arbeitnow",
            "title": clean(row.get("title")),
            "company": clean(row.get("company_name")),
            "location": clean(row.get("location")),
            "url": row.get("url") or "",
            "date": row.get("created_at"),
            "salary": "",
            "type": ", ".join(
                map(str, row.get("job_types") or [])
            ),
            "remote": bool(row.get("remote")),
        }


def classify(item):
    title = item["title"].casefold()
    kind = item["type"].casefold()

    # Un contrat permanent ou un emploi a temps plein
    # n'est pas un mandat independant.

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

    if any(word in kind for word in permanent):
        return "Emploi salarié / permanent"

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
        return "Mission indépendante potentielle"

    if (
        "contract" in kind
        or "befristet" in kind
        or "temporary" in kind
    ):
        return "Contrat à durée limitée (statut à vérifier)"

    return "Emploi ou contrat non précisé"


def score(item):
    text = (
        item["title"] + " " + item["type"]
    ).casefold()

    classification = classify(item)

    if classification == "Mission indépendante potentielle":
        points = 20

    elif classification.startswith(
        "Contrat à durée limitée"
    ):
        points = 10

    else:
        points = 1

    points += sum(
        1 for skill in SKILLS
        if skill in text
    )

    if item["age"] <= 7:
        points += 3

    if item["salary"\]:
        points += 1

    return points


def duplicate_key(item):
    # Comparaison de l'entreprise et du poste,
    # independamment de l'URL.

    def compact(value):
        value = value.casefold()

        value = re.sub(
            r"$$[^)]*$$|$$[^]]*$$",
            " ",
            value,
        )

        return re.sub(
            r"[^a-z0-9]+",
            "",
            value,
        )

    return (
        compact(item["company"]),
        compact(item["title"]),
    )


def main():
    results = []
    errors = []
    seen = set()

    sources = (
        ("Remotive", remotive),
        ("Arbeitnow", arbeitnow),
    )

    for source, reader in sources:
        try:
            for item in reader():

                if not item["title"\]:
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
            json.JSONDecodeError,
            TypeError,
            KeyError,
        ) as exc:
            errors.append(
                f"{source}: {type(exc).__name__}: "
                f"{str(exc)[:100]}"
            )

    results.sort(
        key=lambda x: (
            -x["score"],
            x["age"],
            x["title"],
        )
    )

    # Priorite aux missions independantes.
    # Les emplois salaries restent secondaires.

    missions = [
        x for x in results
        if x["classification"]
        == "Mission indépendante potentielle"
    ]

    contracts = [
        x for x in results
        if x["classification"].startswith(
            "Contrat à durée limitée"
        )
    ]

    employment = [
        x for x in results
        if x not in missions and x not in contracts
    ]

    results = (
        missions + contracts + employment[:5]
    )[:MAX_RESULTS]

    today = dt.datetime.now(
        dt.timezone.utc
    ).strftime("%d/%m/%Y")

    lines = [
        f"# {VERSION} | {today}",
        "",
        "**Budget : 0 CHF | Transport et supply chain exclus | "
        "Aucune transaction automatique**",
        "",
        "Les offres proviennent de plateformes publiques. "
        "Leur disponibilité, leur rémunération et "
        "l'éligibilité depuis la Suisse doivent être "
        "confirmées sur le site d'origine.",
        "",
        f"## {len(results)} annonces à examiner",
        "",
    ]

    if not results:
        lines.extend([
            "Aucune annonce ne répond aux filtres aujourd'hui. "
            "Consultez les erreurs éventuelles ci-dessous.",
            "",
        ])

    for i, item in enumerate(results, 1):

        lines.extend([
            f'### {i}. {md(item["title"])}',
            "",
            f'- **Entreprise :** '
            f'{md(item["company"] or "Non indiquée")}',

            f'- **Source :** {item["source"]}',

            f'- **Localisation annoncée :** '
            f'{md(item["location"] or "Non indiquée")}',

            f'- **Type :** '
            f'{md(item["classification"])}',

            f'- **Contrat indiqué :** '
            f'{md(item["type"] or "Non précisé")}',

            f'- **Rémunération annoncée :** '
            f'{md(item["salary"] or "Non indiquée")}',

            f'- **Ancienneté :** '
            f'{item["age"]} jour(s)',

            f'- **Indice de pertinence '
            f'(non financier) :** {item["score"]}',

            f'- **Consulter et vérifier :** '
            f'{item["url"]}',

            "- **Action proposée :** vérifier les conditions "
            "et préparer une candidature ou une offre "
            "personnalisée, sans envoi automatique.",
            "",
        ])

    lines.extend([
        "## Limites et sécurité",
        "",
        "- Une annonce publiée n'est pas une vente "
        "ni un revenu garanti.",
        "- Les postes salariés sont distingués des "
        "contrats potentiels.",
        "- Aucune mission indépendante n'est certifiée.",
        "- Les restrictions de pays, visas et autorisations "
        "doivent être vérifiées dans l'annonce complète.",
        "- Ne pas payer pour postuler.",
        "- Ne pas transmettre de données sensibles "
        "sans vérification.",
        "- Respecter les obligations suisses "
        "applicables aux revenus.",
        "",
    ])

    if errors:
        lines.extend([
            "## Erreurs de sources",
            "",
        ])

        for error in errors:
            lines.append("- " + md(error))

        lines.append("")

    Path(REPORT).write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )

    print(
        f"{VERSION}: {len(results)} annonces retenues; "
        f"{len(errors)} erreur(s)."
    )


if __name__ == "__main__":
    main()
