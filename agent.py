#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MONEY AI V4 - veille commerciale gratuite pour GitHub Actions."""

import datetime as dt
import html
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

VERSION = "MONEY AI V4"
REPORT = "rapport.md"
TIMEOUT = 18
MAX_DAYS = 30
MAX_OFFERS = 12
MAX_MARKET = 5

# Les recherches restent ouvertes a tous les secteurs hors transport.
QUERIES = {
    "Prestations independantes": [
        '"recherche prestataire" "Suisse"',
        '"mission freelance" "Suisse"',
        '"mandat freelance" "Suisse"',
    ],
    "Sites web et informatique": [
        '"recherche développeur freelance" "Suisse"',
        '"mission création site web" "Suisse"',
    ],
    "Design et marketing": [
        '"recherche graphiste freelance" "Suisse"',
        '"mission marketing digital" "Suisse"',
    ],
    "Administration et Excel": [
        '"mission assistance administrative" "Suisse"',
        '"recherche expert Excel" "Suisse"',
    ],
    "IA et automatisation": [
        '"recherche prestataire automatisation" "Suisse"',
        '"mission intelligence artificielle" "Suisse"',
    ],
    "Immobilier, formation et autres": [
        '"mandat indépendant immobilier" "Suisse"',
        '"mission création formation" "Suisse"',
        '"appel offres prestation" "Vaud"',
    ],
}

TRANSPORT = (
    "transport", "transports", "transporteur", "logistique",
    "chauffeur", "camion", "poids lourd", "disponent",
    "livraison de marchandises",
)

# Un titre doit contenir un signal d'achat de prestation.
OFFER_PHRASES = (
    "recherche prestataire", "cherche prestataire", "recherche freelance",
    "cherche freelance", "mission freelance", "mandat freelance",
    "appel d'offres", "appel à candidatures", "recherche consultant",
    "cherche consultant", "recherche graphiste", "recherche développeur",
    "recrute un freelance", "prestataire recherché",
    "mandat à pourvoir", "mission rémunérée",
)

# Signaux insuffisants seuls : "mission", "marché", "entreprise".
IRRELEVANT = (
    "mission spatiale", "mission bepic", "mission vers", "mission lunaire",
    "mission sur mars", "mission diplomatique", "mission humanitaire",
    "mission scientifique", "mission militaire", "mission religieuse",
    "notre sélection", "les meilleurs", "top 10", "comparatif pc",
    "horoscope", "épiphanie", "cyberattaques explosent",
)

PAY_RE = re.compile(
    r"(?<!\w)(?:CHF|Fr\.?|EUR|€)\s?\d[\d'’., ]{0,12}"
    r"|(?<!\w)\d[\d'’., ]{0,12}\s?(?:CHF|EUR|€)(?!\w)",
    re.IGNORECASE,
)


def normalize(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", text or ""))).strip()


def markdown(text):
    return re.sub(r"([\\`*_{}\[\]()#+.!|>])", r"\\\1", normalize(text))


def publication_date(value):
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc)
    except (ValueError, TypeError, IndexError):
        return None


def fetch_rss(query):
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({
        "q": query, "hl": "fr", "gl": "CH", "ceid": "CH:fr"
    })
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        content = response.read(1_500_000)
    root = ET.fromstring(content)
    for item in root.findall("./channel/item")[:15]:
        title = normalize(item.findtext("title"))
        link = normalize(item.findtext("link"))
        description = normalize(item.findtext("description"))
        published = publication_date(item.findtext("pubDate"))
        if title and link.startswith("https://"):
            yield {"title": title, "link": link, "description": description,
                   "published": published}


