#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
MONEY AI V3
Agent de veille commerciale automatisée

Objectifs :
- Budget de fonctionnement : 0 CHF
- Rechercher quotidiennement des opportunités
- Explorer plusieurs secteurs, sauf le transport
- Identifier des missions et des besoins commerciaux
- Classer les résultats
- Préparer des idées de prestations
- Générer un rapport Markdown sur GitHub

Ce programme ne réalise aucune transaction.
Il ne contacte aucun client automatiquement.
Il ne garantit aucun revenu.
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


# ============================================================
# 1. CONFIGURATION
# ============================================================

VERSION = "MONEY AI V3"

BUDGET_MAX_CHF = 0

MAX_RESULTS_PER_SEARCH = 15
MAX_RESULTS_REPORT = 20
MAX_RESULTS_PER_CATEGORY = 4

TIMEOUT = 20

REPORT_FILE = "rapport.md"

USER_AGENT = "Mozilla/5.0 (compatible; MoneyAI/3.0)"

# Une actualité ancienne est moins intéressante.
MAX_NEWS_AGE_DAYS = 45

# Les missions peuvent rester pertinentes plus longtemps.
MAX_MISSION_AGE_DAYS = 30


# ============================================================
# 2. DOMAINES AUTORISÉS
# ============================================================

# Aucun secteur n'est volontairement exclu ici,
# sauf celui du transport.

EXCLUDED_KEYWORDS = [
    "transport",
    "transports",
    "logistique",
    "chauffeur",
    "camion",
    "poids lourd",
    "livraison de marchandises",
    "transporteur",
    "disponent",
    "expédition de marchandises",
]


# ============================================================
# 3. RECHERCHES COMMERCIALES
# ============================================================

SEARCH_CATEGORIES = {

    "Intelligence artificielle": [
        "entreprises Suisse besoins intelligence artificielle",
        "PME Suisse automatisation intelligence artificielle",
        "missions freelance intelligence artificielle Suisse",
    ],

    "Création de sites internet": [
        "recherche freelance création site internet Suisse",
        "petite entreprise besoin site web Suisse",
        "mission création site web indépendant Suisse",
    ],

    "Marketing numérique": [
        "mission freelance marketing digital Suisse",
        "entreprise recherche gestion réseaux sociaux Suisse",
        "besoin création contenu entreprise Suisse",
    ],

    "E-commerce": [
        "opportunités commerce électronique Suisse",
        "petites entreprises vente en ligne Suisse",
        "mission gestion boutique en ligne Suisse",
    ],

    "Produits numériques": [
        "vente produits numériques tendances",
        "besoins modèles Excel professionnels",
        "marché outils numériques indépendants",
    ],

    "Services administratifs": [
        "mission assistance administrative freelance Suisse",
        "entreprise recherche aide administrative à distance",
        "automatisation tâches administratives PME Suisse",
    ],

    "Immobilier": [
        "opportunités services immobiliers Suisse",
        "agence immobilière recherche prestataire digital",
    ],

    "Finance": [
        "besoins outils gestion financière PME Suisse",
        "mission freelance analyse financière Suisse",
        "opportunités services financiers numériques Suisse",
    ],

    "Cryptomonnaies": [
        "entreprises blockchain Suisse services",
        "mission freelance blockchain Suisse",
    ],

    "Formation en ligne": [
        "besoins formation en ligne Suisse",
        "mission création supports pédagogiques Suisse",
    ],

    "Graphisme": [
        "recherche graphiste freelance Suisse",
        "mission création visuels entreprise Suisse",
    ],

    "Automatisation": [
        "PME recherche automatisation processus Suisse",
        "mission automatisation Excel Suisse",
        "entreprise recherche automatisation administrative",
    ],

    "Développement informatique": [
        "mission développement application freelance Suisse",
        "entreprise recherche développeur freelance Suisse",
    ],

    "Autres opportunités": [
        "mission freelance télétravail Suisse",
        "entreprise recherche prestataire indépendant Suisse",
        "besoins services numériques PME Suisse",
    ],
}


# ============================================================
# 4. INDICATEURS DE PERTINENCE
# ============================================================

