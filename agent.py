import urllib.request, urllib.parse, xml.etree.ElementTree as ET, datetime, re, pathlib, html
QUERIES = ["besoins PME automatisation tâches administratives", "marché modèles numériques vente en ligne", "petites entreprises création site internet demande", "opportunités freelance création contenu Suisse"]
EXCLUSIONS = ("transport", "logistique", "chauffeur", "camion", "crypto", "trading", "pari sportif")
KEYWORDS = ("demande", "entreprise", "marché", "besoin", "croissance", "outil", "automatisation", "freelance", "numérique")
items=[]
for q in QUERIES:
    url='https://news.google.com/rss/search?'+urllib.parse.urlencode({'q':q,'hl':'fr','gl':'CH','ceid':'CH:fr'})
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 MONEY-AI-research/1.0'})
        with urllib.request.urlopen(req,timeout=20) as response: data=response.read(1500000)
        for entry in ET.fromstring(data).findall('.//item')[:12]:
            title=html.unescape(entry.findtext('title') or '').strip()
            link=entry.findtext('link') or ''
            if not title or any(word in title.lower() for word in EXCLUSIONS): continue
            score=sum(1 for w in KEYWORDS if w in title.lower())
            items.append((score,title,link,q))
    except Exception as e: print('Source inaccessible pour',q,':',str(e)[:150])
seen=set(); unique=[]
for row in sorted(items,reverse=True):
    key=re.sub(r'[^a-z0-9]','',row[1].lower())[:80]
    if key not in seen: seen.add(key); unique.append(row)
now=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d')
lines=['# MONEY AI : veille du '+now,'','**Statut : veille documentaire automatisée, pas de ventes ni de revenus garantis.**','','Les scores indiquent seulement la présence de mots-clés. Vérifier chaque source, la demande réelle, les coûts et les droits avant de lancer une activité.','','## Pistes à examiner','']
if not unique: lines+=['Aucun résultat récupéré aujourd’hui. Vérifier les journaux GitHub Actions.','']
for score,title,link,q in unique[:20]:
    safe=title.replace('[','\[').replace(']','\]')
    lines += [f'- **{safe}** (indice lexical {score}) : {link}  ',f'  - Recherche : {q}. Action : vérifier si un client paierait réellement pour une solution.']
lines+=['','## Contrôles avant toute commercialisation','','- Vérifier les besoins auprès de clients potentiels.','- Estimer coûts, temps et concurrence.','- Ne pas envoyer de messages non sollicités en masse.','- Ne pas acheter de publicité ou souscrire à un service sans validation.','- Vérifier les obligations fiscales et sociales suisses.']
pathlib.Path('rapport.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print('Rapport généré :',len(unique),'résultats uniques')
