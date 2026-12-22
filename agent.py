#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
MONEY AI V3 - VERSION CORRIGEE

Agent automatique de recherche d'opportunites.

Fonctions :
- Recherche multisectorielle
- Exclusion du transport
- Recherche de missions et de besoins commerciaux
- Classement des resultats
- Filtrage des articles anciens
- Generation de rapport.md
- Compatible avec GitHub Actions
- Aucune API payante
- Aucune transaction automatique

Les resultats doivent etre verifies.
Aucun revenu n'est garanti.
"""

import datetime
import html
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from pathlib import Path
from email.utils import parsedate_to_datetime


# =====================================================
# CONFIGURATION
# =====================================================

VERSION = "MONEY AI V3"

BUDGET_MAX_CHF = 0

REPORT_FILE = "rapport.md"

MAX_RESULTS_PER_SEARCH = 12

MAX_RESULTS_REPORT = 20

MAX_RESULTS_PER_CATEGORY = 4

MAX_AGE_DAYS = 45

TIMEOUT = 20

USER_AGENT = "Mozilla/5.0 MoneyAI/3.0"


# =====================================================
# DOMAINES EXCLUS
# =====================================================

# Seul le secteur du transport est exclu.

EXCLUDED_KEYWORDS = [
    "transport",
    "transports",
    "transporteur",
    "logistique",
    "chauffeur",
    "camion",
    "poids lourd",
    "disponent",
    "livraison de marchandises",
]


# =====================================================
# DOMAINES DE RECHERCHE
# =====================================================

SEARCH_CATEGORIES = {

    "Intelligence artificielle": [
        "mission intelligence artificielle Suisse",
        "PME besoins intelligence artificielle Suisse",
        "freelance automatisation IA Suisse",
    ],

    "Creation de sites internet": [
        "mission creation site internet Suisse",
        "entreprise recherche developpeur web Suisse",
        "freelance site internet Suisse",
    ],

    "Marketing digital": [
        "mission marketing digital Suisse",
        "freelance reseaux sociaux Suisse",
        "entreprise recherche creation contenu Suisse",
    ],

    "E-commerce": [
        "opportunites ecommerce Suisse",
        "mission boutique en ligne Suisse",
        "entreprise recherche gestion ecommerce Suisse",
    ],

    "Produits numeriques": [
        "vente produits numeriques Suisse",
        "besoins modeles Excel professionnels",
        "opportunites outils numeriques Suisse",
    ],

    "Services administratifs": [
        "mission assistant administratif freelance Suisse",
        "entreprise aide administrative distance Suisse",
        "automatisation administrative PME Suisse",
    ],

    "Immobilier": [
        "mission freelance immobilier Suisse",
        "services numeriques immobilier Suisse",
    ],

    "Finance": [
        "mission freelance finance Suisse",
        "outils gestion budget PME Suisse",
        "services financiers numeriques Suisse",
    ],

    "Cryptomonnaies": [
        "mission freelance blockchain Suisse",
        "entreprise blockchain Suisse recherche prestataire",
    ],

    "Formation": [
        "mission creation formation en ligne Suisse",
        "supports pedagogiques freelance Suisse",
    ],

    "Graphisme": [
        "mission graphiste freelance Suisse",
        "entreprise recherche creation visuels Suisse",
    ],

    "Automatisation": [
        "mission automatisation Excel Suisse",
        "PME automatisation processus Suisse",
        "entreprise recherche automatisation Suisse",
    ],

    "Developpement informatique": [
        "mission developpeur freelance Suisse",
        "creation application freelance Suisse",
    ],

    "Autres opportunites": [
        "mission freelance teletravail Suisse",
        "entreprise recherche prestataire Suisse",
        "mission independant Suisse",
    ],

}


# =====================================================
# MOTS-CLES DE PERTINENCE
# =====================================================

STRONG_SIGNALS = [
    "mission",
    "mandat",
    "recherche",
    "recrute",
    "prestataire",
    "freelance",
    "appel d'offres",
    "besoin",
    "demande",
]

COMMERCIAL_SIGNALS = [
    "client",
    "entreprise",
    "pme",
    "service",
    "projet",
    "contrat",
    "budget",
    "tarif",
    "remunere",
]

LOCAL_SIGNALS = [
    "suisse",
    "vaud",
    "lausanne",
    "geneve",
    "fribourg",
    "neuchatel",
    "valais",
    "romandie",
]

WEAK_SIGNALS = [
    "previsions 2035",
    "classement mondial",
    "devenir riche rapidement",
    "revenu garanti",
    "sans aucun effort",
]


# =====================================================
# NETTOYAGE DU TEXTE
# =====================================================

def clean_text(value):

    if not value:
        return ""

    value = html.unescape(value)

    value = re.sub(
        r"<[^>]+>",
        " ",
        value
    )

    value = re.sub(
        r"\s+",
        " ",
        value
    )

    return value.strip()


def normalize_text(value):

    return clean_text(value).casefold()


def markdown_escape(value):

    value = clean_text(value)

    special_characters = [
        "\\",
        "`",
        "*",
        "_",
        "[",
        "]",
        "|",
    ]

    for character in special_characters:

        value = value.replace(
            character,
            "\\" + character
        )

    return value


# =====================================================
# EXCLUSION DU TRANSPORT
# =====================================================

def is_transport_related(text):

    text = normalize_text(text)

    for keyword in EXCLUDED_KEYWORDS:

        if keyword in text:
            return True

    return False


# =====================================================
# GESTION DES DATES
# =====================================================

def parse_date(value):

    if not value:
        return None

    try:

        date = parsedate_to_datetime(value)

        if date.tzinfo is None:

            date = date.replace(
                tzinfo=datetime.timezone.utc
            )

        return date.astimezone(
            datetime.timezone.utc
        )

    except (ValueError, TypeError, IndexError):

        return None


def get_age_days(date):

    if date is None:
        return None

    now = datetime.datetime.now(
        datetime.timezone.utc
    )

    difference = now - date

    return max(
        0,
        difference.days
    )


# =====================================================
# RECHERCHE GOOGLE NEWS RSS
# =====================================================

def search_google_news(query):

    parameters = {
        "q": query,
        "hl": "fr",
        "gl": "CH",
        "ceid": "CH:fr",
    }

    url = (
        "https://news.google.com/rss/search?"
        + urllib.parse.urlencode(parameters)
    )

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT
        }
    )

    with urllib.request.urlopen(
        request,
        timeout=TIMEOUT
    ) as response:

        content = response.read(1500000)

    root = ET.fromstring(content)

    results = []

    items = root.findall("./channel/item")

    for item in items[:MAX_RESULTS_PER_SEARCH]:

        title = clean_text(
            item.findtext("title")
        )

        link = clean_text(
            item.findtext("link")
        )

        description = clean_text(
            item.findtext("description")
        )

        publication = item.findtext("pubDate")

        date = parse_date(publication)

        if not title:
            continue

        if not link.startswith("https://"):
            continue

        results.append({
            "title": title,
            "link": link,
            "description": description,
            "date": date,
        })

    return results


# =====================================================
# CALCUL DU SCORE
# =====================================================

def calculate_score(result):

    title = normalize_text(
        result["title"]
    )

    description = normalize_text(
        result["description"]
    )

    if is_transport_related(title):
        return None

    text = title + " " + description

    score = 0

    for word in STRONG_SIGNALS:

        if word in title:
            score += 5

        elif word in description:
            score += 2

    for word in COMMERCIAL_SIGNALS:

        if word in title:
            score += 3

        elif word in description:
            score += 1

    for word in LOCAL_SIGNALS:

        if word in title:
            score += 3

        elif word in description:
            score += 1

    for word in WEAK_SIGNALS:

        if word in text:
            score -= 8

    age = get_age_days(
        result["date"]
    )

    if age is None:

        score -= 3

    elif age <= 7:

        score += 8

    elif age <= 30:

        score += 5

    elif age <= 45:

        score += 2

    else:

        score -= 10

    return score


# =====================================================
# IDENTIFICATION DU TYPE D'OPPORTUNITE
# =====================================================

def detect_opportunity_type(result):

    title = normalize_text(
        result["title"]
    )

    mission_words = [
        "mission",
        "mandat",
        "appel d'offres",
        "recherche freelance",
        "recherche prestataire",
    ]

    for word in mission_words:

        if word in title:

            return "Mission potentielle"

    need_words = [
        "besoin",
        "demande",
        "difficulte",
        "penurie",
    ]

    for word in need_words:

        if word in title:

            return "Besoin commercial potentiel"

    return "Information de marche"


# =====================================================
# SUGGESTIONS COMMERCIALES
# =====================================================

def suggest_service(category):

    suggestions = {

        "Intelligence artificielle":
            "Creer un assistant IA pour une entreprise.",

        "Creation de sites internet":
            "Proposer un site vitrine professionnel.",

        "Marketing digital":
            "Proposer la creation de publications.",

        "E-commerce":
            "Proposer des fiches produits optimisees.",

        "Produits numeriques":
            "Creer un produit numerique original.",

        "Services administratifs":
            "Proposer un tableau de suivi administratif.",

        "Immobilier":
            "Proposer un outil de gestion des demandes.",

        "Finance":
            "Creer un outil simple de suivi budgetaire.",

        "Cryptomonnaies":
            "Etudier les besoins en outils blockchain.",

        "Formation":
            "Creer des supports pedagogiques.",

        "Graphisme":
            "Proposer des visuels professionnels.",

        "Automatisation":
            "Automatiser une tache repetitive.",

        "Developpement informatique":
            "Proposer une application sur mesure.",

        "Autres opportunites":
            "Identifier un service realisable a distance.",

    }

    return suggestions.get(
        category,
        "Verifier les besoins du marche."
    )


# =====================================================
# RECHERCHE DES OPPORTUNITES
# =====================================================

def collect_opportunities():

    opportunities = []

    errors = []

    seen = set()

    for category, queries in SEARCH_CATEGORIES.items():

        print(
            "Recherche :",
            category,
            flush=True
        )

        for query in queries:

            try:

                results = search_google_news(query)

                for result in results:

                    title = result["title"]

                    key = re.sub(
                        r"\W+",
                        "",
                        normalize_text(title)
                    )

                    if not key:
                        continue

                    if key in seen:
                        continue

                    score = calculate_score(result)

                    if score is None:
                        continue

                    age = get_age_days(
                        result["date"]
                    )

                    if age is not None:

                        if age > MAX_AGE_DAYS:
                            continue

                    if score < 5:
                        continue

                    seen.add(key)

                    result["category"] = category

                    result["score"] = score

                    result["type"] = (
                        detect_opportunity_type(result)
                    )

                    result["age"] = age

                    opportunities.append(result)

            except (
                OSError,
                ValueError,
                ET.ParseError
            ) as error:

                errors.append(
                    category
                    + " : "
                    + type(error).__name__
                )

            time.sleep(0.3)

    opportunities.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return opportunities, errors


# =====================================================
# SELECTION DES MEILLEURS RESULTATS
# =====================================================

def select_best_opportunities(opportunities):

    selected = []

    category_counts = {}

    for opportunity in opportunities:

        category = opportunity["category"]

        count = category_counts.get(
            category,
            0
        )

        if count >= MAX_RESULTS_PER_CATEGORY:
            continue

        selected.append(opportunity)

        category_counts[category] = count + 1

        if len(selected) >= MAX_RESULTS_REPORT:
            break

    return selected


# =====================================================
# GENERATION DU RAPPORT
# =====================================================

def generate_report(opportunities, errors):

    today = datetime.datetime.now(
        datetime.timezone.utc
    ).strftime("%d/%m/%Y")

    lines = [

        "# MONEY AI V3",

        "",

        "## Rapport du " + today,

        "",

        "**Budget : 0 CHF**",

        "",

        "**Secteur exclu : transport uniquement**",

        "",

        "**Recherche automatique quotidienne**",

        "",

        "Les resultats sont des pistes a verifier.",

        "Aucun revenu n'est garanti.",

        "",

        "## Resume",

        "",

        "Nombre de pistes retenues : "
        + str(len(opportunities)),

        "",

        "## Opportunites commerciales",

        "",

    ]

    if not opportunities:

        lines.extend([

            "Aucune opportunite suffisamment pertinente "
            "n'a ete trouvee aujourd'hui.",

            "",

        ])

    for index, opportunity in enumerate(
        opportunities,
        start=1
    ):

        title = markdown_escape(
            opportunity["title"]
        )

        category = markdown_escape(
            opportunity["category"]
        )

        opportunity_type = markdown_escape(
            opportunity["type"]
        )

        score = opportunity["score"]

        link = opportunity["link"]

        age = opportunity["age"]

        if age is None:

            age_text = "Date inconnue"

        else:

            age_text = str(age) + " jours"

        lines.extend([

            "### " + str(index) + ". " + title,

            "",

            "**Domaine :** " + category,

            "",

            "**Type :** " + opportunity_type,

            "",

            "**Indice de pertinence :** "
            + str(score),

            "",

            "**Anciennete :** " + age_text,

            "",

            "**Source :** "
            + link + "",

            "",

            "**Service envisageable :**",

            "",

            suggest_service(
                opportunity["category"]
            ),

            "",

            "**Plan d'action :**",

            "",

            "1. Verifier la source.",

            "2. Identifier un besoin reel.",

            "3. Rechercher des clients potentiels.",

            "4. Evaluer les couts et le temps necessaire.",

            "5. Verifier la possibilite de demarrer avec 0 CHF.",

            "6. Preparer une offre commerciale adaptee.",

            "7. Demander validation avant toute action.",

            "",

            "---",

            "",

        ])

    lines.extend([

        "## Recommandations",

        "",

        "Les resultats sont classes selon leur pertinence.",

        "",

        "Le score ne represente pas un benefice financier.",

        "",

        "Avant toute activite commerciale :",

        "",

        "- Verifier la demande reelle.",

        "- Verifier la concurrence.",

        "- Evaluer les frais.",

        "- Verifier les obligations legales suisses.",

        "- Ne pas effectuer de depenses sans autorisation.",

        "",

        "## Securite",

        "",

        "- Aucune transaction automatique.",

        "- Aucun achat automatique.",

        "- Aucun envoi commercial automatique.",

        "- Aucun revenu invente.",

        "- Validation humaine obligatoire.",

        "",

    ])

    if errors:

        lines.extend([

            "## Sources indisponibles",

            "",

        ])

        for error in errors:

            lines.append(
                "- " + markdown_escape(error)
            )

        lines.append("")

    # CORRECTION DE L'ERREUR DE SYNTAXE
    return "\n".join(lines) + "\n"


# =====================================================
# ENREGISTREMENT DU RAPPORT
# =====================================================

def save_report(report):

    Path(REPORT_FILE).write_text(
        report,
        encoding="utf-8"
    )

    print(
        "Rapport enregistre :",
        REPORT_FILE,
        flush=True
    )


# =====================================================
# PROGRAMME PRINCIPAL
# =====================================================

def main():

    print("=" * 50)

    print(VERSION)

    print("Budget : 0 CHF")

    print("Transport exclu")

    print("=" * 50)

    opportunities, errors = collect_opportunities()

    selected = select_best_opportunities(
        opportunities
    )

    report = generate_report(
        selected,
        errors
    )

    save_report(report)

    print()

    print("Recherche terminee.")

    print(
        "Opportunites retenues :",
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