STRONG_SIGNALS = [
    "recherche",
    "recrute",
    "mission",
    "mandat",
    "appel d'offres",
    "prestataire",
    "freelance",
    "indépendant",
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
    "rémunération",
    "rémunéré",
    "budget",
    "tarif",
]

LOCAL_SIGNALS = [
    "suisse",
    "vaud",
    "lausanne",
    "genève",
    "fribourg",
    "neuchâtel",
    "valais",
    "romandie",
]

WEAK_SIGNALS = [
    "prévisions 2030",
    "prévisions 2035",
    "classement mondial",
    "les 10 meilleurs",
    "les 20 meilleurs",
    "idées pour devenir riche",
    "gagner rapidement",
    "revenu garanti",
    "sans aucun effort",
]


# ============================================================
# 5. OUTILS DE NETTOYAGE
# ============================================================

def clean_text(value):

    if not value:
        return ""

    value = html.unescape(value)

    value = re.sub(r"<[^>]+>", " ", value)

    value = re.sub(r"\s+", " ", value)

    return value.strip()


def normalize_text(value):

    value = clean_text(value).casefold()

    return value


def markdown_escape(value):

    value = clean_text(value)

    for character in ["\\", "`", "*", "_", "[", "]", "|"]:

        value = value.replace(
            character,
            "\\" + character
        )

    return value


def is_transport_related(text):

    text = normalize_text(text)

    return any(
        keyword in text
        for keyword in EXCLUDED_KEYWORDS
    )


# ============================================================
# 6. DATES
# ============================================================

def parse_publication_date(value):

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

    except (TypeError, ValueError, IndexError):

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


# ============================================================
# 7. RECHERCHE INTERNET
# ============================================================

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

        date = parse_publication_date(publication)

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


# ============================================================
# 8. ANALYSE DES OPPORTUNITÉS
# ============================================================

def calculate_score(result):

    title = normalize_text(
        result["title"]
    )

    description = normalize_text(
        result["description"]
    )

    text = title + " " + description

    if is_transport_related(title):
        return None

    score = 0

    # Les titres comptent davantage que les descriptions.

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


# ============================================================
# 9. DÉTECTION DES MISSIONS
# ============================================================

def detect_opportunity_type(result):

    title = normalize_text(
        result["title"]
    )

    mission_words = [
        "recherche freelance",
        "mission freelance",
        "appel d'offres",
        "recherche prestataire",
        "mandat",
        "recherche indépendant",
    ]

    if any(
        word in title
        for word in mission_words
    ):

        return "Mission potentielle à vérifier"

    if any(
        word in title
        for word in [
            "besoin",
            "demande",
            "pénurie",
            "difficulté",
        ]
    ):

        return "Besoin commercial potentiel"

    return "Information de marché"


# ============================================================
# 10. PROPOSITIONS COMMERCIALES
# ============================================================

def suggest_service(category):

    suggestions = {

        "Intelligence artificielle":
            "Proposer un assistant IA simple pour une PME.",

        "Création de sites internet":
            "Proposer un site vitrine pour une petite entreprise.",

        "Marketing numérique":
            "Proposer un calendrier de publications.",

        "E-commerce":
            "Proposer une aide à la création de fiches produits.",

        "Produits numériques":
            "Créer un modèle numérique répondant à un besoin vérifié.",

        "Services administratifs":
            "Proposer un tableau de suivi administratif.",

        "Immobilier":
            "Proposer un outil numérique de suivi des demandes.",

        "Finance":
            "Créer un tableau de suivi budgétaire non réglementé.",

        "Cryptomonnaies":
            "Étudier les besoins de documentation ou d'outils blockchain.",

        "Formation en ligne":
            "Créer un support pédagogique original.",

        "Graphisme":
            "Proposer des visuels professionnels.",

        "Automatisation":
            "Proposer l'automatisation d'une tâche répétitive.",

        "Développement informatique":
            "Proposer une petite application sur mesure.",

        "Autres opportunités":
            "Identifier un service réalisable à distance.",

    }

    return suggestions.get(
        category,
        "Vérifier le besoin avant de proposer un service."
    )


# ============================================================
# 11. PLAN D'ACTION
# ============================================================

