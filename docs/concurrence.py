"""Contenu de l'étude concurrentielle."""
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import CondPageBreak, KeepTogether, Spacer

from doclib import H1, H2, H3, P, box, bullets, cover, table, toc

# Couleurs de la matrice
_C = {"Oui": "#DDF1E3", "Non": "#F7DEDE", "Partiel": "#FCEBD2", "?": "#ECEEF1"}

PRODUCTS = ["SynthéGen 1.1", "CasparCG", "H2R Graphics", "NewBlue Captivate", "Singular.live", "vMix GT",
            "ProPresenter"]

# Oui / Non / Partiel / ? (non vérifié) ou texte court
MATRIX = [
    ("Éditeur graphique intégré (sans code)", ["Oui", "Non", "Oui", "Oui", "Oui", "Oui", "Oui"]),
    ("Animation par élément / timeline", ["Non", "Oui", "Partiel", "Oui", "?", "Partiel", "?"]),
    ("Couches simultanées (habillage + bandeaux)", ["Non", "Oui", "?", "Oui", "?", "Oui", "?"]),
    ("Sortie SDI KEY / FILL", ["Oui", "Oui", "?", "Oui", "?", "?", "Oui"]),
    ("Sortie NDI avec alpha", ["Oui", "Oui", "?", "Oui", "?", "?", "Oui"]),
    ("Sortie page web (OBS, vMix, navigateur)", ["Non", "Non", "Oui", "?", "Oui", "Non", "?"]),
    ("Données tableur (Excel, Google Sheets, CSV)", ["Non", "Partiel", "Oui", "Oui", "Oui", "Oui", "?"]),
    ("Données JSON / XML / RSS / API", ["Partiel", "Oui", "?", "Oui", "Oui", "Oui", "?"]),
    ("Minuteurs, comptes à rebours, horloges", ["Partiel", "Partiel", "Oui", "Oui", "?", "?", "?"]),
    ("Bibliothèque de modèles prêts", ["Partiel", "Non", "Oui", "Oui", "?", "Oui", "?"]),
    ("Pilotage Stream Deck", ["Oui", "Partiel", "?", "Oui", "?", "?", "?"]),
    ("API de pilotage réseau", ["Oui", "Oui", "Oui", "Oui", "Oui", "?", "Oui"]),
    ("Fonctionne hors ligne, sur un poste local", ["Oui", "Oui", "Oui", "Oui", "Non", "Oui", "Oui"]),
]
PRICES = ["Gratuit", "Gratuit (GPL)", "Gratuit ; Pro 80 $", "Dès 99 $/mois ou 1 499 $", "Gratuit (filigrane) puis abonnement",
          "Inclus dans vMix", "399 $ (relevé daté)"]