def assess(item):
    title = item["title"].casefold()
    if any(word in title for word in TRANSPORT + IRRELEVANT):
        return None
    published = item["published"]
    if published is None:
        return None  # pas de date fiable : ne pas annoncer une offre recente
    age = (dt.datetime.now(dt.timezone.utc) - published).days
    if age < 0 or age > MAX_DAYS:
        return None
    matched = [phrase for phrase in OFFER_PHRASES if phrase in title]
    location = any(word in title for word in (
        "suisse", "vaud", "lausanne", "genève", "romandie", "fribourg",
        "neuchâtel", "valais", "télétravail", "remote"))
    # Ces scores sont des indicateurs textuels, jamais des estimations de profit.
    score = (12 if matched else 0) + (4 if location else 0) + (3 if age <= 7 else 0)
    return {"kind": "Annonce potentielle" if matched else "Information de marché",
            "score": score, "age": age, "pay": PAY_RE.findall(item["title"])}


def report_entry(number, item):
    pay = ", ".join(item["assessment"]["pay"]) or "Non indiquée dans le titre"
    return [
        f'### {number}. {markdown(item["title"])}', "",
        f'- **Catégorie :** {markdown(item["category"])}',
        f'- **Type :** {item["assessment"]["kind"]}, non vérifié',
        f'- **Indice textuel :** {item["assessment"]["score"]}',
        f'- **Âge du flux :** {item["assessment"]["age"]} jour(s)',
        f'- **Montant cité dans le titre :** {markdown(pay)}',
        f'- **Source :** [Ouvrir l’article]({item["link"]})',
        '- **À vérifier :** annonce encore ouverte, identité du client, rémunération, conditions et faisabilité à 0 CHF.',
        '- **Proposition à préparer :** décrire une prestation précise répondant au besoin, après lecture de la source.',
        "",
    ]


def main():
    offers, market, errors, seen = [], [], [], set()
    for category, queries in QUERIES.items():
        for query in queries:
            try:
                for item in fetch_rss(query):
                    key = re.sub(r"\W+", "", item["title"].casefold())
                    if not key or key in seen:
                        continue
                    assessment = assess(item)
                    if assessment is None:
                        continue
                    seen.add(key)
                    item.update(category=category, assessment=assessment)
                    if assessment["kind"] == "Annonce potentielle":
                        offers.append(item)
                    else:
                        market.append(item)
            except (OSError, ValueError, ET.ParseError) as exc:
                errors.append(f"{category} : {type(exc).__name__}")
            time.sleep(0.2)
    offers.sort(key=lambda x: (-x["assessment"]["score"], x["title"]))
    market.sort(key=lambda x: (-x["assessment"]["score"], x["title"]))
    offers = offers[:MAX_OFFERS]
    market = market[:MAX_MARKET]
    today = dt.datetime.now(dt.timezone.utc).strftime("%d/%m/%Y")
    lines = [f"# {VERSION} | {today}", "",
             "**Budget : 0 CHF | Transport exclu | Aucune transaction automatique**", "",
             "Ce rapport est une veille de liens d’actualité, pas une base d’offres vérifiées.",
             "Un titre ne prouve ni qu’un mandat est ouvert ni qu’un client paiera.", "",
             f"## Annonces commerciales potentielles ({len(offers)})", ""]
    if not offers:
        lines += ["Aucune annonce répondant aux critères stricts aujourd’hui.", ""]
    for i, item in enumerate(offers, 1):
        lines.extend(report_entry(i, item))
    lines += [f"## Informations de marché ({len(market)})", "",
              "Ces articles ne sont pas des offres de travail.", ""]
    for i, item in enumerate(market, 1):
        lines.extend(report_entry(i, item))
    if not market:
        lines += ["Aucun article de marché retenu.", ""]
    lines += ["## Vérifications avant toute activité", "",
              "1. Ouvrir l’annonce originale et vérifier sa date et sa disponibilité.",
              "2. Vérifier que le client et ses coordonnées sont authentiques.",
              "3. Confirmer le budget, les conditions et la prestation attendue.",
              "4. Ne rien payer, ne pas transmettre de données sensibles, ne pas envoyer de messages en masse.",
              "5. Vérifier les obligations fiscales et sociales suisses.", ""]
    if errors:
        lines += ["## Sources indisponibles", ""] + ["- " + markdown(e) for e in errors] + [""]
    Path(REPORT).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{VERSION} : {len(offers)} annonces potentielles, {len(market)} informations de marché, {len(errors)} erreurs")


if __name__ == "__main__":
    main()