def generate_action_plan(category):

    return [

        "Lire la source et vérifier sa fiabilité.",

        "Déterminer si un client réel recherche ce service.",

        suggest_service(category),

        "Estimer le temps et les coûts nécessaires.",

        "Vérifier si le service peut être lancé avec 0 CHF.",

        "Préparer une offre uniquement si le besoin est confirmé.",

        "Demander une validation avant toute démarche commerciale.",

    ]


# ============================================================
# 12. RECHERCHE MULTISECTORIELLE
# ============================================================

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

                    opportunity_type = (
                        detect_opportunity_type(result)
                    )

                    # Les résultats anciens sont exclus.
                    # Les missions ont une fenêtre plus courte.

                    max_age = MAX_NEWS_AGE_DAYS

                    if opportunity_type == (
                        "Mission potentielle à vérifier"
                    ):

                        max_age = MAX_MISSION_AGE_DAYS

                    if age is not None:

                        if age > max_age:
                            continue

                    # On conserve les résultats avec
                    # un minimum de pertinence.

                    if score < 5:
                        continue

                    seen.add(key)

                    result["category"] = category

                    result["score"] = score

                    result["type"] = opportunity_type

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

            # Petite pause entre les requêtes.
            time.sleep(0.3)

    opportunities.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return opportunities, errors


# ============================================================
# 13. DIVERSIFICATION DES RÉSULTATS
# ============================================================

def select_best_opportunities(opportunities):

    selected = []

    category_counts = {}

    for opportunity in opportunities:

        category = opportunity["category"]

        current_count = category_counts.get(
            category,
            0
        )

        if current_count >= MAX_RESULTS_PER_CATEGORY:
            continue

        selected.append(opportunity)

        category_counts[category] = (
            current_count + 1
        )

        if len(selected) >= MAX_RESULTS_REPORT:
            break

    return selected


# ============================================================
# 14. CRÉATION DU RAPPORT
# ============================================================

def generate_report(opportunities, errors):

    today = datetime.datetime.now(
        datetime.timezone.utc
    ).strftime("%d/%m/%Y")

    lines = [

        "# MONEY AI V3",

        "",

        "## Rapport du " + today,

        "",

        "**Budget maximum : 0 CHF**",

        "",

        "**Secteur exclu : transport uniquement**",

        "",

        "**Statut : recherche automatisée d'opportunités**",

        "",

        "Les résultats sont des pistes à vérifier, "
        "pas des clients confirmés ni des revenus garantis.",

        "",

        "## Résumé",

        "",

        "Résultats sélectionnés : "
        + str(len(opportunities)),

        "",

        "## Opportunités à examiner",

        "",

    ]

    if not opportunities:

        lines.extend([

            "Aucune opportunité suffisamment pertinente "
            "n'a été trouvée aujourd'hui.",

            "",

            "Cela ne signifie pas qu'aucune opportunité "
            "commerciale n'existe.",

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

            age_text = "Date non disponible"

        else:

            age_text = str(age) + " jour(s)"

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

            "**Ancienneté :** " + age_text,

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

            "**Plan d'action gratuit :**",

            "",

        ])

        plan = generate_action_plan(
            opportunity["category"]
        )

        for step_number, step in enumerate(
            plan,
            start=1
        ):

            lines.append(
                str(step_number)
                + ". "
                + step
            )

        lines.append("")

        lines.append("---")

        lines.append("")

    # ========================================================
    # 15. SYNTHÈSE
    # ========================================================

    lines.extend([

        "## Priorités commerciales",

        "",

        "Les premières pistes du rapport sont celles "
        "qui ont obtenu les meilleurs scores textuels.",

        "",

        "Ce classement ne constitue pas une estimation "
        "de rentabilité.",

        "",

        "Avant de lancer une activité, il faut vérifier :",

        "",

        "- L'existence d'une demande réelle.",

        "- La présence de clients potentiels.",

        "- Le prix que les clients accepteraient de payer.",

        "- Le temps nécessaire pour réaliser la prestation.",

        "- Les frais éventuels.",

        "- Les obligations légales applicables en Suisse.",

        "",

        "## Sécurité",

        "",

        "- Aucune dépense automatique.",

        "- Aucun achat de cryptomonnaies ou d'actions.",

        "- Aucune transaction financière.",

        "- Aucun message commercial envoyé automatiquement.",

        "- Aucun client pr