def matrix():
    head = ["Fonction", "SynthéGen<br/>1.1", "CasparCG", "H2R<br/>Graphics", "NewBlue<br/>Captivate",
            "Singular<br/>.live", "vMix GT", "Pro-<br/>Presenter"]
    rows = [head]
    extra = []
    for r, (label, vals) in enumerate(MATRIX, start=1):
        rows.append([label] + vals)
        for c, v in enumerate(vals, start=1):
            if v in _C:
                extra.append(("BACKGROUND", (c, r), (c, r), colors.HexColor(_C[v])))
    rows.append(["Prix d'entrée (USD, HT)"] + PRICES)
    extra += [("ALIGN", (1, 1), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
              ("BOX", (1, 0), (1, -1), 1.4, colors.HexColor("#1F3A5F"))]
    return table(rows, [3.9] + [1.87] * 7, zebra=False, style_extra=extra, font="small")


def story(version):
    s = []
    s += cover("Étude concurrentielle", "Générateurs de caractères pour l'événementiel et le direct",
               ["<b>Référence analysée :</b> SynthéGen 1.1.0 ; feuille de route (section 7) mise à jour "
                f"pour la version {version}",
                "<b>Relevé des informations :</b> 6 décembre 2026, sur les sites des éditeurs et des revendeurs",
                "<b>Objet :</b> situer SynthéGen face à ses concurrents et en tirer des améliorations classées "
                "par priorité.",
                "",
                "Les fonctions et les prix des concurrents proviennent de leur documentation publique ; aucun "
                "produit concurrent n'a été testé. Une information non trouvée est marquée « ? » : elle n'est pas "
                "absente pour autant. Prix indicatifs en dollars US hors taxes, à vérifier avant toute décision."])
    s += toc()

    # ------------------------------------------------------------------ 1
    s += H1("1. Synthèse")
    s.append(bullets([
        "<b>Le marché s'est standardisé autour de quatre attentes</b> : données en direct (tableur, JSON, flux), "
        "animation sans code, bibliothèques de modèles prêts, et sorties multiples (SDI, NDI, page web).",
        "<b>SynthéGen est bien placé sur la diffusion</b> : SDI KEY / FILL DeckLink, NDI avec alpha, visu "
        "KEY / FILL, Stream Deck natif, gratuit et hors ligne. Seuls les produits payants (NewBlue Captivate, "
        "ProPresenter) ou techniques (CasparCG) offrent ce niveau de sortie.",
        "<b>Il est en retard sur la préparation</b> : pas de données externes, pas d'animation par élément, pas de "
        "couches, peu de modèles, pas de minuteurs. Ce sont les fonctions que H2R Graphics, NewBlue Captivate et "
        "vMix mettent en avant.",
        "<b>Créneau recommandé</b> : « le générateur de caractères clé en main de l'événementiel, avec une vraie "
        "sortie broadcast ». Plus simple et moins cher que Captivate, plus « régie » que H2R Graphics, sans code "
        "contrairement à CasparCG.",
        "<b>Cinq chantiers prioritaires</b> : données (CSV, Excel, Google Sheets, JSON), minuteurs et utilitaires "
        "événementiels, bibliothèque de modèles et thèmes, couches, animation par élément.",
    ]))

    # ------------------------------------------------------------------ 2
    s += H1("2. Périmètre et méthode")
    s.append(table([
        ["Famille", "Produits étudiés", "Pourquoi"],
        ["Moteur ouvert et outils HTML", "CasparCG, SPX Graphics, Loopic",
         "Référence technique gratuite ; écosystème de modèles HTML"],
        ["CG clé en main événementiel / streaming", "H2R Graphics, NewBlue Captivate",
         "Concurrents directs du même public que SynthéGen"],
        ["Graphisme en ligne (cloud)", "Singular.live", "Modèle par abonnement, données en direct"],
        ["CG intégrés à un autre logiciel", "vMix (GT Title Designer), ProPresenter",
         "Très présents en régie événementielle et en culte"],
        ["Haut de gamme broadcast (repère)", "Ross XPression, Vizrt Viz Trio, Chyron PRIME",
         "Fonctions de référence des chaînes de télévision"],
        ["Standard", "OGraf (EBU)", "Format ouvert de modèles graphiques HTML"],
    ], [4.6, 5.6, 6.8]))
    s.append(P("Les informations viennent des pages produits, guides et notes de version des éditeurs, complétées par "
               "des fiches de revendeurs pour les prix. Elles décrivent ce qui est annoncé, pas ce qui a été mesuré."))

    # ------------------------------------------------------------------ 3
    s.append(CondPageBreak(16 * cm))
    s += H1("3. Matrice comparative")
    s.append(matrix())
    s.append(Spacer(1, 4))
    s.append(P("<b>Oui</b> : annoncé par l'éditeur. <b>Partiel</b> : limité ou selon l'édition. <b>Non</b> : absent. "
               "<b>?</b> : non trouvé dans les sources consultées. Pour SynthéGen : la sortie SDI (version 1.1) "
               "n'est pas encore validée sur une carte réelle ; « Partiel » en données désigne la mise à jour des "
               "textes par l'API HTTP, et en minuteurs les champs heure et date.", "small"))

    # ------------------------------------------------------------------ 4
    s.append(CondPageBreak(20 * cm))
    s += H1("4. Fiches concurrents")

    def card(name, rows, keep):
        out = [H3(name)]
        out.append(table([[k, v] for k, v in rows] + [["À retenir pour SynthéGen", keep]], [3.6, 13.4],
                         header=False, zebra=False,
                         style_extra=[("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EEF2F7")),
                                      ("BACKGROUND", (0, len(rows)), (-1, len(rows)), colors.HexColor("#E9F6EE"))]))
        return [KeepTogether(out)]

    s += H2("4.1 CG clé en main événementiel et streaming")
    s += card("H2R Graphics", [
        ("Positionnement", "Logiciel de synthés pour la production live, gratuit avec une licence Pro. Windows, macOS, "
                           "Linux, Raspberry Pi ; fonctionne hors ligne. Prévu pour OBS, vMix, ATEM, Wirecast."),
        ("Prix", "Gratuit (1 sortie). Pro : 80 $ pour 2 activations, 320 $ pour 10, achat unique sans abonnement."),
        ("Graphiques", "Bandeaux, messages, chat social, images, bandeaux défilants, minuteurs, scores. En Pro : grand "
                       "minuteur, bandeau animé, générique, vidéo, audio, paroles, « now / next », QR code, utilitaires "
                       "(minuteur orateur, heure, mires)."),
        ("Création et données", "Constructeur de graphiques par glisser-déposer, éditeur de thèmes, 37 modèles de "
                                "construction et animations d'éléments (v3.5), Google Sheets, variables texte et listes."),
        ("Sorties et pilotage", "Sortie transparente par navigateur, chroma ou luma key, prévisualisation, sorties "
                                "multiples (Pro), API, pilotage depuis les postes du réseau. NDI mentionné dans les "
                                "notes de version ; SDI KEY / FILL non trouvé."),
    ], "Les « utilitaires événementiels » (minuteur orateur, heure, QR code, now / next, mire), les thèmes, Google "
       "Sheets et le modèle économique simple (gratuit + licence unique). H2R reste orienté navigateur : la sortie SDI "
       "KEY / FILL de SynthéGen est un différenciateur.")
    s += card("NewBlue Captivate", [
        ("Positionnement", "Suite complète de graphisme live (titrage, mais aussi commutation, audio, replay selon "
                           "l'édition)."),
        ("Prix", "Sport : 99 $/mois, 599 $/an ou 1 499 $ en perpétuel. Broadcast : 249 $/mois, 1 999 $/an ou "
                 "4 999 $ en perpétuel (site éditeur)."),
        ("Création", "Graphiques animés 3D, plus de 500 animations, effets et transitions, import EPS, Photoshop et "
                     "After Effects, crawls, génériques défilants, 500+ modèles (Sport) et 950+ (Broadcast)."),
        ("Données", "Horloge, Excel (cloud), Google Sheets, XLSX / CSV locaux, JSON, XML, RSS, API ; chat et "
                    "participants Zoom / Teams, commentaires Facebook Live, X, YouTube ; tableaux de score et "
                    "consoles de score du sport."),
        ("Sorties et pilotage", "NDI, SDI KEY / FILL (cartes Blackmagic et AJA), HDMI, couches illimitées ; raccourcis, "
                                "ATEM, Stream Deck (titres affichés sur les touches), Bitfocus Companion, macros "
                                "TriCaster, API."),
    ], "La référence fonctionnelle du segment, mais chère et lourde. À reprendre : import Photoshop, données "
       "multiples, enchaînement automatique, couches. SynthéGen peut se placer en alternative simple et gratuite.")

    s += H2("4.2 Moteur ouvert et écosystème HTML")
    s += card("CasparCG Server", [
        ("Positionnement", "Serveur de diffusion graphique et vidéo libre (GPLv3), créé par la télévision publique "
                           "suédoise (SVT), sans interface : piloté par des clients."),
        ("Points forts", "Canaux et couches multiples, SDI KEY / FILL DeckLink, NDI en entrée et en sortie, modèles "
                         "HTML, protocole de commande AMCP (TCP, port 5250)."),
        ("Limites", "Création des modèles en HTML / JavaScript ou avec un outil tiers ; mise en œuvre technique."),
    ], "Les couches et le pilotage par protocole ouvert. Un sous-ensemble de commandes compatibles AMCP rendrait "
       "SynthéGen pilotable par les outils existants de l'écosystème.")
    s += card("SPX Graphics et Loopic", [
        ("SPX Graphics", "Contrôleur web de modèles HTML pour CasparCG, OBS, vMix, Wirecast ; local ou dans le cloud. "
                         "Il lit la définition des champs de chaque modèle et génère le formulaire de saisie. "
                         "Édition Solo à 59,99 $."),
        ("Loopic", "Éditeur web sans code de modèles HTML animés sur une timeline, export en un clic vers OGraf, "
                   "CasparCG, SPX, LiveOS, H2R. Offre gratuite ; offres payantes mensuelles (Starter limité à 1080p60, "
                   "150 images, 3 compositions ; Professional en 4K, éditeur de courbes d'accélération)."),
    ], "La génération automatique du formulaire de saisie à partir des champs du modèle, et la timeline d'animation "
       "sans code (images clés, courbes d'accélération).")

    s += H2("4.3 Graphisme en ligne et CG intégrés")
    s += card("Singular.live", [
        ("Positionnement", "Plateforme de graphisme live dans le navigateur, sorties sous forme de pages web."),
        ("Prix", "Offre gratuite avec une sortie filigranée ; abonnements mensuels ou annuels ; 100 $/mois par sortie "
                 "supplémentaire ; passes événement de 3, 7 et 30 jours (250 $, 350 $, 750 $ sur la page « digital "
                 "signage »)."),
        ("Données", "API, flux de données à faible latence (Data Streams), Google Sheets ; volumes de données "
                    "plafonnés selon l'offre."),
    ], "Le principe du « pass événement » (licence de quelques jours), adapté aux prestataires, et les données "
       "à faible latence pour le sport ou le vote.")
    s += card("vMix GT Title Designer", [
        ("Positionnement", "Éditeur de titres intégré au mélangeur logiciel vMix ; édition Standard ou Advanced selon "
                           "la licence vMix."),
        ("Données", "Tout élément texte peut être lié à Excel, Google Sheets, XML, JSON ; import de fichiers PSD dont "
                    "les textes deviennent des champs de données."),
        ("Animation", "Édition Advanced : animations d'entrée, de sortie, continues, et animations au changement de "
                      "donnée (avant et après la mise à jour d'un texte ou d'une image). Plus de 100 modèles animés."),
    ], "L'animation au changement de donnée (le texte sort puis rentre quand la valeur change) et l'import PSD qui "
       "transforme les calques texte en champs.")
    s += card("ProPresenter", [
        ("Positionnement", "Logiciel de présentation et de diffusion très répandu en événementiel et dans les lieux de "
                           "culte."),
        ("Sorties", "Clé alpha sur les sorties NDI et SDI (matériel compatible, DeckLink ou UltraStudio), keyer externe "
                    "ou interne ; pilotage MIDI et OSC."),
        ("Prix", "399 $ en licence unique selon des sources datées ; offre ProPresenter+ par abonnement (prix non "
                 "relevé)."),
    ], "Concurrent indirect mais déjà installé chez beaucoup de prestataires : l'import de diapositives ou de textes "
       "venant de ces outils faciliterait la migration.")

    s += H2("4.4 Haut de gamme broadcast et standard OGraf")
    s.append(table([
        ["Produit / standard", "Ce qui est annoncé", "À retenir"],
        ["Ross XPression", "Système graphique temps réel ; listes de lecture construites à partir de flux de données "
                           "(glisser-déposer de messages), crawls, ticks, serveur de données Datalinq.",
         "Les listes de lecture alimentées par des données."],
        ["Vizrt Viz Trio", "Générateur de caractères piloté par les données et application de contrôle de diffusion.",
         "La séparation création / exploitation par modèles."],
        ["Chyron PRIME", "Création, diffusion de graphiques et gestion de clips.", "Repère de gamme uniquement."],
        ["OGraf (EBU)", "Spécification ouverte de graphiques web (HTML5, Web Components) : un graphique créé une fois "
                        "fonctionne dans tous les moteurs compatibles. API de contrôle en cours de définition.",
         "Le futur format d'échange : export ou lecture OGraf à prévoir."],
    ], [3.6, 9.0, 4.4]))

    # ------------------------------------------------------------------ 5
    s += H1("5. Ce que SynthéGen fait déjà bien")
    s.append(table([
        ["Atout", "Face à qui", "Remarque"],
        ["SDI KEY / FILL DeckLink et NDI alpha, gratuits", "H2R (orienté navigateur), Captivate (payant)",
         "À valider sur carte réelle avant d'en faire un argument"],
        ["Visu FILL, KEY et PROGRAMME intégrée", "Tous", "Rassure l'opérateur et facilite le réglage du keyer"],
        ["Stream Deck en USB direct, sans logiciel intermédiaire", "CasparCG, H2R",
         "Captivate le propose aussi (titres affichés sur les touches)"],
        ["Chutier à vignettes et passage à l'antenne façon PowerPoint", "CasparCG, SPX", "Prise en main immédiate"],
        ["Saisie live et édition directe à l'antenne", "Tous", "Atout réel pour les noms corrigés au dernier moment"],
        ["Hors ligne, installeur en une minute, autotest, interface en français", "Singular (cloud), CasparCG",
         "Argument fort pour l'événementiel francophone"],
    ], [6.2, 4.6, 6.2]))

    # ------------------------------------------------------------------ 6
    s += H1("6. Améliorations recommandées")
    s.append(P("Effort : <b>F</b> faible (jours), <b>M</b> moyen (une à deux semaines), <b>E</b> élevé (plusieurs "
               "semaines). Priorité : <b>1</b> prochaine version, <b>2</b> version suivante, <b>3</b> différenciation "
               "à long terme."))

    def recos(title, rows):
        out = list(H2(title))
        data = [["N°", "Amélioration", "Inspirée de", "Effort", "Prio."]]
        for r in rows:
            data.append([f"<b>{r[0]}</b>", f"<b>{r[1]}</b><br/>{r[2]}", r[3], r[4], r[5]])
        out.append(table(data, [1.0, 9.4, 4.0, 1.2, 1.4],
                         style_extra=[("ALIGN", (3, 1), (4, -1), "CENTER")]))
        return out

    s += recos("6.1 Données et préparation", [
        ("D1", "Import CSV / Excel", "Une ligne par intervenant ; chaque colonne liée à un champ du titre ; NEXT passe "
                                     "à la ligne suivante.", "Captivate, vMix, H2R", "M", "1"),
        ("D2", "Google Sheets et adresse JSON en direct", "Lecture périodique d'une feuille publiée ou d'une adresse "
                                                          "JSON (scores, votes, minutage).", "Captivate, Singular, vMix",
         "M", "1"),
        ("D3", "Formulaire de saisie généré", "Pour chaque titre, la liste des champs nommés devient un formulaire "
                                              "(comme SPX) ; utilisable aussi depuis la télécommande web.",
         "SPX", "F", "1"),
        ("D4", "Import Photoshop (PSD)", "Calques en éléments, calques texte en champs modifiables.",
         "vMix, Captivate", "M", "2"),
        ("D5", "Listes de lecture alimentées par des données", "Enchaînement automatique des lignes d'un tableau avec "
                                                              "durée et boucle.", "XPression, Captivate", "M", "2"),
    ])
    s += recos("6.2 Graphiques utilitaires de l'événementiel", [
        ("U1", "Minuteurs", "Compte à rebours, chronomètre, minuteur orateur avec couleur d'alerte, heure ; "
                            "pilotables au Stream Deck.", "H2R, Captivate", "F", "1"),
        ("U2", "QR code", "Élément généré à partir d'un texte ou d'une adresse.", "H2R", "F", "1"),
        ("U3", "Now / Next et générique", "Modèles « en cours / à suivre » et générique défilant (roll).",
         "H2R, Captivate", "M", "2"),
        ("U4", "Bandeau défilant (crawl)", "Texte continu, vitesse réglable, alimentable par données ou RSS.",
         "Captivate, XPression", "M", "2"),
        ("U5", "Mires et signal de test", "Mire de barres, damier, cadre de sécurité sur les sorties.", "H2R", "F", "1"),
    ])
    s += recos("6.3 Création et animation", [
        ("C1", "Bibliothèque de modèles et thèmes", "15 à 20 titres prêts (bandeaux, plein écran, now / next, "
                                                     "logo) et thème global du projet (couleurs, polices).",
         "H2R, Captivate, vMix", "M", "1"),
        ("C2", "Animation par élément", "Timeline simple : images clés de position, opacité, échelle ; entrées "
                                        "décalées ; courbes d'accélération.", "Loopic, Captivate, vMix", "E", "2"),
        ("C3", "Animation au changement de donnée", "Le texte sort puis rentre quand sa valeur change.", "vMix", "M",
         "2"),
        ("C4", "Couches simultanées", "Habillage permanent, bandeaux et plein écran avec PLAY / OUT séparés.",
         "CasparCG, Captivate, vMix", "E", "2"),
    ])
    s += recos("6.4 Sorties, pilotage et écosystème", [
        ("S1", "Valider la sortie SDI DeckLink", "Protocole de test, section 12, sur la carte de l'exploitant.", "-",
         "F", "1"),
        ("S2", "Sortie preview (PVW)", "Titre en attente sur une sortie dédiée (SDI, NDI ou écran).",
         "CasparCG, Captivate", "M", "1"),
        ("S3", "Sortie page web transparente", "Pour OBS, vMix et les mélangeurs logiciels, via le serveur HTTP déjà "
                                               "présent.", "H2R, Singular, SPX", "M", "2"),
        ("S4", "Module Companion et commandes compatibles AMCP / OSC", "Pilotage par les outils déjà présents en "
                                                                     "régie.", "CasparCG, Captivate", "M", "2"),
        ("S5", "Lecture ou export OGraf", "Utiliser des modèles créés avec Loopic ou d'autres outils compatibles.",
         "OGraf, Loopic, SPX", "E", "3"),
        ("S6", "Entrées NDI / SDI et keyer interne", "Incrustation sans keyer libre au mélangeur.",
         "Captivate, CasparCG", "M", "3"),
        ("S7", "Rendu sur la carte graphique", "Marge pour les couches animées, le 1080p50 et la 4K.",
         "CasparCG, Captivate", "E", "3"),
        ("S8", "Réseaux sociaux et questions du public", "Affichage modéré de messages (chat, Q&A).",
         "Captivate, H2R", "M", "3"),
    ])
    s.append(box("Modèle économique, si SynthéGen devient un produit", [
        "Deux modèles coexistent : licence unique bon marché (H2R Graphics : gratuit, puis 80 $) et abonnement ou "
        "perpétuel élevé (NewBlue Captivate : de 99 $/mois à 4 999 $). Singular.live propose des passes événement de "
        "quelques jours. Une version gratuite complète, avec des options payantes (modèles, données, sorties "
        "multiples) ou un pass événement, est cohérente avec le public visé. C'est une décision commerciale qui "
        "dépasse cette étude."], "note"))

    # ------------------------------------------------------------------ 7
    s += H1("7. Feuille de route proposée")
    s.append(table([
        ["Version", "Contenu", "Objectif"],
        ["1.2", "S1 validation SDI, U1 minuteurs, U2 QR code, U5 mires, D3 formulaire de champs, D1 import CSV / Excel, "
                "S2 sortie preview, sauvegarde automatique et journal",
         "Couvrir les besoins quotidiens de l'événementiel et fiabiliser. <b>Livrée en 1.2.0</b>, sauf S1 : "
         "validation sur carte réelle en attente (protocole, section 12)"],
        ["1.3", "D2 Google Sheets / JSON, C1 modèles et thèmes, U3 now / next et générique, U4 crawl",
         "Rattraper H2R Graphics sur la préparation"],
        ["2.0", "C4 couches, C2 animation par élément, C3 animation au changement de donnée, D4 import PSD, S3 page web, "
                "S4 Companion / AMCP", "Rejoindre Captivate et CasparCG sur la création, en restant simple"],
        ["3.x", "S5 OGraf, S6 entrées et keyer interne, S7 rendu GPU, S8 réseaux sociaux",
         "Différenciation et ouverture à l'écosystème"],
    ], [1.8, 10.2, 5.0]))

    # ------------------------------------------------------------------ 8
    s += H1("8. Sources")
    src = [
        ("CasparCG Server, versions", "https://github.com/CasparCG/server/releases"),
        ("CasparCG, DeckLink et KEY / FILL", "https://casparcg.com/docs/guides/decklink-configuration-and-use-in-casparcg"),
        ("H2R Graphics", "https://h2r.graphics/"),
        ("H2R Graphics Pro", "https://h2r.graphics/pro/"),
        ("NewBlue Captivate", "https://newbluefx.com/newblue-captivate/"),
        ("SPX Graphics (dépôt)", "https://github.com/TuomoKu/SPX-GC"),
        ("SPX Graphics (boutique)", "https://spxgraphics.com/store/"),
        ("Loopic", "https://www.loopic.io/"),
        ("Loopic, tarifs", "https://www.loopic.io/pricing"),
        ("Singular.live, tarifs", "https://www.singular.live/pricing"),
        ("Singular.live, fonctions", "https://www.singular.live/features"),
        ("vMix GT Title Designer", "https://www.vmix.com/products/vmix-gt-title-designer.aspx"),
        ("ProPresenter, clé alpha avec ATEM (2025)", "https://technicallychurch.com/2025/07/complete-guide-for-setting-up-"
                                                     "lower-thirds-in-propresenter-7-with-blackmagic-atem-switchers-using-"
                                                     "alpha-key/"),
        ("ProPresenter 7, prix au lancement", "https://www.mediarealm.com.au/articles/propresenter-7-whats-new/"),
        ("Ross XPression, brochure", "https://documentation.rossvideo.com/files/Brochures/CG%20&%20Graphics%20Systems/"
                                     "XPression/XPression%20Brochure.pdf"),
        ("EBU, OGraf (2025)", "https://tech.ebu.ch/news/2025/04/ograf-the-ebu's-open-spec-for-cross-platform-graphics-"
                              "integration"),
        ("OGraf, spécification", "https://ograf.ebu.io"),
    ]
    s.append(table([["Sujet", "Adresse"]] + [[a, f"<font size='7'>{b}</font>"] for a, b in src], [5.0, 12.0]))
    s.append(P("Pages consultées le 6 décembre 2026. Les prix et fonctions évoluent : les vérifier auprès des éditeurs "
               "avant toute décision.", "small"))
    return s
