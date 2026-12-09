"""Contenu du document « Suggestions et améliorations »."""
from doclib import H1, H2, H3, NAVY, CheckBox, P, TextField, box, bullets, cover, table, toc
from reportlab.lib import colors
from reportlab.platypus import KeepTogether, Spacer

EFFORT = {"F": "Faible", "M": "Moyen", "E": "Élevé"}


def ideas(prefix, rows):
    """N°, amélioration, intérêt, effort, priorité à choisir (1 / 2 / 3)."""
    data = [["N°", "Amélioration proposée", "Intérêt en exploitation", "Effort", "Votre priorité (1 à 3)"]]
    for num, title, desc, gain, effort in rows:
        data.append([f"<b>{prefix}{num}</b>", f"<b>{title}</b><br/>{desc}", gain, EFFORT[effort],
                     TextField(f"{prefix}{num}_prio", height=16)])
    return table(data, [1.0, 7.2, 5.2, 1.4, 2.2], style_extra=[("VALIGN", (3, 1), (4, -1), "MIDDLE")])


def suggestion_sheet(n):
    def radio(prefix, labels, widths):
        cells, w = [], []
        for lab, wd in zip(labels, widths, strict=True):
            cells += [CheckBox(prefix), lab]
            w += [0.6, wd]
        return table([cells], w, header=False, zebra=False,
                     style_extra=[("GRID", (0, 0), (-1, -1), 0, colors.white), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")])

    rows = [[P(f"<b>Fiche de suggestion n° {n}</b>", "head"), ""],
            [P("<b>Titre court</b>", "cell"), TextField("sg", height=16)],
            [P("<b>Domaine</b>", "cell"), radio("dom", ["Création", "Antenne", "Sorties / NDI", "Pilotage", "Autre"],
                                                  [1.7, 1.6, 2.2, 1.6, 1.4])],
            [P("<b>Situation rencontrée</b> (contexte, événement, ce qui a manqué)", "cell"), TextField("sg", height=56, multiline=True)],
            [P("<b>Ce qui est proposé</b>", "cell"), TextField("sg", height=56, multiline=True)],
            [P("<b>Gain attendu</b> (temps, sécurité antenne, qualité)", "cell"), TextField("sg", height=34, multiline=True)],
            [P("<b>Importance</b>", "cell"), radio("imp", ["Indispensable", "Importante", "Confort"], [2.4, 2.2, 2.0])],
            [P("<b>Exemple</b> (logiciel qui le fait, capture, fichier)", "cell"), TextField("sg", height=30, multiline=True)],
            [P("<b>Proposé par / date</b>", "cell"), TextField("sg", height=16)]]
    t = table(rows, [4.6, 12.4], header=False, zebra=False,
              style_extra=[("SPAN", (0, 0), (-1, 0)), ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                           ("VALIGN", (0, 1), (-1, -1), "MIDDLE")])
    return KeepTogether([t, Spacer(1, 12)])


def story(version):
    s = []
    s += cover("Suggestions et améliorations", "Pistes d'évolution et fiches de retour d'expérience",
               [f"<b>Version du logiciel :</b> {version}",
                "",
                "Ce document a deux usages :",
                "1. Présenter les <b>pistes d'amélioration</b> déjà identifiées, pour que l'utilisateur indique ses priorités.",
                "2. Recueillir de <b>nouvelles suggestions</b> et le <b>retour d'expérience</b> après une exploitation réelle.",
                "",
                "Document remplissable dans un lecteur PDF (ou à imprimer). Renvoyer le fichier complété au développeur."])
    s += toc()

    s += H1("1. Comment utiliser ce document")
    s.append(bullets([
        "Section 2 : rappel des limites connues de la version actuelle.",
        "Section 3 : pistes d'amélioration classées par thème. Pour chacune, indiquer une priorité : "
        "<b>1</b> = indispensable pour vos prestations, <b>2</b> = utile, <b>3</b> = confort, vide = sans intérêt.",
        "Section 4 : fiches vierges pour toute nouvelle idée.",
        "Section 5 : questionnaire de retour d'expérience à remplir après un événement.",
    ]))
    s.append(box("À propos de la colonne « Effort »",
                 "Estimation indicative du travail de développement : <b>Faible</b> (quelques heures), <b>Moyen</b> "
                 "(quelques jours), <b>Élevé</b> (plusieurs semaines ou dépendance à un matériel ou un SDK tiers). "
                 "Elle aide à arbitrer entre gain et coût ; elle sera affinée avant tout développement."))

    s += H1("2. Limites connues de la version actuelle")
    s.append(table([
        ["Limite", "Conséquence", "Contournement actuel"],
        ["Sorties KEY / FILL par deux écrans de carte graphique", "Synchronisation à l'image près non garantie, pas de genlock",
         "Sortie SDI DeckLink, flux NDI FILL + KEY, ou mélangeur qui resynchronise ses entrées"],
        ["Sortie SDI DeckLink (version 1.1) non encore validée sur une carte réelle",
         "Comportement à confirmer selon la carte, son profil et le pilote", "Protocole de test, section 12"],
        ["Sortie SDI en 8 bits, sans audio", "Pas de gain en dégradés fins ; pas d'audio intégré au SDI", "Aucun requis pour des synthés"],
        ["Exécutable non signé", "Avertissement SmartScreen à l'installation", "« Exécuter quand même »"],
        ["Une seule couche d'antenne", "Impossible de garder un habillage permanent pendant les bandeaux",
         "Intégrer l'habillage dans chaque titre"],
        ["Animation au niveau du titre uniquement", "Pas d'entrées décalées par élément", "Vidéo MOV ou séquence TGA pré-animée"],
        ["Pas de texte défilant (crawl / roll)", "Pas de générique ni de bandeau défilant", "Vidéo pré-calculée"],
        ["Annuler / rétablir limité au contenu des titres", "Suppression de titre ou de dossier non annulable",
         "Confirmation demandée avant suppression ; enregistrer souvent"],
        ["Fonctions 1.2 (minuteurs, QR code, mires, PVW, import, secours) testées sans matériel de régie",
         "Lecture des QR codes, niveaux des mires et sortie SDI PVW à confirmer sur site", "Protocole de test, section 13"],
        ["Minuteurs sur l'horloge interne du PC", "Pas de synchronisation sur un timecode ou une horloge de régie",
         "Caler le départ à la main ; contrôler l'écart en répétition (test R5)"],
        ["Preview (PVW) en image fixe", "Les vidéos et séquences du titre en attente ne sont pas jouées en PVW",
         "Suffisant pour valider contenu et position"],
        ["Son des vidéos non lu", "Pas d'audio dans les synthés", "Audio séparé sur la console"],
        ["Rendu sur processeur (pas d'accélération graphique)", "Marge réduite à 50 / 60 i/s avec des médias lourds",
         "Limiter les flux NDI, alléger les médias"],
    ], [5.0, 6.0, 6.0]))

    s += H1("3. Pistes d'amélioration")
    s += H2("3.1 Sorties et synchronisation")
    s.append(ideas("S", [
        (1, "Keyer interne DeckLink", "Incrustation du synthé par la carte sur sa propre entrée SDI (programme du mélangeur).",
         "Synthés sans keyer libre au mélangeur, ou en bout de chaîne.", "M"),
        (2, "Réglages de référence et de profil", "Choix du profil de la carte et calage de phase de la référence depuis SynthéGen.",
         "Mise en service sans passer par Desktop Video Setup.", "M"),
        (3, "Sortie preview (PVW) : réalisé en 1.2", "Troisième sortie montrant le titre en attente, pour un moniteur de prévisualisation régie.",
         "Le réalisateur voit le prochain synthé avant le PLAY.", "M"),
        (4, "Plusieurs couches d'antenne", "Couches indépendantes (habillage permanent, bandeaux, plein écran) avec PLAY / OUT séparés.",
         "Habillage permanent + bandeaux sans dupliquer les éléments.", "E"),
        (5, "Tally NDI", "Afficher si la source NDI est prise à l'antenne ou en preview par le mélangeur.",
         "Retour d'état du mélangeur dans SynthéGen et sur le Stream Deck.", "F"),
        (6, "Réglage gain / clip du KEY", "Ajuster le niveau maximal du KEY et le seuil de découpe depuis SynthéGen.",
         "Compenser une chaîne de conversion imparfaite.", "F"),
    ]))
    s += H2("3.2 Création graphique")
    s.append(ideas("C", [
        (1, "Multi-sélection et groupes", "Sélectionner plusieurs éléments, les déplacer et les grouper.", "Mise en page plus rapide.", "M"),
        (2, "Outils d'alignement et de répartition", "Aligner à gauche, centrer, répartir l'espacement, repères personnalisés.", "Précision des mises en page.", "F"),
        (3, "Copier / coller entre titres", "Copier un élément ou un style d'un titre à l'autre.", "Gain de temps en préparation.", "F"),
        (4, "Dégradés de couleur", "Dégradé linéaire ou radial sur les formes et les textes.", "Habillages plus riches sans image externe.", "M"),
        (5, "Bibliothèque de gabarits", "Gabarits réutilisables (charte graphique d'un client) entre projets.", "Préparation d'un événement en quelques minutes.", "M"),
        (6, "Contrôle des polices", "Avertir à l'ouverture du projet si une police utilisée est absente.", "Évite une police de remplacement à l'antenne.", "F"),
        (7, "Texte riche", "Plusieurs styles dans un même bloc (mot en gras, en couleur).", "Mises en forme plus fines.", "M"),
    ]))
    s += H2("3.3 Animation")
    s.append(ideas("A", [
        (1, "Animations par élément", "Entrée décalée de chaque élément (fondu, glissé, échelle) avec délai.", "Bandeaux plus dynamiques sans vidéo pré-calculée.", "M"),
        (2, "Texte défilant (crawl / roll)", "Bandeau défilant horizontal et générique vertical, vitesse réglable.", "Informations pratiques, remerciements, générique.", "M"),
        (3, "Compte à rebours et chronomètre : réalisé en 1.2", "Élément minuteur sur 4 canaux pilotables (démarrer, arrêter, remettre à zéro, ajouter du temps).", "Temps de parole, reprise après une pause.", "F"),
        (4, "Transitions supplémentaires", "Volet (wipe), zoom, transitions personnalisées par vidéo alpha.", "Plus de choix d'habillage.", "M"),
    ]))
    s += H2("3.4 Données et préparation")
    s.append(ideas("D", [
        (1, "Import d'une liste d'intervenants : réalisé en 1.2", "Fichier CSV ou Excel (nom, fonction) transformé en bandeaux à partir d'un gabarit.",
         "Préparation de dizaines de bandeaux en une opération.", "F"),
        (2, "Données externes en direct", "Lier des champs à une feuille de calcul en ligne ou à un fichier JSON surveillé.", "Résultats, scores, votes mis à jour sans saisie.", "M"),
        (3, "Conducteur", "Liste ordonnée de passages avec horaires et notes, pilotée par NEXT.", "Suivi de la conduite de l'événement.", "M"),
        (4, "Recherche dans le chutier", "Retrouver un titre par son nom ou son texte.", "Réaction rapide à une demande imprévue.", "F"),
        (5, "Rassembler le projet", "Copier projet + médias + liste des polices dans un dossier unique.", "Transfert fiable entre préparation et régie.", "F"),
    ]))
    s += H2("3.5 Pilotage")
    s.append(ideas("P", [
        (1, "Module Companion dédié", "Retours d'état (antenne, pause, titre suivant) sur les boutons Companion.", "Stream Deck via Companion aussi informatif qu'en direct.", "M"),
        (2, "OSC et MIDI", "Commandes par OSC (régies lumière / son) et contrôleurs MIDI.", "Intégration à d'autres systèmes de régie.", "M"),
        (3, "Pages Stream Deck", "Une touche par titre du dossier courant, avec vignette.", "Accès direct à n'importe quel titre.", "M"),
        (4, "Stream Deck XL (32 touches) et modèles récents", "Affectation au-delà de 15 touches, molettes du Stream Deck +.", "Plus de commandes directes.", "F"),
        (5, "GPI / contacts secs", "Déclenchement par interface GPIO (mélangeur, tally).", "Automatisation avec le mélangeur.", "M"),
    ]))
    s += H2("3.6 Fiabilité et confort")
    s.append(ideas("F", [
        (1, "Sauvegarde automatique et récupération : réalisé en 1.2", "Sauvegarde toutes les N minutes, proposition de récupération après un arrêt brutal.", "Aucune perte de préparation.", "F"),
        (2, "Mode exploitation verrouillé", "Interface d'antenne seule, création bloquée pendant le direct.", "Supprime les manipulations accidentelles.", "F"),
        (3, "Annuler pour le chutier", "Annuler suppression, déplacement, renommage de titres et dossiers.", "Sécurité en préparation.", "M"),
        (4, "Journal d'antenne : réalisé en 1.2", "Historique horodaté des PLAY / OUT, textes, minuteurs (fichier texte à tabulations, ouvrable dans un tableur).", "Traçabilité, conformité aux demandes du client.", "F"),
        (5, "Médias manquants", "Liste des médias introuvables à l'ouverture avec relink.", "Diagnostic immédiat en arrivant en régie.", "F"),
    ]))
    s += H2("3.7 Performances, distribution, divers")
    s.append(ideas("X", [
        (1, "Rendu accéléré par la carte graphique", "Rendu et conversion KEY / FILL sur GPU (OpenGL ou Vulkan).", "Marge à 50 / 60 i/s et en UHD.", "E"),
        (2, "Installeur signé", "Signature de code de l'exécutable.", "Plus d'avertissement SmartScreen (certificat payant).", "F"),
        (3, "Mise à jour automatique", "Vérification et installation des nouvelles versions.", "Toujours la dernière version corrigée.", "M"),
        (4, "Audio des vidéos", "Lecture du son des MOV, en NDI et sur une sortie audio.", "Jingles et habillages sonores.", "M"),
        (5, "Version macOS packagée", "Application macOS signée prête à installer.", "Utilisation sur Mac en régie.", "M"),
        (6, "Aide intégrée", "Mode d'emploi accessible par F1 dans le logiciel.", "Autonomie des opérateurs.", "F"),
    ]))

    s += H1("4. Nouvelles suggestions")
    s.append(P("Une fiche par idée. Plus la situation est décrite précisément (ce qui s'est passé, ce qui a manqué), "
               "plus la solution proposée sera adaptée."))
    for n in range(1, 5):
        s.append(suggestion_sheet(n))

    s += H1("5. Retour d'expérience après exploitation")
    for q, h in (("Événement (nom, date, lieu, type de régie)", 30),
                 ("Durée d'utilisation et nombre de synthés diffusés", 24),
                 ("Ce qui a bien fonctionné", 60),
                 ("Ce qui a posé problème (renvoyer vers les fiches d'anomalie du protocole de test)", 60),
                 ("Fonctions manquantes ressenties pendant le direct", 60),
                 ("Ergonomie : ce qui a été lent, peu clair ou source d'erreur", 60),
                 ("Matériel associé (mélangeur, convertisseurs, réseau, Stream Deck) et remarques", 40)):
        s.append(KeepTogether([H3(q), TextField("rex", height=h, multiline=True), Spacer(1, 4)]))
    s.append(H3("Appréciation globale"))
    rows = [["Critère", "Très satisfaisant", "Satisfaisant", "À améliorer", "Insuffisant"]]
    for c in ("Fiabilité à l'antenne", "Qualité de l'incrustation (KEY / FILL)", "Rapidité de préparation",
              "Pilotage (Stream Deck, clavier, réseau)", "Facilité de prise en main"):
        rows.append([c] + [CheckBox("note") for _ in range(4)])
    s.append(table(rows, [6.6, 2.8, 2.6, 2.6, 2.4],
                   style_extra=[("ALIGN", (1, 1), (-1, -1), "CENTER"), ("VALIGN", (0, 1), (-1, -1), "MIDDLE")]))
    s.append(Spacer(1, 8))
    s.append(table([[P("<b>Nom, date</b>", "cell"), TextField("sign", height=16)]], [4.0, 13.0], header=False, zebra=False))
    return s
