#!/usr/bin/env python3
"""MONEY AI V2: veille gratuite, sans API payante ni action commerciale automatique."""
import datetime as dt
import html
import pathlib
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

SEARCHES = {
    "Automatisation pour PME": '"PME" "automatisation" "Suisse" besoins',
    "Sites web pour indépendants": '"indépendants" "site internet" "Suisse" besoins',
    "Produits numériques": '"modèles" "Excel" "vente" "Suisse"',
    "Services de contenu": '"PME" "création de contenu" "Suisse"',
    "Assistants IA pour entreprises": '"petites entreprises" "intelligence artificielle" "Suisse"',
}
EXCLUDE = ('transport', 'logistique', 'camion', 'chauffeur')
SIGNALS = ('suisse', 'vaud', 'lausanne', 'genève', 'romandie', 'pme', 'indépendant',
           'besoin', 'demande', 'client', 'entreprise', 'automatisation', 'numérique')
WEAK = ('prévision', 'classement', 'top 10', 'idées de business', 'marché mondial')
MAX_ITEMS_PER_QUERY = 18


def fetch(query):
    params = urllib.parse.urlencode({'q': query, 'hl': 'fr', 'gl': 'CH', 'ceid': 'CH:fr'})
    request = urllib.request.Request('https://news.google.com/rss/search?' + params,
                                     headers={'User-Agent': 'Mozilla/5.0 (compatible; MoneyAIV2/1.0)'})
    with urllib.request.urlopen(request, timeout=25) as response:
        raw = response.read(1_500_000)
    root = ET.fromstring(raw)
    for item in root.findall('./channel/item')[:MAX_ITEMS_PER_QUERY]:
        title = html.unescape(item.findtext('title') or '').strip()
        link = (item.findtext('link') or '').strip()
        date = (item.findtext('pubDate') or '').strip()
        if title and link.startswith('https://'):
            yield title, link, date


def score_title(title):
    lower = title.casefold()
    if any(word in lower for word in EXCLUDE):
        return None
    score = sum(2 for word in SIGNALS if word in lower)
    score -= sum(2 for word in WEAK if word in lower)
    return score if score >= 2 else None


def safe_md(text):
    return re.sub(r'([\\`*_{}\[\]()#+.!|>])', r'\\\1', text).replace('\n', ' ')


def main():
    found, errors = [], []
    seen = set()
    for category, query in SEARCHES.items():
        try:
            for title, link, pubdate in fetch(query):
                score = score_title(title)
                key = re.sub(r'\W+', '', title.casefold())
                if score is None or key in seen:
                    continue
                seen.add(key)
                found.append((score, category, title, link, pubdate))
        except (OSError, ValueError, ET.ParseError) as error:
            errors.append(f'{category}: {type(error).__name__}')
    found.sort(key=lambda row: (-row[0], row[1], row[2]))
    today = dt.datetime.now(dt.timezone.utc).strftime('%d/%m/%Y')
    lines = [f'# MONEY AI V2 | Rapport du {today}', '',
             '**Budget : 0 CHF | Seul le secteur du transport est exclu | Veille automatique uniquement**', '',
             '## Les 5 pistes à examiner', '',
             '> Ce classement est un indice de pertinence textuelle, PAS une preuve de demande, de rentabilité ou de revenu.', '']
    for rank, (score, category, title, link, date) in enumerate(found[:5], 1):
        lines += [f'### {rank}. {safe_md(title)}', '',
                  f'- **Catégorie :** {category}',
                  f'- **Indice de pertinence :** {score} (score heuristique, non financier)',
                  f'- **Article à vérifier :** [Consulter la source]({link})',
                  f'- **Date annoncée par le flux :** {safe_md(date) if date else "Non indiquée"}',
                  '- **Test gratuit :** contacter personnellement quelques clients potentiels avec leur accord pour vérifier leur besoin.',
                  '- **Validation requise :** vérifier la source, les droits, la concurrence et le prix accepté avant de vendre.', '']
    if not found:
        lines += ['Aucune piste suffisamment pertinente trouvée aujourd’hui. Ne pas inventer de résultats.', '']
    lines += ['## Autres articles filtrés comme potentiellement pertinents', '']
    for score, category, title, link, _ in found[5:15]:
        lines.append(f'- [{safe_md(title)}]({link}) | {category} | indice {score}')
    if len(found) <= 5:
        lines.append('Aucun autre article retenu.')
    lines += ['', '## Contrôle des risques', '',
              '- Aucun revenu n’est garanti ou calculable à partir de ces articles.',
              '- Aucune dépense, prospection de masse, publication commerciale ou transaction automatique. Les secteurs financiers et autres restent inclus dans la veille, sans recommandations d’investissement.',
              '- Vérifier les règles suisses applicables avant toute activité indépendante.',
              '- Les flux RSS peuvent contenir des informations hors sujet ou indisponibles.', '']
    if errors:
        lines += ['## Sources temporairement inaccessibles', ''] + ['- ' + e for e in errors] + ['']
    pathlib.Path('rapport.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f'MONEY AI V2 : {len(found)} pistes filtrées, {len(errors)} sources en erreur. Rapport enregistré.')


if __name__ == '__main__':
    main()
