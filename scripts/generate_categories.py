#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Génère des pages catégories statiques (SEO) à partir de data/catalog.json,
sur le modèle des pages existantes (categories/gaming.html, etc.).

Chaque page liste : les contenus analysés par MediaCritic (en avant), puis
le reste des contenus de la catégorie (cap 80), avec un texte d'intro, une
FAQ et un JSON-LD ItemList. Le CSS/nav/footer sont repris d'une page modèle.

Usage : python scripts/generate_categories.py
"""
import json, re, html, subprocess, sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent.parent
CATALOG = ROOT / "data" / "catalog.json"
CONTENT = ROOT / "data" / "content"
OUT = ROOT / "categories"
BASE = "https://www.mediacritic.fr"
GA = "G-3W2VTTEWG8"
# Calcule, jamais fige : la valeur en dur affichait encore « juin 2026 » fin
# aout. Une page d annuaire qui se declare perimee perd la confiance du
# lecteur et le signal de fraicheur.
_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet",
         "août", "septembre", "octobre", "novembre", "décembre")
_aujourdhui = date.today()
MONTH = f"{_MOIS[_aujourdhui.month - 1]} {_aujourdhui.year}"
MAX_OTHERS = 80

# CSS partagé : extrait d'une page modèle (déterministe, via git)
_model = subprocess.run(
    ["git", "show", "HEAD:categories/gaming.html"],
    cwd=ROOT, capture_output=True, text=True, encoding="utf-8"
).stdout
CSS = re.search(r"<style>.*?</style>", _model, re.DOTALL).group(0)

# En-tete, pied de page et regles mobiles : charte.py + assets/mc.css.
sys.path.insert(0, str(Path(__file__).parent))
from charte import src_vignette, appliquer as charte_appliquer  # noqa: E402
import droits  # noqa: E402
import reponses  # noqa: E402

BURGER_BTN = ('<button class="nav-burger" aria-label="Ouvrir le menu" aria-expanded="false" '
              'onclick="var l=document.querySelector(\'.nav-links\');l.classList.toggle(\'open\');'
              'this.setAttribute(\'aria-expanded\',l.classList.contains(\'open\'));">☰</button>')

BURGER_CSS = """<style>/* mc-burger : menu mobile */
.nav-burger{display:none;background:none;border:1px solid rgba(255,255,255,.15);color:inherit;font-size:1.05rem;line-height:1;padding:6px 11px;border-radius:8px;cursor:pointer}
@media(max-width:640px){
.nav-burger{display:block}
.nav-links{display:none;position:absolute;top:100%;left:0;right:0;background:rgba(6,11,20,.98);backdrop-filter:blur(20px);border-bottom:1px solid rgba(255,255,255,.08);flex-direction:column;align-items:stretch;padding:10px 16px 14px;gap:4px;z-index:400}
.nav-links.open{display:flex}
.nav-links a{padding:10px 12px;font-size:.92rem}
}</style>"""

TOP_CSS = """<style>/* mc-top : classement de categorie */
.top-list{list-style:none;counter-reset:none;display:flex;flex-direction:column;gap:2px;margin:0;padding:0}
.top-item{display:flex;align-items:center;gap:14px;padding:9px 12px;border-radius:10px;transition:background .15s}
.top-item:hover{background:rgba(255,255,255,.04)}
.top-rang{flex:0 0 26px;text-align:center;font-weight:700;font-size:.95rem;color:rgba(240,244,250,.35);font-variant-numeric:tabular-nums}
.top-item:nth-child(-n+3) .top-rang{color:#e8622d}
.top-lien{display:flex;align-items:center;gap:12px;flex:1;min-width:0;text-decoration:none;color:inherit}
.top-cover{flex:0 0 44px;height:44px;border-radius:8px;overflow:hidden;background:rgba(255,255,255,.05);display:flex;align-items:center;justify-content:center}
.top-cover img{width:100%;height:100%;object-fit:cover;display:block}
.top-ph{font-size:.75rem;font-weight:700;color:rgba(240,244,250,.4)}
.top-txt{min-width:0;display:flex;flex-direction:column;gap:2px}
.top-titre{font-weight:600;font-size:.94rem;line-height:1.25;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.top-auteur{font-size:.78rem;color:rgba(240,244,250,.45);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.top-val{flex:0 0 auto;text-align:right;font-weight:700;font-size:1rem;font-variant-numeric:tabular-nums}
.top-leg{display:block;font-weight:400;font-size:.7rem;color:rgba(240,244,250,.4)}
.top-mc{display:inline-block;margin-left:7px;font-size:.7rem;font-weight:700;color:#e8622d;vertical-align:middle}
.top-note{font-size:.82rem;color:rgba(240,244,250,.5);margin:-4px 0 14px}
@media(max-width:640px){
.top-item{gap:10px;padding:8px 6px}
.top-cover{flex:0 0 38px;height:38px}
.top-titre{font-size:.88rem}
}</style>"""

def couper(txt, limite=160):
    """Tronque sur une frontiere de mot. La description enumerait jusqu'a cinq
    titres analyses et depassait 160 caracteres sur 8 des 13 pages, donc Google
    la coupait au milieu d'un nom de podcast."""
    txt = " ".join(txt.split())
    if len(txt) <= limite:
        return txt
    bout = txt[:limite - 1]
    esp = bout.rfind(" ")
    return (bout[:esp] if esp > limite * 0.6 else bout).rstrip(" ,;:—-") + "…"


def h(s):
    return html.escape(str(s or ""), quote=True)

# ─── Config des catégories à générer ──────────────────────────────────────────
# slug = nom de fichier ; cats = catégories du catalogue à inclure
CATEGORIES = [
    {
        "slug": "histoire", "cats": ["histoire"], "name": "Histoire", "emoji": "📜",
        "title": "Meilleurs podcasts d'histoire francophones — 2026",
        "h1": "Les meilleurs podcasts d'histoire francophones",
        "lede": "L'histoire est l'une des catégories les plus saturées du podcast francophone — et l'une des plus inégales. Entre les vulgarisateurs YouTube qui passent au podcast, les historiens de métier qui s'essaient au micro et les médias publics qui produisent des séries léchées, comment faire le tri ? MediaCritic a écouté et analysé en détail plusieurs références du genre.",
        "faq": [
            ("Quel est le meilleur podcast d'histoire francophone pour débuter ?", "Pour s'initier, Nota Bene et Quelle Histoire sont accessibles, bien produits, et adoptent un ton vulgarisateur sans être condescendants. Entrez dans l'Histoire offre une approche plus immersive, et C'est plus compliqué que ça pousse plus loin la nuance pour les auditeurs déjà familiers du genre."),
            ("Les podcasts d'histoire sont-ils fiables historiquement ?", "Cela dépend du créateur. Les podcasts d'historiens diplômés (Nota Bene a un comité scientifique, certaines productions Radio France collaborent avec des chercheurs) sont en général solides. Méfiez-vous des podcasts qui ne citent jamais leurs sources."),
        ],
    },
    {
        "slug": "gaming", "cats": ["gaming"], "name": "Gaming", "emoji": "🎮",
        "title": "Meilleurs podcasts et chaînes gaming francophones — 2026",
        "h1": "Les meilleurs podcasts et chaînes YouTube gaming francophones",
        "lede": "Le gaming est la catégorie où l'audio et la vidéo se mélangent le plus : entre les podcasts de discussion long-format, les chaînes YouTube qui font de l'analyse pure, et les hybrides en live sur Twitch reuploadés en podcast, il y a de tout — et beaucoup de redondance. MediaCritic a analysé plusieurs références du paysage français.",
        "faq": [
            ("Quelle est la meilleure chaîne YouTube gaming française ?", "Le Joueur du Grenier reste la référence sans équivalent en termes de longévité (depuis 2009) et d'audience. Mais pour l'analyse pure, des chaînes plus récentes offrent une approche éditoriale différente."),
            ("Comment MediaCritic note-t-il les podcasts gaming ?", "Comme tous les autres : fond (qualité de l'analyse, des sources, des opinions), forme (montage, rythme, son), intentions (clarté du positionnement éditorial). Le format YouTube est traité avec les mêmes critères que le podcast audio."),
        ],
    },
    {
        "slug": "tech", "cats": ["tech", "numerique"], "name": "Tech", "emoji": "💻",
        "title": "Meilleurs podcasts tech francophones — 2026",
        "h1": "Les meilleurs podcasts tech francophones",
        "lede": "Le podcast tech francophone se partage entre trois familles : les podcasts d'actualité (Le Rendez-vous Tech), les podcasts d'opinion (Silicon Carne), et les podcasts métier pour développeurs (IFTTD, Hardisk Stories). MediaCritic a analysé les références de chaque famille.",
        "faq": [
            ("Quel podcast tech écouter pour rester à jour ?", "Pour l'actualité large et grand public, Le Rendez-vous Tech reste la référence. Pour un ton plus tranché et une vraie opinion éditoriale, Silicon Carne. Pour le détail technique côté dev, IFTTD - If This Then Dev."),
            ("MediaCritic est-il un podcast tech ?", "Non. MediaCritic est un podcast de méta-analyse qui décortique d'autres podcasts et chaînes YouTube — toutes catégories confondues. Le tech est l'une des nombreuses verticales qu'on analyse régulièrement."),
        ],
    },
    {
        "slug": "sport", "cats": ["sport", "football", "basket", "nba", "running", "endurance", "fitness"],
        "name": "Sport", "emoji": "🏅",
        "title": "Meilleurs podcasts sport francophones — 2026",
        "h1": "Les meilleurs podcasts sport francophones",
        "lede": "Le podcast sport francophone, c'est encore largement le football. Mais des formats émergent autour du trail, du running, des sports outdoor, et des conversations plus larges sur la performance et la santé sportive. MediaCritic a analysé plusieurs références complémentaires.",
        "faq": [
            ("Quel est le meilleur podcast football en français ?", "L'After Foot (RMC) reste la référence par sa longévité et son audience, mais le format radio peut peser. Pour du long-format plus posé, des podcasts indépendants émergent — le catalogue MediaCritic en référence plusieurs."),
            ("Y a-t-il des podcasts running ou trail à recommander ?", "Oui. SafePace propose un format accessible autour du running. Extraterrien creuse les disciplines d'ultra-endurance avec des interviews approfondies d'athlètes."),
        ],
    },
    {
        "slug": "cuisine-gastronomie", "cats": ["cuisine", "gastronomie"], "name": "Cuisine &amp; gastronomie", "emoji": "🍽️",
        "title": "Meilleurs podcasts cuisine francophones — 2026",
        "h1": "Les meilleurs podcasts cuisine et gastronomie francophones",
        "lede": "La cuisine est la catégorie qui a le plus explosé sur les plateformes audio ces trois dernières années. Entre les chefs qui se lancent, les food writers qui réfléchissent l'alimentation, et les podcasts conversationnels autour de la table, il y a de quoi trier. MediaCritic a décortiqué Chef Otaku (la passion technique) et On va déguster (l'institution France Inter).",
        "faq": [
            ("Quel est le meilleur podcast pour apprendre la cuisine ?", "Pour l'apprentissage technique, les podcasts de chefs comme Chef Otaku sont précieux car ils expliquent les gestes, les choix, les erreurs à éviter. Pour la culture culinaire générale, On va déguster reste une référence — moins technique, plus contextuelle."),
            ("Y a-t-il des podcasts gastronomie indépendants à découvrir ?", "Oui, beaucoup. Le catalogue MediaCritic référence de nombreux podcasts cuisine et gastronomie, incluant des indépendants méconnus mais excellents."),
        ],
    },
    {
        "slug": "true-crime", "cats": ["true crime"], "name": "True Crime", "emoji": "🔍",
        "title": "Meilleurs podcasts true crime francophones — 2026",
        "h1": "Les meilleurs podcasts true crime francophones",
        "lede": "Le true crime est l'un des genres les plus écoutés du podcast francophone : affaires criminelles, disparitions, enquêtes non résolues, profils de tueurs… Voici les podcasts true crime de référence, des grands formats journalistiques aux récits plus intimes.",
        "faq": [
            ("C'est quoi un podcast true crime ?", "Un podcast true crime raconte des affaires criminelles réelles : meurtres, disparitions, enquêtes judiciaires, parfois résolues, parfois non. Le genre mêle journalisme d'investigation, narration immersive et analyse."),
            ("Quels sont les meilleurs podcasts true crime français ?", "Parmi les références francophones, on retrouve des formats produits par de grands médias comme par des indépendants. Les contenus analysés par MediaCritic sont mis en avant en haut de cette page."),
        ],
    },
    {
        "slug": "sciences", "cats": ["sciences", "vulgarisation"], "name": "Sciences", "emoji": "🔬",
        "title": "Meilleurs podcasts de sciences francophones — 2026",
        "h1": "Les meilleurs podcasts sciences et vulgarisation francophones",
        "lede": "Physique, biologie, espace, climat, neurosciences… La vulgarisation scientifique francophone est riche, du grand format pédagogique aux pastilles courtes. Voici les podcasts et chaînes qui rendent la science accessible et passionnante.",
        "faq": [
            ("Quel podcast pour apprendre des sciences ?", "Les podcasts de vulgarisation scientifique permettent de comprendre des sujets complexes sans bagage technique. Cette page référence les meilleurs formats francophones, classés et notés."),
            ("Podcast ou chaîne YouTube pour la science ?", "Les deux : certains créateurs privilégient l'audio long-format, d'autres la vidéo avec schémas et animations. MediaCritic référence et analyse les deux."),
        ],
    },
    {
        "slug": "business", "cats": ["business", "entrepreneuriat", "economie"], "name": "Business", "emoji": "💼",
        "title": "Meilleurs podcasts business et économie francophones — 2026",
        "h1": "Les meilleurs podcasts business et entrepreneuriat francophones",
        "lede": "Entrepreneuriat, finance, stratégie, économie, parcours de fondateurs… Le business est l'une des catégories les plus fournies du podcast francophone. Voici les formats de référence pour apprendre, s'inspirer et décrypter le monde de l'entreprise.",
        "faq": [
            ("Quel podcast pour entreprendre ?", "Les podcasts d'entrepreneuriat partagent des parcours, des méthodes et des retours d'expérience de fondateurs et dirigeants. Cette page liste les meilleurs formats francophones."),
            ("Quels podcasts pour comprendre l'économie ?", "Plusieurs podcasts décryptent l'actualité économique et financière de façon accessible. Les contenus analysés par MediaCritic sont signalés en haut de page."),
        ],
    },
    {
        "slug": "cinema-series", "cats": ["cinema", "series"], "name": "Cinéma & séries", "emoji": "🎬",
        # Vague 1 SEO (07/11/2026) : « podcast cinema critique » = 3 171
        # affichages en 3 mois, position 28, 0 clic. Le titre, le H1, le
        # chapo et la FAQ nomment desormais la critique de films et de series.
        # 19/12/2026 : malgre la vague 1, la page restait 27e (1 965 affichages
        # en 3 mois, 0 clic) : elle listait 797 contenus cinema sans dire
        # lesquels font de la CRITIQUE. Section « focus » : les emissions dont
        # la presentation parle de critique/avis/analyse de films ou de series.
        "focus": {"critique": r"\b(critiques?|chroniques?|avis|review|décortiqu\w*|analys\w*|cinéphil\w*|débat\w*)\b",
                  "sujet": r"\b(films?|cinéma|ciné|séries?|7e art)\b",
                  # Retirees par decision de l'utilisateur (19/12/2026) : hors sujet.
                  "exclure": {"documents-rares-inedits-ii", "wendy-garner"},
                  "h2_podcasts": "Les podcasts de critique cinéma et séries",
                  "h2_youtube": "Les chaînes YouTube de critique de films",
                  "intro": "Parmi les {total} contenus de la catégorie, ceux qui se présentent eux-mêmes comme de la critique, de l'analyse ou du débat sur les films et les séries. Classés par audience : nombre d'avis Apple Podcasts pour les podcasts, abonnés pour les chaînes."},
        "title": "Podcasts cinéma et séries : critiques et classement 2026",
        "h1": "Les meilleurs podcasts de critique cinéma et séries",
        "lede": "Critiques de films et de séries, débats sur les sorties de la semaine, analyses de fond, histoire du 7e art et coulisses de tournage… Voici les podcasts et chaînes YouTube francophones de critique cinéma, classés par note et par audience, avec ceux que MediaCritic a lui-même critiqués.",
        "faq": [
            ("Quel est le meilleur podcast de critique cinéma ?", "Tout dépend du ton recherché. Les plus suivis sont classés ici par note Apple Podcasts et par nombre d'avis ; ceux que MediaCritic a analysés en détail, comme 2 Heures De Perdues ou BlockBusters, portent notre note sur 10 et renvoient vers notre critique complète."),
            ("Quel podcast pour les amateurs de cinéma ?", "Du débat critique à l'analyse de fond, les podcasts cinéma francophones couvrent tous les styles : critique des sorties, cinéma de genre, nanars, histoire du cinéma, entretiens avec des réalisateurs. Cette page les référence tous, avec le badge MediaCritic pour ceux que nous avons analysés."),
            ("Existe-t-il des podcasts de critique de séries ?", "Oui, de nombreux formats suivent l'actualité des séries, critiquent les sorties des plateformes et reviennent sur les classiques. Ils sont référencés sur cette page avec le cinéma."),
            ("Podcast ou chaîne YouTube pour la critique de films ?", "Les deux formats sont représentés ici : les podcasts pour l'écoute en mobilité, les chaînes YouTube pour les analyses illustrées par les images des films."),
        ],
    },
    {
        "slug": "culture-societe", "cats": ["culture", "societe"], "name": "Culture & société", "emoji": "🌍",
        "title": "Meilleurs podcasts culture et société francophones — 2026",
        "h1": "Les meilleurs podcasts culture et société francophones",
        "lede": "Idées, débats, faits de société, philosophie, arts… La culture et la société forment la catégorie la plus vaste du podcast francophone. Voici une sélection des formats qui éclairent le monde et nourrissent la réflexion.",
        "faq": [
            ("Quels sont les meilleurs podcasts de société ?", "Les podcasts culture et société abordent les grandes questions contemporaines avec recul et profondeur. Cette page met en avant les références francophones."),
            ("Podcast culture : par où commencer ?", "Commencez par les contenus analysés par MediaCritic, signalés en haut de page, puis explorez le reste du catalogue référencé."),
        ],
    },
    {
        "slug": "musique", "cats": ["musique"], "name": "Musique", "emoji": "🎵",
        "title": "Meilleurs podcasts musique francophones — 2026",
        "h1": "Les meilleurs podcasts musique francophones",
        "lede": "Histoire des genres, portraits d'artistes, décryptage de morceaux, actualité musicale… Voici les podcasts et chaînes francophones pour les mélomanes, du rap au classique en passant par la pop et l'électro.",
        "faq": [
            ("Quel podcast pour les passionnés de musique ?", "Les podcasts musique vont du documentaire sonore au talk entre passionnés. Cette page référence les meilleurs formats francophones, notés et classés."),
            ("Des podcasts sur un genre musical précis ?", "Oui, beaucoup se spécialisent (rap, jazz, électro, classique…). Utilisez le catalogue complet pour affiner par thème."),
        ],
    },
    {
        "slug": "humour", "cats": ["humour", "comedie"], "name": "Humour", "emoji": "😄",
        "title": "Meilleurs podcasts et chaînes humour francophones — 2026",
        "h1": "Les meilleurs podcasts et chaînes humour francophones",
        "lede": "Stand-up, talk décalés, sketchs, comédie… L'humour est partout dans le podcast et sur YouTube francophone. Voici les formats qui font rire, du grand n'importe quoi assumé à la satire fine.",
        "faq": [
            ("Quel podcast humour écouter ?", "Des talks délirants aux formats plus écrits, l'humour francophone est très riche en podcast comme sur YouTube. Cette page liste les références."),
            ("Podcast ou chaîne YouTube pour l'humour ?", "Les deux formats sont représentés ici. Les contenus analysés par MediaCritic apparaissent en premier."),
        ],
    },
    {
        "slug": "voyage", "cats": ["voyage"], "name": "Voyage", "emoji": "🌍",
        "title": "Meilleurs podcasts de voyage francophones — 2026",
        "h1": "Les meilleurs podcasts de voyage francophones",
        "lede": "Récits d'aventure, carnets de route, conseils pratiques, portraits de grands voyageurs… Le voyage est l'une des catégories les plus vivantes du podcast francophone, et l'une des plus inégales : entre le journal de bord bricolé et le documentaire sonore ciselé, l'écart est immense. Voici les formats qui donnent vraiment envie de partir.",
        "faq": [
            ("Quel podcast de voyage écouter avant de partir ?", "Selon ce que vous cherchez : les podcasts de récit racontent une aventure de bout en bout, les formats pratiques préparent un itinéraire précis. Cette page référence les deux familles, notées et classées."),
            ("Des podcasts sur une destination précise ?", "Beaucoup se consacrent à une région ou à un type de voyage (randonnée, tour du monde, voyage en famille…). Le catalogue complet permet d'affiner."),
        ],
    },
]

# « Desirs & intimite » (16/11/2026) : DISCRETE, absente de ALL_PAGES (les
# autres categories n'y renvoient pas), du menu et de l'accueil. Membres :
# champ « desirs » du catalogue, pose par generate_fiches (scripts/desirs.py).
DESIRS_CFG = {
    "slug": "podcasts-erotiques", "cats": [], "desirs": True, "max": 400,
    "name": "Désirs & intimité", "emoji": "🌙", "nom_top": "sur le désir et l'intimité",
    "title": "Podcasts érotiques et audio sensuel : notre sélection",
    "h1": "Désirs & intimité : podcasts érotiques et audio sensuel",
    "desc": ("Podcasts érotiques, audio sensuel et sexualité : {total} podcasts francophones "
             "référencés, notés et classés par MediaCritic. Réservé aux adultes."),
    "lede": ("Réservé aux adultes. Lectures érotiques, récits sensuels à écouter au casque, "
             "émissions de sexologues, témoignages et conversations sans tabou sur le désir et "
             "le couple : voici les podcasts francophones qui parlent d'intimité, triés et notés. "
             "Aucune image explicite ici, seulement des voix."),
    "sections": [("fictions", "Fictions & lectures érotiques"),
                 ("sexualite", "Sexualité, couple & désir"),
                 ("tantra", "Tantra & intimité")],
    "faq": [
        ("Qu'est-ce que le « sex audio » ?",
         "L'expression désigne les contenus audio à caractère érotique : histoires, lectures "
         "et fictions sonores à écouter au casque. Contrairement à la vidéo, l'audio laisse "
         "toute la place à l'imaginaire. Les podcasts de la section « Fictions & lectures "
         "érotiques » en sont la version francophone, gratuite sur les plateformes d'écoute."),
        ("Où écouter des histoires érotiques audio en français ?",
         "Hot Stories, Les lectures érotiques de Charlie, Le Verrou et Les chemins de désir "
         "(ARTE Radio) proposent des récits et des lectures à écouter sur Apple Podcasts, "
         "Spotify ou Deezer. Chaque fiche de cette page donne les liens d'écoute."),
        ("Qu'est-ce qu'un podcast érotique ?",
         "Un récit ou une lecture à caractère sensuel, pensé pour l'écoute : nouvelles "
         "érotiques, fictions audio, textes littéraires lus par des voix choisies. L'audio "
         "laisse toute la place à l'imaginaire, sans image."),
        ("Quels podcasts écouter pour parler de sexualité sans tabou ?",
         "Les émissions animées par des sexologues ou des thérapeutes de couple répondent "
         "aux questions concrètes ; les podcasts de témoignages racontent des expériences "
         "vécues. Cette page les réunit dans la section « Sexualité, couple & désir »."),
        ("Quels podcasts sont animés par des sexologues ?",
         "Lovecare, de Thérèse Hargot, sexologue et thérapeute de couple, ouvre la porte de "
         "son cabinet ; Apéro Sexo est animé par une professionnelle en sexologie. Tous deux "
         "figurent dans la section « Sexualité, couple & désir »."),
    ],
}

# Liens croisés : toutes les pages catégories (existantes + nouvelles)
ALL_PAGES = [
    ("histoire", "Histoire"), ("gaming", "Gaming"), ("tech", "Tech"),
    ("sport", "Sport"), ("cuisine-gastronomie", "Cuisine &amp; gastronomie"),
    ("true-crime", "True Crime"), ("sciences", "Sciences"), ("business", "Business"),
    ("cinema-series", "Cinéma &amp; séries"), ("culture-societe", "Culture &amp; société"),
    ("musique", "Musique"), ("humour", "Humour"), ("voyage", "Voyage"),
]

def card(item):
    cls = "c-card mc" if item.get("hasMediacritic") else "c-card"
    slug = item["slug"]
    img = item.get("image")
    if img:
        cover = f'<div class="card-cover"><img {src_vignette(img)} alt="{h(item.get("title"))}" loading="lazy" decoding="async"></div>'
    else:
        emoji = "📺" if item.get("type") == "youtube" else "🎙️"
        cover = f'<div class="card-cover"><div class="card-cover-ph">{emoji}</div></div>'
    badge = ""
    if item.get("hasMediacritic") and item.get("mcEpisode"):
        badge = f'<span class="mc-badge">MC Ép.{item["mcEpisode"]}</span>'
    cover = cover.replace("</div>", badge + "</div>", 1) if badge else cover
    cat0 = h((item.get("categories") or [""])[0])
    author = f'<div class="card-author">{h(item.get("author"))}</div>' if item.get("author") else ""
    return (f'<a class="{cls}" href="../fiches/{h(slug)}.html">{cover}'
            f'<div class="card-body"><div class="card-title">{h(item.get("title"))}</div>'
            f'{author}<div class="card-meta"><span class="card-cat">{cat0}</span></div></div></a>')

def sort_key(x):
    return (1 if x.get("rating") else 0, x.get("rating") or 0,
            x.get("subscribers") or 0, x.get("ratingCount") or 0)


# ── Top 10 de la catégorie ────────────────────────────────────────────────
# Le tri par note brute était intenable : le haut de « voyage » affichait six
# podcasts à 5,0 sur 74 avis pendant que Les Baladeurs (4,9 sur 3 443) n'y
# figurait pas. Un plancher d'avis + une moyenne bayésienne corrigent ça.
# Le plancher est adaptatif : 200 partout où c'est possible, sinon on
# redescend, parce que gaming ou voyage n'ont pas la profondeur de
# culture-societe. Le seuil retenu est affiché sur la page — on ne cache pas
# la règle du jeu.
# 22/11/2026 (bulletin du createur, decision de l'utilisateur) : plancher
# unique de 50 avis ; la moyenne bayesienne (M_BAYES) empeche toujours une
# note parfaite sur peu d'avis de passer devant.
PLANCHERS = (50,)
M_BAYES = 200
TOP_N = 10


def _moyenne_globale(catalog):
    notes = [float(x["rating"]) for x in catalog
             if x.get("rating") and x.get("ratingCount")]
    return sum(notes) / len(notes) if notes else 0.0


def top_categorie(items, moyenne):
    """Renvoie (classement, plancher_retenu). Liste vide si la catégorie
    n'a pas assez de contenus notés pour qu'un classement ait un sens."""
    notes = [x for x in items if x.get("rating") and x.get("ratingCount")]
    for plancher in PLANCHERS:
        eligibles = [x for x in notes if int(x["ratingCount"]) >= plancher]
        if len(eligibles) >= TOP_N:
            break
    else:
        return [], 0
    def bayes(x):
        v = int(x["ratingCount"])
        return (v / (v + M_BAYES)) * float(x["rating"]) + (M_BAYES / (v + M_BAYES)) * moyenne
    return sorted(eligibles, key=lambda x: -bayes(x))[:TOP_N], plancher


def bloc_top(cfg, classement, plancher, nb_eligibles):
    if not classement:
        return "", None
    lignes = []
    for i, x in enumerate(classement, 1):
        img = x.get("image")
        if img:
            vign = f'<img {src_vignette(img)} alt="{h(x.get("title"))}" loading="lazy" decoding="async">'
        else:
            ini = "".join(w[0].upper() for w in (x.get("title") or "?").split()[:2])
            vign = f'<span class="top-ph">{h(ini)}</span>'
        mc = ""
        if x.get("hasMediacritic") and x.get("mcEpisode"):
            mc = f'<span class="top-mc">MC Ép.{h(x["mcEpisode"])}</span>'
        auteur = h((x.get("author") or "")[:40])
        note = f'{float(x["rating"]):.1f}'.replace(".", ",")
        lignes.append(
            f'<li class="top-item"><span class="top-rang">{i}</span>'
            f'<a class="top-lien" href="../fiches/{h(x["slug"])}.html">'
            f'<span class="top-cover">{vign}</span>'
            f'<span class="top-txt"><span class="top-titre">{h(x.get("title"))}{mc}</span>'
            f'<span class="top-auteur">{auteur}</span></span></a>'
            f'<span class="top-val">{note}<span class="top-leg">sur 5 · Apple</span></span></li>')

    nom = cfg.get("nom_top") or cfg["name"].lower()
    bloc = (f'<section class="podcast-section" id="top"><h2>Les {TOP_N} meilleurs podcasts {nom}</h2>'
            f'<p class="top-note">Note Apple Podcasts pondérée, parmi les {nb_eligibles} podcasts '
            f'{nom} comptant au moins {plancher} avis. En dessous de ce seuil, une moyenne '
            f'parfaite ne veut rien dire. '
            f'<a href="../classement.html">Voir le classement général →</a></p>'
            f'<ol class="top-list">{"".join(lignes)}</ol></section>')

    ld = {"@type": "ItemList", "name": f"Les {TOP_N} meilleurs podcasts {nom}",
          "numberOfItems": len(classement),
          "itemListElement": [
              {"@type": "ListItem", "position": i + 1,
               "url": f'{BASE}/fiches/{x["slug"]}.html', "name": x.get("title")}
              for i, x in enumerate(classement)]}
    return bloc, ld

def bloc_focus(cfg, items):
    """Sections « critique » d'une categorie : contenus dont la presentation
    (les 300 premiers caracteres, ecrits par l'emission elle-meme) parle de
    critique ET de films/series. Aucune selection a la main."""
    f = cfg.get("focus")
    if not f:
        return "", []
    rc, rs = re.compile(f["critique"], re.I), re.compile(f["sujet"], re.I)
    pods, yts = [], []
    for x in items:
        if x.get("hasMediacritic") or x["slug"] in f.get("exclure", ()):
            continue          # deja en tete (« Analysés par MediaCritic ») ou ecarte
        try:
            d = json.loads((CONTENT / f'{x["slug"]}.json').read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if d.get("retiree") or (d.get("language") or "fr") != "fr":
            continue
        tete = (d.get("title") or "") + " " + (d.get("description") or "")[:300]
        if cfg["slug"] not in ((d.get("signaux") or {}).get("focus") or []) \
                and not (rc.search(tete) and rs.search(tete)):
            continue
        x = dict(x, _extrait=droits.court(d, 120))
        if x.get("type") == "youtube":
            if (x.get("subscribers") or 0) >= 1000:
                yts.append(x)
        elif int(x.get("ratingCount") or 0) >= 20:
            pods.append(x)
    pods = sorted(pods, key=lambda x: -int(x["ratingCount"]))[:12]
    # 10 chaines, pas 12 : sous ~5 000 abonnes, les chaines qui passent le
    # filtre ne font plus de critique (recaps de mangas, sneakers) -- 19/12/2026.
    yts = sorted(yts, key=lambda x: -int(x["subscribers"]))[:10]

    def ligne(i, x):
        img = x.get("image")
        vign = (f'<img {src_vignette(img)} alt="{h(x.get("title"))}" loading="lazy" decoding="async">' if img
                else f'<span class="top-ph">{h("".join(w[0].upper() for w in (x.get("title") or "?").split()[:2]))}</span>')
        if x.get("type") == "youtube":
            n = int(x["subscribers"])
            val = (f"{n / 1e6:.1f}".replace(".", ",").replace(",0", "") + " M" if n >= 1e6 else f"{round(n / 1000)} k")
            leg = "abonnés"
        else:
            val = f'{float(x["rating"]):.1f}'.replace(".", ",") if x.get("rating") else "—"
            leg = f'sur 5 · {int(x["ratingCount"]):,} avis'.replace(",", "\u202f")
        return (f'<li class="top-item"><span class="top-rang">{i}</span>'
                f'<a class="top-lien" href="../fiches/{h(x["slug"])}.html">'
                f'<span class="top-cover">{vign}</span>'
                f'<span class="top-txt"><span class="top-titre">{h(x.get("title"))}</span>'
                f'<span class="top-auteur">{h(x["_extrait"])}</span></span></a>'
                f'<span class="top-val">{val}<span class="top-leg">{leg}</span></span></li>')

    total = len(items)
    html = ""
    for liste, titre, ident in ((pods, f["h2_podcasts"], "critique-podcasts"),
                                (yts, f["h2_youtube"], "critique-youtube")):
        if len(liste) < 3:
            continue
        intro = f'<p class="top-note">{h(f["intro"].format(total=total))}</p>' if not html else ""
        html += (f'<section class="podcast-section" id="{ident}"><h2>{h(titre)}</h2>{intro}'
                 f'<ol class="top-list">{"".join(ligne(i, x) for i, x in enumerate(liste, 1))}</ol></section>')
    lds = [{"@type": "ItemList", "name": t, "numberOfItems": len(l),
            "itemListElement": [{"@type": "ListItem", "position": i + 1,
                                 "url": f'{BASE}/fiches/{x["slug"]}.html', "name": x.get("title")}
                                for i, x in enumerate(l)]}
           for l, t in ((pods, f["h2_podcasts"]), (yts, f["h2_youtube"])) if len(l) >= 3]
    return html, lds


def build_page(cfg, catalog, moyenne):
    cats = set(cfg["cats"])
    if cfg.get("desirs"):
        items = [x for x in catalog if x.get("desirs")]
    else:
        # Les contenus « Desirs & intimite » n'apparaissent QUE sur leur page,
        # pas sur Culture & societe, Humour, etc. (16/11/2026).
        items = [x for x in catalog if not x.get("desirs") and cats & set(x.get("categories") or [])]
    classement, plancher = top_categorie(items, moyenne)
    nb_eligibles = sum(1 for x in items if x.get("rating") and x.get("ratingCount")
                       and int(x["ratingCount"]) >= plancher) if plancher else 0
    top_section, top_ld = bloc_top(cfg, classement, plancher, nb_eligibles)
    focus_section, focus_ld = bloc_focus(cfg, items)
    focus_section = focus_section + "\n" if focus_section else ""
    mc = sorted([x for x in items if x.get("hasMediacritic")],
                key=lambda x: x.get("mcEpisode") or 999)
    others = sorted([x for x in items if not x.get("hasMediacritic")],
                    key=sort_key, reverse=True)[:cfg.get("max", MAX_OTHERS)]
    total = len(items)
    shown_others = others

    # Reponse courte et vraie date (24/12/2026) : voir reponses.py.
    page_rel = f'categories/{cfg["slug"]}.html'
    phrases = (reponses.mieux_note(classement, "de la catégorie " + html.unescape(cfg["name"]),
                                   nb_eligibles, plancher, "de cette catégorie")
               + reponses.meilleure_critique(mc))
    maj = reponses.dater(page_rel, phrases, classement, mc, others)

    mc_titles = ", ".join(x["title"] for x in mc[:5])
    # « Annuaire » en tete : ces 13 pages sont indexees et portent, elles aussi,
    # l identite d annuaire -- pas seulement celle d un blog de critiques.
    desc = f'Annuaire de {total}+ podcasts et chaînes YouTube {html.unescape(cfg["name"]).lower()} francophones'
    if mc:
        desc += f', dont {len(mc)} analysé{"s" if len(mc)>1 else ""} par MediaCritic : {mc_titles}.'
    else:
        desc += ', référencés, notés et classés par MediaCritic.'
    if cfg.get("desc"):
        desc = cfg["desc"].format(total=total)
    desc = couper(desc, 160)

    # JSON-LD ItemList (MC d'abord, puis autres, max 30)
    ld_items = (mc + shown_others)[:30]
    elements = [{"@type": "ListItem", "position": i + 1,
                 "item": {"@type": "PodcastSeries", "name": x["title"],
                          "url": f'{BASE}/fiches/{x["slug"]}.html'}}
                for i, x in enumerate(ld_items)]
    # isPartOf rattache la page a l annuaire declare sur l accueil : sans ce
    # lien, chaque page categorie n est qu une liste isolee aux yeux d un moteur.
    itemlist = {"@context": "https://schema.org", "@graph": ([top_ld] if top_ld else []) + focus_ld + [
        reponses.noeud_page(page_rel, cfg["h1"], maj),
        {"@type": "ItemList", "name": cfg["h1"], "numberOfItems": len(elements),
         "itemListElement": elements,
         "isPartOf": {"@id": BASE + "/#annuaire"}},
        {"@type": "DataCatalog", "@id": BASE + "/#annuaire",
         "name": "Annuaire MediaCritic des podcasts et chaînes YouTube francophones",
         "alternateName": ["Annuaire podcast francophone",
                           "Répertoire collaboratif de podcasts",
                           "Le guide des podcasts indépendants"],
         "url": BASE + "/catalogue.html",
         "inLanguage": "fr-FR", "isAccessibleForFree": True,
         # Search Console signale « Champ license manquant » sur les
         # Dataset. On pointe la clause de propriete intellectuelle du site
         # plutot qu'une licence Creative Commons : les metadonnees viennent
         # d'Apple, Spotify et des podcasteurs, on n'a pas le droit d'accorder
         # sur elles des permissions qu'on ne detient pas.
         "license": "https://www.mediacritic.fr/mentions-legales.html#propriete-intellectuelle"},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "MediaCritic", "item": BASE + "/"},
            {"@type": "ListItem", "position": 2, "name": cfg["name"],
             "item": f'{BASE}/categories/{cfg["slug"]}.html'}]}]}
    ld = json.dumps(itemlist, ensure_ascii=False)

    mc_section = ""
    if mc:
        mc_section = (f'<section class="podcast-section"><h2>⭐ Analysés en détail par MediaCritic '
                      f'<span class="pill">{len(mc)} épisode{"s" if len(mc)>1 else ""}</span></h2>'
                      f'<div class="grid">{"".join(card(x) for x in mc)}</div></section>')

    # Libellé honnête : on affiche au plus MAX_OTHERS contenus sur le total référencé
    nb_shown = len(mc) + len(shown_others)
    pill = (f"{nb_shown} contenus" if nb_shown >= total
            else f"{nb_shown} affichés sur {total}")
    heading = ("Tous les podcasts" if nb_shown >= total else "Une sélection de podcasts")
    others_section = (f'<section class="podcast-section"><h2>{heading} {cfg["name"].lower()} '
                      f'<span class="pill">{pill}</span></h2>'
                      f'<div class="grid">{"".join(card(x) for x in shown_others)}</div></section>')
    if cfg.get("sections"):
        # Sections thematiques ; une section de moins de 3 contenus rejoint
        # la deuxieme (une grille d'une vignette fait page vide).
        par = {k: [x for x in shown_others if x.get("desirs") == k] for k, _ in cfg["sections"]}
        cle_repli = cfg["sections"][1][0]
        for k, _ in cfg["sections"]:
            if k != cle_repli and len(par[k]) < 3:
                par[cle_repli] += par.pop(k)
        others_section = "".join(
            f'<section class="podcast-section"><h2>{h(nom)} <span class="pill">{len(par[k])}</span></h2>'
            f'<div class="grid">{"".join(card(x) for x in sorted(par[k], key=sort_key, reverse=True))}</div></section>'
            for k, nom in cfg["sections"] if par.get(k))

    faq = "".join(
        f'<details class="faq-item"><summary>{h(q)}</summary><p>{h(a)}</p></details>'
        for q, a in cfg["faq"])

    cross = "".join(f'<a href="{s}.html">{n}</a>' for s, n in ALL_PAGES if s != cfg["slug"])

    url = f'{BASE}/categories/{cfg["slug"]}.html'
    return f'''<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{h(cfg["title"])}</title>
<meta name="description" content="{h(desc)}" />
<meta name="robots" content="index, follow" />
<meta name="mc-section" content="{h(",".join(cfg["cats"]) or ("@desirs" if cfg.get("desirs") else ""))}" data-nom="{cfg["name"]}" />
<link rel="canonical" href="{url}" />
<meta property="og:type" content="website" />
<meta property="og:url" content="{url}" />
<meta property="og:title" content="{h(cfg["title"])}" />
<meta property="og:description" content="{h(desc)}" />
<meta property="og:image" content="{BASE}/assets/banner.png" />
<meta property="og:locale" content="fr_FR" />
<meta property="og:site_name" content="MediaCritic" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:site" content="@MediaCriticInc" />
<meta name="twitter:title" content="{h(cfg["title"])}" />
<meta name="twitter:description" content="{h(desc)}" />
<meta name="twitter:image" content="{BASE}/assets/banner.png" />
<script type="application/ld+json">{ld}</script>
<link rel="icon" href="../assets/logo.png" type="image/png" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=Syne:wght@600;700;800&display=swap" rel="stylesheet" />
{CSS}
{BURGER_CSS}
{TOP_CSS}
<script async src="https://www.googletagmanager.com/gtag/js?id={GA}"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag("js",new Date());gtag("config","{GA}");</script>
</head>
<body>
<nav>
<a href="../" class="nav-logo"><img src="../assets/logo.png" alt="MediaCritic" /><span>MediaCritic</span></a>
{BURGER_BTN}
<div class="nav-links">
<a href="../">Catalogue</a>
<a href="../classement.html">Classement</a>
<a href="../comparer.html">Comparateur</a>
<a href="../palmares.html">Palmarès</a>
<a href="../qui-sommes-nous.html">Qui sommes-nous</a>
<a href="../contact.html">Contact</a>
</div>
<a href="https://open.spotify.com/show/5JuffYLQq1q6l7Vh2zvkrV" target="_blank" rel="noopener noreferrer" class="nav-cta">🎧 Écouter</a>
</nav>
<header class="page-header">
<div class="breadcrumb"><a href="../">MediaCritic</a> · Catégorie · <strong>{h(cfg["name"])}</strong></div>
<h1>{h(cfg["h1"])}</h1>
<p class="lede">{h(cfg["lede"])}</p>
<div class="stat-bar">
<span><span class="num">{total}</span> contenus référencés</span>
<span><span class="num">{len(mc)}</span> analysés par MediaCritic</span>
</div>
{reponses.bloc(phrases, maj)}
</header>
{mc_section}
{focus_section}{top_section}
{others_section}
<section class="faq">
<h2>Questions fréquentes</h2>
{faq}
</section>
<section class="cross-links">
<h3>Autres catégories</h3>
<div class="cross-links-list">{cross}</div>
</section>
<footer>
<div class="footer-inner">
<div class="footer-logo"><img src="../assets/logo.png" alt="MediaCritic" /><span>MediaCritic</span></div>
<p class="footer-tagline">Le podcast qui donne son avis, même quand on ne lui a pas demandé.</p>
<div class="footer-links">
<a href="../">Catalogue</a>
<a href="../classement.html">Classement</a>
<a href="../comparer.html">Comparateur</a>
<a href="../palmares.html">Palmarès</a>
<a href="../qui-sommes-nous.html">Qui sommes-nous</a>
<a href="../contact.html">Contact</a>
</div>
<p class="footer-copy">© 2026 MediaCritic — <a href="../contact.html" style="color:var(--c-muted)">mediacriticinc@gmail.com</a></p>
</div>
</footer>
<!-- Bouton « Partager » en tete de page. Composant autonome : il lit
     document.title et location.href, donc rien a regenerer quand un
     titre change. Voir assets/partage.js. -->
<script defer src="/assets/partage.js"></script>
</body>
</html>
'''

def main():
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)
    moyenne = _moyenne_globale(catalog)
    for cfg in CATEGORIES:
        page = build_page(cfg, catalog, moyenne)
        page, _ = charte_appliquer(page, "annuaire")
        (OUT / f'{cfg["slug"]}.html').write_text(page, encoding="utf-8")
        n = sum(1 for x in catalog if set(cfg["cats"]) & set(x.get("categories") or []))
        print(f'  {cfg["slug"]}.html  ({n} contenus)')
    page = build_page(DESIRS_CFG, catalog, moyenne)
    page, _ = charte_appliquer(page, "annuaire")
    (OUT / f'{DESIRS_CFG["slug"]}.html').write_text(page, encoding="utf-8")
    print(f'  {DESIRS_CFG["slug"]}.html  ({sum(1 for x in catalog if x.get("desirs"))} contenus)')
    print(f'{len(CATEGORIES)} pages catégories générées (+ Désirs & intimité).')

if __name__ == "__main__":
    main()
