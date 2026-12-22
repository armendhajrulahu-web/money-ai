#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MONEY AI V5 : annonces reelles, sans cle API ni depense."""
import datetime as dt
import html
import json
import re
import urllib.request
from pathlib import Path

VERSION = "MONEY AI V5"
REPORT = "rapport.md"
MAX_AGE_DAYS = 45
MAX_RESULTS = 25
TIMEOUT = 25
EXCLUDED = ("transport", "logistique", "chauffeur", "camion", "poids lourd", "disponent", "livreur")
REMOTE_LOCATIONS = ("worldwide", "anywhere", "global", "europe", "eu", "switzerland", "suisse", "remote - worldwide")
SKILLS = ("freelance", "contract", "consultant", "design", "marketing", "writing", "content", "web", "software", "data", "excel", "finance", "sales", "support", "administration", "assistant", "education", "ai", "automation", "immobilier")


def clean(value):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(value or "")))).strip()


def md(value):
    return re.sub(r"([\\`*_{}\[\]()#+.!|>])", r"\\\1", clean(value))


def get_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (MONEY-AI-V5)"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.load(response)


def parse_date(value):
    try:
        if isinstance(value, (int, float)):
            return dt.datetime.fromtimestamp(value, tz=dt.timezone.utc)
        return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00")).replace(tzinfo=dt.timezone.utc) if dt.datetime.fromisoformat(str(value).replace("Z", "+00:00")).tzinfo is None else dt.datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(dt.timezone.utc)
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
    age = (dt.datetime.now(dt.timezone.utc) - date).days
    if age < 0 or age > MAX_AGE_DAYS:
        return False
    location = item["location"].casefold()
    # Pas d'affirmation d'eligibilite pour un poste reserve a un autre pays.
    if item["source"] == "Remotive":
        if not any(word in location for word in REMOTE_LOCATIONS):
            return False
    else:
        if not ("switzerland" in location or "suisse" in location or
                "lausanne" in location or "geneva" in location or "genève" in location or
                "zurich" in location or "zürich" in location or "vaud" in location or
                (item["remote"] and any(word in location for word in REMOTE_LOCATIONS))):
            return False
    item["age"] = age
    return True


def remotive():
    payload = get_json("https://remotive.com/api/remote-jobs?limit=300")
    for row in payload.get("jobs", []):
        yield {
            "source": "Remotive", "title": clean(row.get("title")),
            "company": clean(row.get("company_name")),
            "location": clean(row.get("candidate_required_location")),
            "url": row.get("url") or "", "date": row.get("publication_date"),
            "salary": clean(row.get("salary")), "type": clean(row.get("job_type")),
            "remote": True,
        }


def arbeitnow():
    payload = get_json("https://www.arbeitnow.com/api/job-board-api")
    for row in payload.get("data", []):
        yield {
            "source": "Arbeitnow", "title": clean(row.get("title")),
            "company": clean(row.get("company_name")),
            "location": clean(row.get("location")),
            "url": row.get("url") or "", "date": row.get("created_at"),
            "salary": "", "type": ", ".join(map(str, row.get("job_types") or [])),
            "remote": bool(row.get("remote")),
        }


def classify(item):
    text = (item["title"] + " " + item["type"]).casefold()
    if any(word in text for word in ("freelance", "contract", "contractor", "consultant", "mandat", "indépendant")):
        return "Mission/contrat potentiel"
    return "Emploi ou autre contrat (pas une mission indépendante confirmée)"


def score(item):
    text = (item["title"] + " " + item["type"]).casefold()
    points = 10 if classify(item).startswith("Mission") else 3
    points += sum(1 for skill in SKILLS if skill in text)
    points += 3 if item["age"] <= 7 else 0
    points += 1 if item["salary"] else 0
    return points


def main():
    results, errors, seen = [], [], set()
    for source, reader in (("Remotive", remotive), ("Arbeitnow", arbeitnow)):
        try:
            for item in reader():
                if not item["title"] or not eligible(item):
                    continue
                key = (item["source"], item["url"])
                if key in seen:
                    continue
                seen.add(key)
                item["classification"] = classify(item)
                item["score"] = score(item)
                results.append(item)
        except (OSError, ValueError, json.JSONDecodeError, TypeError, KeyError) as exc:
            errors.append(f"{source}: {type(exc).__name__}: {str(exc)[:100]}")
    results.sort(key=lambda x: (-x["score"], x["age"], x["title"]))
    results = results[:MAX_RESULTS]
    today = dt.datetime.now(dt.timezone.utc).strftime("%d/%m/%Y")
    lines = [f"# {VERSION} | {today}", "",
             "**Budget : 0 CHF | Transport exclu | Aucune transaction automatique**", "",
             "Les offres proviennent de plateformes publiques. Leur disponibilite, leur remuneration et l'eligibilite depuis la Suisse doivent etre confirmees sur le site d'origine.", "",
             f"## {len(results)} annonces a examiner", ""]
    if not results:
        lines += ["Aucune annonce ne repond aux filtres aujourd'hui. Consultez les erreurs eventuelles ci-dessous.", ""]
    for i, item in enumerate(results, 1):
        lines += [f'### {i}. {md(item["title"])}', "",
                  f'- **Entreprise :** {md(item["company"] or "Non indiquee")}',
                  f'- **Source :** {item["source"]}',
                  f'- **Localisation annoncee :** {md(item["location"] or "Non indiquee")}',
                  f'- **Type :** {md(item["classification"])}',
                  f'- **Contrat indique :** {md(item["type"] or "Non precise")}',
                  f'- **Remuneration annoncee :** {md(item["salary"] or "Non indiquee")}',
                  f'- **Anciennete :** {item["age"]} jour(s)',
                  f'- **Indice de pertinence (non financier) :** {item["score"]}',
                  f'- **Consulter et verifier :** [Annonce sur {item["source"]}]({item["url"]})',
                  '- **Action proposee :** verifier les conditions et preparer une candidature ou une offre personnalisee, sans envoi automatique.', ""]
    lines += ["## Limites et securite", "",
              "- Une annonce publiee n'est pas une vente ni un revenu garanti.",
              "- Les postes salaries sont distingues des contrats potentiels; aucune mission independante n'est certifiee.",
              "- Les restrictions de pays, visas et autorisations doivent etre verifiees dans l'annonce complete.",
              "- Ne pas payer pour postuler et ne pas transmettre de donnees sensibles sans verification.",
              "- Respecter les obligations suisses applicables aux revenus.", ""]
    if errors:
        lines += ["## Erreurs de sources", ""] + ["- " + md(e) for e in errors] + [""]
    Path("rapport.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{VERSION}: {len(results)} annonces retenues; {len(errors)} erreur(s).")


if __name__ == "__main__":
    main()
