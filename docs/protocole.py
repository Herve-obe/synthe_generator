"""Contenu du protocole de test."""
from doclib import H1, H2, H3, NAVY, CheckBox, P, TextField, box, bullets, code, cover, table, toc
from reportlab.lib import colors
from reportlab.platypus import KeepTogether, PageBreak, Spacer


def tests(prefix, rows):
    """Tableau de tests : N°, action, résultat attendu, OK, NOK, remarques (remplissables)."""
    data = [["N°", "Action / vérification", "Résultat attendu", "OK", "NOK", "Remarques"]]
    for num, action, expected in rows:
        data.append([f"<b>{prefix}{num}</b>", action, expected, CheckBox(f"{prefix}{num}_ok"),
                     CheckBox(f"{prefix}{num}_nok"), TextField(f"{prefix}{num}_rem", height=26, multiline=True)])
    return table(data, [1.0, 5.85, 5.3, 0.9, 1.05, 2.9],
                 style_extra=[("ALIGN", (3, 1), (4, -1), "CENTER"), ("VALIGN", (3, 1), (4, -1), "MIDDLE")])


def form(rows, label_w=5.0):
    data = [[P(f"<b>{label}</b>", "cell"), TextField(f"id_{i}", height=height, multiline=height > 20)]
            for i, (label, height) in enumerate(rows)]
    return table(data, [label_w, 17 - label_w], header=False, zebra=False)


def anomaly_sheet(n):
    rows = [[P(f"<b>Fiche d'anomalie n° {n}</b>", "head"), ""]]
    fields = [("Test concerné (N°)", 16), ("Date et heure", 16), ("Gravité", None),
              ("Description (ce qui se passe)", 52), ("Étapes pour reproduire", 52),
              ("Résultat attendu", 30), ("Reproductible ?", None), ("Contournement trouvé", 30),
              ("Capture / photo / fichier joint", 16)]
    for label, h in fields:
        if label == "Gravité":
            cell = table([[CheckBox("grav"), "Bloquant", CheckBox("grav"), "Majeur", CheckBox("grav"), "Mineur",
                           CheckBox("grav"), "Cosmétique"]], [0.6, 2.2, 0.6, 2.0, 0.6, 2.0, 0.6, 2.2],
                         header=False, zebra=False,
                         style_extra=[("GRID", (0, 0), (-1, -1), 0, colors.white), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")])
        elif label == "Reproductible ?":
            cell = table([[CheckBox("rep"), "Toujours", CheckBox("rep"), "Parfois", CheckBox("rep"), "Une seule fois"]],
                         [0.6, 2.2, 0.6, 2.0, 0.6, 3.0], header=False, zebra=False,
                         style_extra=[("GRID", (0, 0), (-1, -1), 0, colors.white), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")])
        else:
            cell = TextField(f"an{n}", height=h, multiline=h > 20)
        rows.append([P(f"<b>{label}</b>", "cell"), cell])
    t = table(rows, [4.6, 12.4], header=False, zebra=False,
              style_extra=[("SPAN", (0, 0), (-1, 0)), ("BACKGROUND", (0, 0), (-1, 0), NAVY)])
    return KeepTogether([t, Spacer(1, 12)])


def story(version):
    s = []
    s += cover("Protocole de test", "Recette avant exploitation et points à vérifier",
               [f"<b>Version du logiciel testée :</b> {version}",
                "<b>Pour :</b> technicien vidéo chargé de valider TitroCast en conditions réelles",
                "",
                "Document remplissable : cocher OK / NOK et saisir les remarques directement dans un lecteur PDF "
                "(Adobe Acrobat Reader, navigateur, Aperçu...) ou imprimer le document.",
                "",
                "Ce qui a déjà été vérifié par le développement : tests automatisés (sous Linux et Windows), autotest de "
                "l'exécutable Windows compilé (rendu, performance 1080p et 2160p, PNG / TGA, MOV alpha, NDI, accès USB "
                "Stream Deck), scénario d'interface. <b>N'ont pas été testés</b> : un vrai poste Windows avec écrans de "
                "sortie, un Stream Deck physique, la réception NDI par un mélangeur, la chaîne HDMI/SDI et le keyer. C'est l'objet de ce protocole."])
    s += toc()

    # ------------------------------------------------------------------ 1
    s += H1("1. Mode opératoire")
    s.append(bullets([
        "Dérouler les sections dans l'ordre : chaque section suppose les précédentes validées.",
        "Pour chaque test : réaliser l'action, comparer au résultat attendu, cocher <b>OK</b> ou <b>NOK</b>. "
        "Test non réalisé : laisser vide et l'indiquer en remarque (NT).",
        "Tout NOK fait l'objet d'une <b>fiche d'anomalie</b> (section 22), avec si possible une capture ou une photo "
        "et le fichier projet utilisé.",
        "Les tests de la section 17 (endurance) et 20 (répétition générale) se font en dernier, sur la configuration définitive.",
        "Durée indicative : une demi-journée pour les sections 3 à 16, plus l'endurance (2 h, sans surveillance continue).",
    ]))
    s.append(box("Gravité des anomalies", [
        "<b>Bloquant</b> : empêche l'exploitation (plantage, sortie noire, mauvais titre à l'antenne). "
        "<b>Majeur</b> : exploitable avec contournement. <b>Mineur</b> : gêne sans risque antenne. "
        "<b>Cosmétique</b> : présentation.",
        "Dans ce protocole, <b>Maj</b> désigne la touche <b>Shift</b> (majuscule, flèche vers le haut)."]))

    # ------------------------------------------------------------------ 2
    s += H1("2. Identification et matériel")
    s += H2("2.1 Configuration testée")
    s.append(form([("Testeur", 16), ("Date(s) du test", 16), ("Version TitroCast (Aide > À propos)", 16),
                   ("Ordinateur (modèle)", 16), ("Processeur / mémoire vive", 16),
                   ("Carte graphique / version du pilote", 16), ("Windows (version, build)", 16),
                   ("Écrans de sortie (modèle, résolution, fréquence)", 26),
                   ("Convertisseurs HDMI/SDI (modèle)", 16), ("Mélangeur / keyer (modèle, version)", 16),
                   ("Carte DeckLink (modèle, profil, version du pilote Desktop Video)", 16),
                   ("Référence / genlock (blackburst, tri-level, aucune)", 16),
                   ("Récepteur NDI (logiciel ou matériel)", 16), ("Stream Deck (modèle)", 16),
                   ("Réseau NDI (switch, débit)", 16), ("Format du projet testé (résolution, cadence)", 16)]))
    s += H2("2.2 Matériel et médias à préparer")
    s.append(table([
        ["Élément", "Usage dans les tests"],
        ["Image PNG 32 bits avec zones opaques, semi-transparentes et transparentes (ex. logo avec ombre douce)", "Ingest PNG, alpha, key"],
        ["Séquence TGA 32 bits numérotée (ex. logo animé, 50 à 250 images)", "Ingest séquence, cadence, boucle"],
        ["Vidéo MOV ProRes 4444 avec alpha, à la résolution et cadence du projet", "Ingest MOV alpha, lecture"],
        ["Vidéo MOV QuickTime Animation avec alpha (si disponible)", "Second codec alpha"],
        ["Vidéo MOV sans alpha (H.264 ou ProRes 422)", "Comportement sans alpha"],
        ["Moniteur de forme d'onde (mélangeur, moniteur, analyseur)", "Niveaux KEY et FILL"],
        ["Mélangeur avec keyer externe (entrées key et fill)", "Incrustation finale"],
        ["Carte DeckLink, câbles SDI, référence de la régie si disponible", "Sortie SDI KEY / FILL"],
        ["Récepteur NDI (mélangeur NDI, logiciel de visualisation NDI)", "Sortie NDI"],
        ["Stream Deck, téléphone ou tablette sur le réseau", "Pilotage"],
        ["Liste de noms réels de l'événement (accents, noms longs)", "Saisie live, ajustement"],
    ], [11, 6]))

    # ------------------------------------------------------------------ 3
    s += H1("3. Installation et démarrage")
    s.append(tests("A", [
        (1, "Télécharger TitroCast-Setup.exe et l'exécuter.", "SmartScreen peut avertir ; après « Exécuter quand même », l'assistant en français s'ouvre."),
        (2, "Installer avec les options par défaut, cocher l'icône bureau.", "Installation sans erreur ; raccourcis menu Démarrer et bureau présents, avec l'icône TitroCast (T bleu)."),
        (3, "Lancer l'autotest (commande ci-dessous).", "rapport.txt se termine par « RESULTAT : OK » ; ligne Stream Deck : « HID disponible »."),
        (4, "Lancer TitroCast.", "Ouverture en moins de 10 s, projet de démonstration chargé, aucune fenêtre d'erreur."),
        (5, "Aide > À propos.", "Logo TitroCast affiché ; version conforme à la version installée."),
        (6, "Pare-feu Windows : à la première ouverture, autoriser sur le réseau privé.", "TitroCast autorisé (nécessaire pour NDI et API HTTP)."),
        (7, "Fermer puis rouvrir TitroCast.", "Disposition des fenêtres conservée ; dernier projet rouvert s'il a été enregistré."),
        (8, "Regarder la barre des tâches, un projet .titrocast dans l'explorateur et la télécommande web (section 15).",
         "Icône TitroCast dans la barre des tâches, sur le fichier .titrocast et dans l'onglet du navigateur."),
    ]))
    s.append(code('"C:\\Program Files\\TitroCast\\TitroCast.exe" --selftest %USERPROFILE%\\Desktop\\rapport.txt'))

    # ------------------------------------------------------------------ 4
    s += H1("4. Interface et chutier")
    s.append(tests("B", [
        (1, "Vérifier les 5 zones : chutier, création, propriétés, sorties KEY / FILL, saisie live.", "Toutes visibles et lisibles en 1920x1080 avec mise à l'échelle Windows 100 % et 125 %."),
        (2, "Détacher la visu des sorties (Fenêtres > Détacher) et la placer sur un 2e écran de contrôle.", "Fenêtre flottante fonctionnelle, moniteurs à jour."),
        (3, "Créer un dossier, le renommer (double-clic), le supprimer.", "Opérations correctes ; impossible de supprimer le dernier dossier."),
        (4, "+ Bandeau, + Vide, Dupliquer, Supprimer un titre.", "Vignettes mises à jour, numérotation correcte."),
        (5, "Glisser la 1re vignette entre la 3e et la 4e sans lâcher, puis lâcher ; recommencer dans le vide après la dernière.",
         "Barre orange d'insertion entre la 3e et la 4e pendant le glisser (après la dernière dans le vide) ; au lâcher, la vignette "
         "prend cette place ; grille alignée ; nouvel ordre respecté par NEXT / PREVIOUS."),
        (6, "Clic droit > Déplacer vers un autre dossier.", "Titre déplacé, absent du dossier d'origine."),
        (7, "Cliquer un titre.", "Cadre vert NEXT sur la vignette ; titre affiché dans la création ; « Suivant » mis à jour dans la visu."),
        (8, "Modifier un texte dans la création.", "Vignette du chutier mise à jour en moins d'une seconde."),
    ]))

    # ------------------------------------------------------------------ 5
    s += H1("5. Création graphique")
    s.append(tests("C", [
        (1, "Outil Texte : cliquer, taper un texte avec accents (é è à ç ù ÉÀ), apostrophe et tiret.", "Texte affiché correctement, sans caractère manquant."),
        (2, "Changer police, taille, gras, italique, alignements gauche / centre / droite.", "Rendu conforme dans la création, la vignette et la visu."),
        (3, "Texte long avec « Ajuster à la largeur » coché puis décoché.", "Coché : le texte reste dans son bloc. Décoché : il déborde."),
        (4, "Contour, ombre portée, interlettrage sur un texte.", "Effets visibles, contour régulier sans artefact."),
        (5, "Champs {HEURE}, {HM}, {DATE} ; passer le titre à l'antenne.", "Heure qui avance chaque seconde à l'antenne ; date correcte."),
        (6, "Rectangle (glisser, Maj = carré), coins arrondis.", "Forme dessinée ; Maj donne un carré parfait."),
        (7, "Ellipse avec Maj, puis bouton « Rendre circulaire ».", "Cercle parfait (largeur = hauteur)."),
        (8, "Ligne (Maj = horizontale), triangle.", "Formes conformes, épaisseur réglable."),
        (9, "Poignées de redimensionnement, Maj (Shift) pour conserver les proportions.", "Redimensionnement fluide et précis."),
        (10, "Déplacement aux flèches (1 px), Maj + flèches (10 px), aimantation au centre.", "Pas de 1 et 10 px ; repère magenta au centre."),
        (11, "Rotation, opacité calque, Visible, Verrouillé.", "Rotation autour du centre ; élément verrouillé non déplaçable."),
        (12, "Calques : premier plan, arrière-plan, monter, descendre.", "Ordre d'empilement modifié."),
        (13, "Ctrl+Z / Ctrl+Y sur 10 modifications variées.", "Retour arrière et rétablissement corrects."),
        (14, "Zones de sécurité affichées ; placer un bandeau dans la zone graphisme 90 %.", "Bandeau entièrement visible sur le moniteur du mélangeur."),
    ]))
    s += H2("5.1 Couleurs RGB et transparence")
    s.append(tests("D", [
        (1, "Saisir R 255, G 0, B 0 dans le panneau couleur.", "Rouge pur ; code hexadécimal #FF0000."),
        (2, "Saisir un code hexadécimal (ex. #1E90FF) puis Entrée.", "Composantes R, G, B mises à jour."),
        (3, "Opacité d'un rectangle blanc à 100 %, 50 %, 0 %.", "KEY du rectangle à 100 %, environ 50 %, 0 % à la forme d'onde."),
        (4, "Nuancier : sélecteur complet avec canal alpha.", "Couleur et alpha appliqués à l'élément."),
        (5, "Opacité de couleur 50 % + opacité calque 50 %.", "Opacité résultante d'environ 25 % sur le KEY."),
    ]))

    # ------------------------------------------------------------------ 6
    s += H1("6. Ingest des médias")
    s.append(tests("E", [
        (1, "+ PNG/TGA : PNG 32 bits avec ombre douce.", "Alpha conservé : zones transparentes et dégradé d'ombre corrects sur le KEY."),
        (2, "+ PNG/TGA : image TGA 32 bits (avec et sans compression RLE si possible).", "Image correcte, ni inversée ni décalée, alpha conservé."),
        (3, "+ Séq. TGA : choisir une image au milieu de la séquence.", "Toute la séquence détectée (nombre d'images affiché dans le nom et les Infos)."),
        (4, "Séquence importée, PLAY sans rien régler ; puis OUT, Fin de lecture Boucle, PLAY.", "D'abord lecture unique à la bonne vitesse, "
                                                                                              "dernière image tenue ; puis boucle sans image noire."),
        (5, "+ MOV : ProRes 4444 avec alpha.", "Infos : codec prores, format « yuva... » ; transparence correcte à l'antenne."),
        (6, "+ MOV : QuickTime Animation avec alpha.", "Infos : format « argb » ou équivalent ; transparence correcte."),
        (7, "+ MOV sans alpha (H.264 ou ProRes 422).", "Vidéo opaque (KEY blanc sur toute la surface de la vidéo), pas de plantage."),
        (8, "Vidéo en fin de lecture Boucle, à l'antenne pendant 3 boucles complètes.", "Pas de saut ni d'image noire au bouclage ; durée conforme."),
        (9, "Ajustement Contenir / Remplir / Étirer ; Taille d'origine.", "Comportements conformes."),
        (10, "Renommer le fichier source d'un média puis rouvrir le projet.", "Le média n'est plus affiché ; pas de plantage."),
        (11, "Copier le dossier projet + médias sur une autre machine ou un autre disque, ouvrir le projet.", "Médias retrouvés automatiquement (chemins relatifs)."),
        (12, "Image ou vidéo 4K dans un projet HD.", "Réduction à la taille de l'image de sortie ; pas de ralentissement excessif."),
    ]))
    s += H2("6.1 Lecture des médias : points IN / OUT et fin de lecture (1.2.2)")
    s.append(tests("E", [
        (13, "Importer un MOV, le mettre à l'antenne sans rien régler.", "Lecture unique, puis dernière image tenue (pas de boucle)."),
        (14, "Barre de lecture : déplacer le curseur, puis Lecture.", "L'image suit le curseur dans la fenêtre de création ; "
                                                                      "la lecture d'essai s'arrête au point OUT ; l'antenne n'est pas touchée."),
        (15, "Déplier « Découpe IN / OUT », marquer IN à 2 s et OUT à 4 s (repère hh:mm:ss:ii), PLAY.", "L'antenne démarre à l'image du IN et tient l'image du OUT ; "
                                                                        "fenêtre de création = image du IN."),
        (16, "Fin de lecture Boucle, PLAY, observer 3 boucles.", "Boucle propre de IN à OUT, sans image noire."),
        (17, "Fin de lecture Disparaître, sur un titre avec un bandeau texte.", "À la fin du média, seule la vidéo disparaît ; "
                                                                               "le bandeau reste à l'antenne."),
        (18, "Fin de lecture Sortie automatique du titre, transition de sortie en fondu.", "OUT automatique à la fin du média, "
                                                                                          "avec le fondu ; ligne AUTO dans le journal."),
        (19, "PAUSE (F3) pendant la lecture, puis reprise ; PLAY du même titre après un OUT.", "Vidéo figée puis reprise au même "
                                                                                              "point ; nouveau PLAY : reprise au IN."),
        (20, "Ouvrir un projet enregistré en 1.2.1 contenant une vidéo en boucle.", "La vidéo reste en Boucle (réglage conservé)."),
        (21, "Vidéo MP4 H.264 (1 min ou plus) : glisser le curseur de la barre de lecture d'un bout à l'autre, puis Lecture.",
         "Interface fluide pendant le glissé ; image exacte moins d'une seconde après l'arrêt ; lecture d'essai à vitesse normale."),
        (22, "Vidéo à l'antenne (IN / OUT réglés) : lire la ligne Média de la visu, PAUSE, reprise.", "Décompte jusqu'à "
                                                                                                    "00:00:00:00 au point OUT ; figé en pause ; « (boucle) » si la vidéo boucle."),
        (23, "Importer une vidéo, puis une séquence, qui commencent au noir (ou transparentes).", "En moins de 2 s, la vignette du "
                                                                                                "chutier montre la première image visible ; la fenêtre de création garde l'image du IN."),
        (24, "MP4 H.264 1080p, IN à 8 s : mettre le titre en attente, attendre 1 s, PLAY.", "La première image diffusée est "
                                                                                             "celle du IN, sans image noire ni saut."),
        (25, "Même titre, mode PowerPoint : NEXT depuis le titre précédent à l'antenne, puis PLAY juste après une mise "
             "en attente.", "Sorties jamais figées (le reste du titre et les minuteurs continuent) ; la vidéo démarre sur "
                            "l'image du IN ; le décompte de la ligne Média part de la durée entière."),
        (26, "Propriétés d'une vidéo, groupe Lecture (1.3.5).", "Visibles : Fin de lecture, Position, Lecture. Repliée : "
                                                                 "« Découpe IN / OUT : fichier entier » ; un clic la déplie (Aller à, "
                                                                 "Marquer, Effacer, Point IN / OUT) ; après un réglage, l'en-tête "
                                                                 "affiche IN, OUT et la durée jouée."),
    ]))

    # ------------------------------------------------------------------ 7
    s += H1("7. Antenne et commandes")
    s.append(P("Réaliser ces tests à la souris (boutons de la visu), puis vérifier les mêmes commandes au clavier (F1 à F7) "
               "et, en section 14, au Stream Deck."))
    s.append(tests("F", [
        (1, "Sélectionner un titre, PLAY.", "Titre à l'antenne : cadre rouge PGM, pavé « À L'ANTENNE », visible sur FILL / KEY."),
        (2, "Mode PowerPoint actif, titre à l'antenne : NEXT.", "Le titre suivant passe directement à l'antenne."),
        (3, "PREVIOUS.", "Le titre précédent passe à l'antenne."),
        (4, "NEXT sur le dernier titre du dossier, PREVIOUS sur le premier.", "Rien ne change (pas de bouclage), pas d'erreur."),
        (5, "Mode PowerPoint désactivé (Fichier > Paramètres > Comportement, Ctrl+,) : NEXT pendant l'antenne.", "Seul le titre en attente change ; l'antenne ne bouge pas jusqu'au PLAY."),
        (6, "Titre contenant une vidéo : PAUSE, puis PAUSE.", "Vidéo figée (pavé EN PAUSE orange), puis reprise au même point."),
        (7, "PAUSE puis PLAY sur le même titre.", "Reprise de la lecture, pas de relance du titre."),
        (8, "FOLDER NEXT puis FOLDER PREV. (plusieurs fois).", "Dossier suivant ou précédent affiché, 1er titre en attente, antenne "
                                                                 "inchangée ; bouclage aux extrémités."),
        (9, "OUT.", "Sortie du titre avec sa transition ; pavé HORS ANTENNE ; KEY entièrement noir."),
        (10, "Maj+F2 (tout effacer) pendant une transition.", "Antenne vidée immédiatement."),
        (11, "Clic droit sur une vignette > Mettre à l'antenne.", "Titre à l'antenne."),
        (12, "Raccourcis F1 à F7 avec le focus dans un champ de propriétés ou de saisie live.", "Les commandes d'antenne fonctionnent quand même."),
        (13, "Télécommande de présentation (Page préc. / Page suiv.).", "PREVIOUS / NEXT."),
        (14, "Enchaîner 20 NEXT / PREVIOUS rapides.", "Aucun blocage ; l'état final correspond aux appuis."),
        (15, "Lire les boutons de la visu des sorties.", "De gauche à droite : PLAY, OUT, PAUSE, PREVIOUS, NEXT, FOLDER PREV., "
                                                        "FOLDER NEXT, avec leur touche F1 à F7 dans le même ordre."),
    ]))
    s += H2("7.1 Verrou du titrage (1.2.1)")
    s.append(tests("F", [
        (15, "PLAY (F1) sur un titre.", "Cadenas rouge « Titrage verrouillé (antenne) » ; fenêtre de création voilée, outils, "
                                       "Propriétés et menu Édition grisés ; mention « À L'ANTENNE : titrage verrouillé »."),
        (16, "Titrage verrouillé : cliquer dans le canevas, Suppr, flèches, Ctrl+Z, Ctrl+D.", "Aucune modification du titre à "
                                                                                           "l'antenne."),
        (17, "Titrage verrouillé : Saisie live, clic sur un titre du chutier, F9.", "Restent actifs : texte modifié à l'antenne, "
                                                                                 "titre suivant en attente, minuteur lancé."),
        (18, "Cliquer sur le cadenas, modifier un élément.", "Bouton gris « Titrage déverrouillé » ; zone utilisable ; "
                                                             "modification diffusée (édition en direct)."),
        (19, "Zone déverrouillée : NEXT (mode PowerPoint) ou PLAY d'un autre titre, puis même test via Stream Deck "
             "et télécommande web.", "Le verrou se réactive à chaque passage IN, quelle que soit la commande."),
        (20, "OUT (F2). Puis Ctrl+L hors antenne, Maj+F2, Ctrl+L.", "Après OUT, verrou relâché. Verrou manuel conservé "
                                                                  "après Maj+F2, retiré par Ctrl+L. Lignes VERROU dans le journal."),
    ]))

    # ------------------------------------------------------------------ 8
    s += H1("8. Transitions et sortie automatique")
    s.append(tests("G", [
        (1, "Transition Cut en entrée et en sortie.", "Apparition et disparition à l'image près."),
        (2, "Fondu 12 images en entrée et en sortie.", "Fondu régulier de 0,48 s à 25 i/s, sans saut."),
        (3, "Glissés gauche, droite, bas, haut.", "Mouvement fluide, sans saccade visible sur le moniteur du mélangeur."),
        (4, "Titre A à l'antenne (fondu de sortie), NEXT vers titre B (glissé d'entrée).", "Enchaînement croisé propre : A sort pendant que B entre."),
        (5, "Sortie auto à 5 s.", "Le titre sort seul après 5 s ; PAUSE suspend le décompte."),
        (6, "Changer la durée des transitions pendant que le titre est à l'antenne.", "Pris en compte au passage suivant, pas d'erreur."),
    ]))

    # ------------------------------------------------------------------ 9
    s += H1("9. Saisie live")
    s.append(tests("H", [
        (1, "Cible PGM, « Direct à chaque frappe » coché : modifier le NOM à l'antenne.", "Chaque caractère apparaît immédiatement en sortie."),
        (2, "Décocher « Direct », modifier puis Entrée (ou Envoyer).", "Rien ne change avant la validation ; mise à jour à la validation."),
        (3, "Cible NEXT : préparer le titre suivant, puis PLAY.", "Le titre part avec le texte préparé ; l'antenne précédente n'a pas été modifiée."),
        (4, "Nom très long avec « Ajuster à la largeur ».", "Le texte reste dans le bandeau."),
        (5, "Accents, majuscules accentuées, caractères spéciaux (« ’ » œ ß -).", "Affichage correct dans la police utilisée."),
        (6, "Édition en direct désactivée : modifier le titre à l'antenne dans la création.", "Sortie inchangée jusqu'au prochain PLAY ; la saisie live agit toujours sur l'antenne."),
    ]))

    # ------------------------------------------------------------------ 10
    s += H1("10. Sorties écran KEY / FILL")
    s.append(box("Préparation", [
        "Écrans de sortie à la résolution du projet, fréquence compatible (50 Hz pour 25 / 50 i/s), mise à l'échelle 100 %, "
        "carte graphique en RGB pleine plage, aucune amélioration d'image active. Affecter les écrans dans "
        "Sorties > Paramètres."], "note"))
    s.append(tests("I", [
        (1, "Affecter FILL et KEY à deux écrans distincts.", "Deux images plein écran, sans bordure ni curseur, sur les bons écrans."),
        (2, "Titre blanc opaque à l'antenne, mesurer à la forme d'onde.", "KEY : blanc à 100 % sur l'élément, 0 % ailleurs. Pas de plafond vers 92 %."),
        (3, "FILL : vérifier le noir hors synthé.", "Noir à 0 %, pas de noir relevé ni écrasé."),
        (4, "Rectangle gris clair à 50 % d'opacité, FILL shaped, keyer en shaped.", "Incrustation à 50 % propre, sans halo."),
        (5, "Même test en FILL unshaped, keyer en unshaped.", "Résultat identique au test I4."),
        (6, "Réglages volontairement croisés (shaped / unshaped).", "Halo visible : confirme que le réglage du keyer doit correspondre."),
        (7, "Texte blanc fin antialiasé sur image claire puis sombre.", "Bords nets, pas de liseré noir ni blanc."),
        (8, "Ligne verticale de 1 px : contrôler l'alignement KEY / FILL.", "Ligne parfaitement découpée, sans décalage d'un pixel."),
        (9, "Élément en mouvement (glissé, vidéo) : observer les bords au keyer.", "Pas de « fantôme » ni bord découpé en retard : KEY et FILL synchrones."),
        (10, "Logo avec ombre douce (PNG).", "Ombre en semi-transparence correcte au mélangeur."),
        (11, "Débrancher puis rebrancher un écran de sortie.", "Sortie rétablie seule quelques secondes après le rebranchement, sans action (voir 18.1)."),
        (12, "Contrôler qu'aucune notification Windows ni fenêtre ne passe sur les écrans de sortie.", "Écrans de sortie toujours propres."),
    ]))
    s.append(box("Si le test I9 échoue (décalage KEY / FILL)",
                 "C'est la limite connue des sorties par deux écrans de carte graphique. Solutions : utiliser les flux NDI "
                 "FILL + KEY (section 11), la sortie SDI sur carte DeckLink (section 12), ou un mélangeur ou un "
                 "convertisseur qui resynchronise les entrées.", "warn"))

    # ------------------------------------------------------------------ 11
    s += H1("11. Sortie NDI")
    s.append(tests("J", [
        (1, "Activer NDI, mode « Les 3 flux ».", "Sources « TitroCast », « TitroCast FILL », « TitroCast KEY » visibles sur le récepteur."),
        (2, "Recevoir le flux avec alpha sur un récepteur qui gère l'alpha.", "Synthé incrusté avec transparence correcte (bords, semi-transparences)."),
        (3, "Recevoir FILL et KEY séparés et les utiliser au keyer.", "Incrustation propre, KEY à 100 % sur les zones opaques."),
        (4, "Visu des sorties : nombre de connexions NDI.", "Nombre conforme aux récepteurs connectés."),
        (5, "Cadence : comparer le mouvement d'un glissé en NDI et en sortie écran.", "Mouvement fluide, sans image répétée ou sautée de façon visible."),
        (6, "Latence : estimer le délai entre PLAY et l'apparition côté récepteur.", "Délai stable, noté en remarque (ex. en images)."),
        (7, "Changer le nom de la source NDI puis valider.", "Nouveau nom visible sur le récepteur."),
        (8, "Débrancher puis rebrancher le câble réseau.", "Le flux revient sans redémarrer TitroCast (relancer les sorties si besoin)."),
        (9, "Charge réseau avec les 3 flux pendant 10 min.", "Pas de perte d'images ; débit compatible avec le réseau."),
        (10, "Titre animé à l'antenne, écrans FILL et KEY actifs : Paramètres, activer NDI, valider ; changer le mode NDI, "
             "valider ; désactiver NDI, valider (1.3.5).", "Aucune coupure ni image sautée sur les écrans FILL et KEY ; "
                                                          "indicateur Charge sans image sautée ; visu : « ouverture en cours » puis les flux."),
        (11, "Après chaque validation du test J10, regarder la visu FILL / KEY / PROGRAMME.",
         "La visu suit l'antenne. Si elle se fige ou devient noire : noter les étapes exactes et joindre le journal du jour "
         "(Aide > Ouvrir le dossier des journaux)."),
    ]))

    # ------------------------------------------------------------------ 12
    s += H1("12. Sortie SDI KEY / FILL (carte DeckLink)")
    s.append(box("Préparation", [
        "Pilote Blackmagic Desktop Video installé ; carte visible dans Desktop Video Setup avec un profil qui autorise le "
        "keyer externe si la carte le permet. Projet en 1920 x 1080 à 25 i/s. Câbler FILL et KEY vers le mélangeur, "
        "brancher la référence de la régie sur la carte si elle a une entrée REF. Noter modèle, profil et pilote en 2.1."]))
    s.append(tests("Q", [
        (1, "Autotest (commande de la section 3) avec la carte installée.", "Ligne « DeckLink (pilote) » : la ou les sorties de la carte sont listées, avec « keyer externe » si disponible."),
        (2, "Paramètres > Sortie SDI DeckLink : vérifier la liste des sorties et des modes vidéo.", "Sorties de la carte présentes ; modes 1080i50 et 1080p25 proposés."),
        (3, "Mode keyer externe, mode vidéo automatique, valider.", "Visu : « SDI : » suivi du nom de la carte, « (keyer externe) 1080i50 » ; pas d'erreur dans la barre d'état."),
        (4, "Identifier les connecteurs FILL et KEY de la carte.", "FILL et KEY présents sur les entrées prévues du mélangeur (noter les connecteurs)."),
        (5, "PLAY d'un bandeau, keyer du mélangeur réglé comme le type de fill.", "Incrustation propre, sans halo ni liseré."),
        (6, "Forme d'onde : KEY sur un rectangle blanc opaque, puis hors du synthé.", "KEY à 100 % (940 en 10 bits) et à 0 % (64), sans dépassement."),
        (7, "Rectangle gris à 50 % d'opacité.", "KEY à environ 50 % ; rendu identique à la visu PROGRAMME."),
        (8, "Glissé gauche et fondu en boucle : observer le bord du synthé.", "Aucun décalage entre KEY et FILL, mouvement fluide."),
        (9, "Mélangeur verrouillé sur la référence : état affiché dans la visu.", "« réf. verrouillée » si la carte a une référence ; incrustation sans saut ni roulement."),
        (10, "Mode vidéo 1080p25 au lieu de 1080i50 (si le mélangeur l'accepte).", "Sortie conforme au nouveau mode après validation."),
        (11, "Mode deux sorties (si la carte en a deux) : FILL et KEY sur deux sorties.", "Incrustation correcte ; noter tout décalage KEY / FILL en remarque."),
        (12, "Choisir une sortie sans keyer externe en mode keyer externe.", "Message clair dans les paramètres et refus d'ouvrir la sortie, sans plantage."),
        (13, "Ouvrir Media Express (ou un autre logiciel sur la carte), puis Sorties > Relancer les sorties.", "Message qui dit de fermer Media Express ; après sa fermeture, sortie SDI rétablie seule en 10 s au plus."),
        (14, "Vidéo MOV alpha + séquence TGA à l'antenne pendant 10 min.", "Compteur « images manquées » à 0 (ou noté en remarque)."),
        (15, "Débrancher puis rebrancher le câble SDI FILL.", "Signal rétabli dès le rebranchement, sans action dans TitroCast."),
        (16, "SDI, écrans et NDI actifs en même temps.", "Les trois sorties identiques ; pas d'images manquées."),
    ]))

    # ------------------------------------------------------------------ 13 (v1.2)
    s += H1("13. Fonctions de la version 1.2")
    s.append(P("Préparer un titre de test contenant un texte, un minuteur (canal A, compte à rebours de 2 min, alerte à "
               "30 s) et un QR code pointant vers une adresse connue. Avoir un téléphone pour lire le QR code."))
    s += H2("13.1 Minuteurs")
    s.append(tests("R", [
        (1, "PLAY du titre, puis F9.", "Le compte à rebours démarre ; la visu et les sorties défilent seconde par seconde."),
        (2, "F9 à nouveau, attendre 10 s, F9.", "Pause : l'affichage est figé, puis reprend sans saut."),
        (3, "Laisser descendre sous 30 s, puis jusqu'à zéro.", "Couleur d'alerte sous 30 s ; couleur de fin à zéro ; puis -00:01, -00:02... (dépassement)."),
        (4, "Maj+F9.", "Retour à 02:00."),
        (5, "Chronométrer 5 min avec une horloge de référence (téléphone, horloge de régie).", "Écart inférieur à 1 s (noter l'écart)."),
        (6, "Mettre le même canal A dans un second titre, passer de l'un à l'autre à l'antenne.", "Le décompte continue sans remise à zéro."),
        (7, "Cocher « Départ automatique au PLAY », OUT puis PLAY.", "Le minuteur repart de la durée complète au PLAY."),
        (8, "Mode horloge et mode chronomètre.", "Heure de la machine ; temps écoulé depuis le départ."),
    ]))
    s += H2("13.2 QR code")
    s.append(tests("S", [
        (1, "Lire le QR code sur l'écran de sortie (ou le retour du mélangeur) avec 2 téléphones différents.", "L'adresse attendue s'ouvre."),
        (2, "Modifier le contenu dans la saisie live (champ « (QR) »).", "Le QR code change à l'antenne ; la nouvelle adresse est lue."),
        (3, "Réduire la taille jusqu'à l'échec de lecture depuis la position du public.", "Noter la taille minimale lisible (px) en remarque."),
        (4, "KEY du QR code à la forme d'onde.", "Fond opaque à 100 % (si fond opaque), aucun liseré."),
    ]))
    s += H2("13.3 Mires de contrôle")
    s.append(tests("T", [
        (1, "Sorties > Mire de contrôle > Barres EBU.", "Toutes les sorties (écrans, SDI, NDI) affichent les barres ; pavé « MIRE ACTIVE »."),
        (2, "Vecteurscope et forme d'onde du FILL sur les barres.", "Barres à 75 % dans leurs cibles, blanc à 100 %, noir à 0 %."),
        (3, "Rampe de KEY : forme d'onde du KEY.", "11 paliers réguliers de 0 à 100 % (environ 10 % par palier)."),
        (4, "Rampe de KEY : image après le keyer du mélangeur, sur un fond connu.", "Transparences progressives, sans saut ; accord shaped / unshaped validé."),
        (5, "Grille : cadres 93 % et 90 % sur le moniteur du mélangeur et l'écran de salle.", "Cadres entièrement visibles ; noter un recadrage éventuel."),
        (6, "Mire > Aucune (programme).", "Retour immédiat à l'antenne en cours."),
    ]))
    s += H2("13.4 Sortie preview (PVW)")
    s.append(tests("U", [
        (1, "Paramètres > Preview (PVW) : écran, NDI ou sortie SDI libre.", "La sortie PVW affiche le titre en attente, sur noir."),
        (2, "Cliquer un autre titre dans le chutier.", "Le PVW change immédiatement."),
        (3, "PLAY puis NEXT (mode PowerPoint désactivé).", "Le PGM montre le titre diffusé, le PVW le titre suivant."),
        (4, "SDI PVW : choisir la même sortie que le programme.", "Message « sortie déjà utilisée par le programme », pas de plantage."),
    ]))
    s += H2("13.5 Import d'un tableau CSV / Excel")
    s.append(tests("V", [
        (1, "Fichier .xlsx de 20 intervenants (NOM, FONCTION), gabarit bandeau, importer.", "20 bandeaux, noms corrects, accents corrects."),
        (2, "Même liste exportée en CSV depuis Excel (séparateur point-virgule).", "Résultat identique au .xlsx."),
        (3, "Corriger une fonction et ajouter une ligne dans le fichier, puis Resynchroniser.", "Correction appliquée, nouveau titre ajouté, titre en attente à sa place."),
        (4, "Colonne PHOTO avec des noms de fichiers d'images du même dossier.", "Chaque bandeau affiche la bonne photo ; cellule vide = pas de cadre."),
        (5, "Ouvrir un ancien fichier .xls.", "Message demandant un .xlsx ou un CSV, pas de plantage."),
    ]))
    s += H2("13.6 Sauvegarde de secours et journal")
    s.append(tests("W", [
        (1, "Modifier le projet sans enregistrer, attendre 70 s, fermer TitroCast par le Gestionnaire des tâches (Fin de tâche).", "Au relancement : proposition de restaurer, avec l'heure de la copie."),
        (2, "Accepter la restauration.", "Modifications retrouvées ; projet marqué modifié ; Ctrl+S enregistre au bon emplacement."),
        (3, "Fermer normalement puis relancer.", "Aucune proposition de restauration."),
        (4, "Aide > Ouvrir le dossier des journaux, ouvrir le journal du jour.", "PLAY, OUT, textes saisis, minuteurs, mires présents avec l'heure."),
        (5, "Débrancher le câble d'une sortie ou couper un récepteur NDI pendant l'antenne.", "Une seule ligne d'erreur dans le journal (pas une par image) si la sortie remonte une erreur."),
    ]))

    # ------------------------------------------------------------------ 14
    s += H1("14. Stream Deck")
    s.append(tests("K", [
        (1, "Logiciel Elgato fermé, Stream Deck branché, lancer TitroCast.", "Barre d'état : modèle du Stream Deck ; touches illustrées."),
        (2, "Ligne du haut par défaut (MK.2) : PLAY, OUT, PAUSE, PREVIOUS, NEXT.", "Chaque touche déclenche "
                                                                                  "la bonne commande ; libellés entiers, non coupés."),
        (3, "État des touches.", "PLAY rouge à l'antenne ; PAUSE ambre, plus vif avec EN PAUSE en pause ; touche 4 lisible (PREV.) ; nom du titre suivant lisible."),
        (4, "Paramètres > Contrôle : modèle branché proposé dans « Disposition pour » ; modifier une touche et la "
            "luminosité, valider.", "Changement immédiat après validation ; les autres modèles gardent leur disposition."),
        (5, "Débrancher puis rebrancher le Stream Deck pendant l'antenne.", "Barre d'état « non connecté (détection "
                                                                             "automatique) », puis pilotage rétabli seul en 2 s environ ; "
                                                                             "journal : lignes STREAM DECK ; antenne non perturbée."),
        (6, "Logiciel Elgato ouvert en même temps.", "TitroCast indique « non connecté », sans plantage."),
        (7, "Appuis rapides et répétés (20 appuis).", "Aucun appui perdu, aucun blocage."),
        (8, "Affecter MINUT. A, RAZ A et MIRE à trois touches.", "MINUT. A démarre / arrête et affiche le temps (vert, orange, rouge) ; MIRE bascule les barres."),
        (9, "Stream Deck jamais branché sur ce PC : le brancher TitroCast ouvert (1.3.5).", "Repris seul dès que Windows a "
                                                                                          "installé le pilote (quelques secondes), sans redémarrer TitroCast."),
        (10, "Projet de plusieurs dossiers : touches DOSSIER (ligne 2 du MK.2) (1.4.0).", "Un dossier par touche, le "
             "dossier en cours plus clair ; un appui affiche ses titres sur les touches TITRE, sans rien changer à l'antenne."),
        (11, "Appuyer sur une touche TITRE, puis de nouveau sur la même.", "Le titre passe à l'antenne avec sa transition "
             "d'entrée, touche rouge ; le second appui ne fait rien (pas de nouvelle transition)."),
        (12, "Titre en attente : sa touche.", "Verte, comme le badge NEXT du chutier ; les autres titres en gris."),
        (13, "Propriétés > Titre : Nom Stream Deck « S. MARTIN » ; enregistrer, rouvrir le projet.", "La touche affiche "
             "S. MARTIN aussitôt et après réouverture ; vide : nom du titre. Nom long : réparti sur plusieurs lignes, non coupé."),
        (14, "Dossier de plus de titres que de touches TITRE.", "Dernière touche AUTRES TITRES (page 1/2) : passe à la "
             "page suivante ; NEXT fait aussi défiler les pages."),
        (15, "Stream Deck XL, + ou + XL (si disponible) : disposition par défaut.", "Conforme au tableau 12.1 du mode "
             "d'emploi. + et + XL : molette 1 = dossiers (appui : OUT), molette 2 = titre en attente (appui : PLAY)."),
    ]))

    # ------------------------------------------------------------------ 13
    s += H1("15. API HTTP, télécommande web, Companion")
    s.append(tests("L", [
        (1, "Depuis un téléphone : http://&lt;IP&gt;:8765/", "Télécommande affichée ; état mis à jour deux fois par seconde."),
        (2, "Boutons de la télécommande web.", "Commandes exécutées."),
        (3, "Navigateur : /api/text?name=NOM&amp;value=Test%20direct", "Le texte NOM du titre à l'antenne change."),
        (4, "/api/status", "JSON conforme à l'état réel."),
        (5, "Bitfocus Companion, module Generic HTTP, action GET /api/next (si utilisé).", "Commande exécutée depuis Companion."),
        (6, "Décocher « Accessible depuis le réseau ».", "La télécommande n'est plus joignable depuis un autre appareil."),
        (7, "Télécommande : formulaire « À l'antenne », modifier un champ, ENVOYER TOUT.", "Le texte change à l'antenne ; le formulaire suit le changement de titre."),
        (8, "Télécommande : minuteur A Départ / pause, +1 min, RAZ.", "Commandes exécutées ; temps affiché identique à l'antenne."),
        (9, "/api/pattern?name=bars puis /api/pattern?name=off", "Barres sur les sorties, puis retour au programme."),
    ]))

    # ------------------------------------------------------------------ 14
    s += H1("16. Projets et sauvegarde")
    s.append(tests("M", [
        (1, "Enregistrer sous (Ctrl+Maj+S), fermer, rouvrir le projet.", "Tous les dossiers, titres, réglages et médias retrouvés."),
        (2, "Double-clic sur un fichier .titrocast dans l'explorateur.", "TitroCast s'ouvre avec ce projet (si association cochée)."),
        (3, "Fermer avec des modifications non enregistrées.", "Proposition d'enregistrer ; Annuler conserve la session."),
        (4, "Changer la résolution ou la cadence dans les paramètres.", "Projet marqué modifié, sorties recréées au nouveau format."),
        (5, "Projet de 10 dossiers et 100 titres.", "Navigation fluide ; ouverture et enregistrement en quelques secondes."),
    ]))

    # ------------------------------------------------------------------ 15
    s += H1("17. Performances et endurance")
    s.append(P("Ouvrir le Gestionnaire des tâches (onglet Performances et Détails) pendant ces tests."))
    s.append(tests("N", [
        (1, "Titre lourd à l'antenne (MOV 1080p alpha + séquence TGA + textes), NDI 3 flux, 2 écrans, à la cadence du projet.", "Lecture fluide sur les moniteurs du mélangeur ; noter l'utilisation processeur."),
        (2, "Même test à 50 i/s (ou 59,94 i/s) si cette cadence est utilisée.", "Lecture fluide ; sinon noter la limite observée."),
        (3, "Endurance : 2 h en boucle (sortie auto ou NEXT réguliers), vidéo en boucle.", "Aucun plantage ; mémoire stable (pas d'augmentation continue)."),
        (4, "Pendant l'endurance, éditer et saisir en live régulièrement.", "Interface réactive, pas de saccade à l'antenne."),
        (5, "Noter la mémoire utilisée au début et à la fin de l'endurance.", "Écart faible (consigner les valeurs en remarque)."),
    ]))
    s += H2("17.1 Charge et 4K (1.2.3)")
    s.append(tests("N", [
        (6, "Autotest (commande de la section 3) : lire la ligne « Performance ».", "Temps en 1080p et 2160p affichés, avec le détail FILL, KEY, NDI alpha ; noter les valeurs. "
                                                                   "« dans le budget » en 1080p (8 ms) ; en 2160p (20 ms) si la 4K est prévue. "
                                                                   "Depuis la 1.3.4 : 0 défaut de page par image, ou presque."),
        (7, "Démarrer TitroCast sans sortie active, observer l'indicateur Charge (barre d'état, à droite).",
         "Vert, valeur faible ; démarrage sans attente perceptible."),
        (8, "Activer NDI 3 flux + 2 écrans + DeckLink, titre animé (vidéo, minuteur) à l'antenne.", "Indicateur vert ou orange, "
                                                                                                   "jamais rouge en 1080p ; noter le pic."),
        (9, "Passer le projet en 3840 x 2160, mêmes sorties, même titre.", "Noter le pic ; s'il passe au rouge (images sautées), "
                                                                           "la machine ne tient pas cette configuration en 4K."),
        (10, "En 4K, désactiver les sorties inutiles et fermer la visu détachée.", "L'indicateur baisse ; lecture fluide au mélangeur."),
    ]))

    # ------------------------------------------------------------------ 16
    s += H1("18. Robustesse")
    s.append(tests("O", [
        (1, "Fichier média supprimé pendant que son titre est à l'antenne.", "Pas de plantage ; le média disparaît ou reste figé."),
        (2, "Ouvrir un fichier qui n'est pas un projet TitroCast.", "Message d'erreur clair, pas de plantage."),
        (3, "Couper l'alimentation de la machine (simulation de panne), redémarrer.", "Restauration proposée (copie de moins de 60 s) ; noter les pertes éventuelles."),
        (4, "Mise en veille de l'écran de contrôle principal.", "Sorties KEY / FILL et NDI non affectées."),
        (5, "Lancer un autre logiciel gourmand (navigateur avec vidéo) pendant l'antenne.", "Noter l'impact éventuel sur la fluidité."),
    ]))

    s += H2("18.1 Relance automatique des sorties (1.2.4)")
    s.append(tests("O", [
        (6, "Deux écrans + NDI actifs, titre animé à l'antenne : débrancher l'écran KEY.",
         "Visu : « Écran KEY : EN DÉFAUT, écran débranché ... (nouvel essai dans n s) » ; FILL et NDI continuent sans saut ; "
         "journal : ligne ERREUR « en panne ... relance automatique »."),
        (7, "Laisser l'écran débranché 2 min, puis le rebrancher.", "Une seule ligne ERREUR pendant la panne ; interface réactive ; "
                                                                    "sortie rétablie seule, ligne SORTIE « rétablie »."),
        (8, "Fermer TitroCast, débrancher un écran de sortie, relancer TitroCast.", "Barre d'état : écran non branché et action à faire ; "
                                                                                    "la sortie s'ouvre seule au branchement de l'écran."),
        (9, "Pendant une panne, Sorties > Relancer les sorties.", "Essai immédiat ; les autres sorties ne sont pas interrompues."),
        (10, "Relire les messages d'erreur rencontrés (barre d'état, visu, paramètres).", "Chaque message dit quoi faire."),
    ]))

    # ------------------------------------------------------------------ 17
    s += H1("19. Points de vigilance avant exploitation")
    s.append(table([
        ["Point", "À vérifier", "Fait"],
        ["Niveaux", "KEY à 100 % sur un blanc opaque, 0 % ailleurs (forme d'onde).", CheckBox("v")],
        ["Fill / keyer", "Type de fill (shaped / unshaped) identique au réglage du keyer.", CheckBox("v")],
        ["Synchro", "Pas de décalage KEY / FILL sur un élément en mouvement.", CheckBox("v")],
        ["SDI", "Sortie DeckLink ouverte, « réf. verrouillée » si une référence est utilisée, images manquées à 0.", CheckBox("v")],
        ["Format", "Résolution et cadence du projet = format de la régie ; écrans de sortie à la bonne fréquence.", CheckBox("v")],
        ["Windows", "Mises à jour suspendues, veille et économiseur désactivés, notifications coupées, mise à l'échelle 100 % sur les sorties.", CheckBox("v")],
        ["Polices", "Toutes les polices du projet installées sur la machine de diffusion.", CheckBox("v")],
        ["Médias", "Tous les médias présents (aucun cadre vide dans les vignettes).", CheckBox("v")],
        ["Zones de sécurité", "Synthés dans la zone graphisme 90 %, vérifiés sur le moniteur du mélangeur.", CheckBox("v")],
        ["Orthographe", "Noms et fonctions relus avec l'organisation de l'événement.", CheckBox("v")],
        ["Pilotage", "Stream Deck ou télécommande testés juste avant le direct.", CheckBox("v")],
        ["Secours", "Copie du projet et des médias sur clé USB ; procédure de repli connue (voir ci-dessous).", CheckBox("v")],
        ["Sauvegarde", "Projet enregistré après les dernières corrections.", CheckBox("v")],
        ["Mire", "Mire arrêtée (pavé d'état différent de « MIRE ACTIVE ») ; minuteurs remis à zéro.", CheckBox("v")],
    ], [2.8, 13.2, 1.0], style_extra=[("ALIGN", (2, 1), (2, -1), "CENTER"), ("VALIGN", (2, 1), (2, -1), "MIDDLE")]))
    s.append(H3("Procédure de repli à définir avec la régie"))
    s.append(TextField("repli", height=60, multiline=True))

    # ------------------------------------------------------------------ 18
    s += H1("20. Répétition générale en conditions réelles")
    s.append(tests("P", [
        (1, "Dérouler la conduite complète de l'événement avec la régie.", "Tous les synthés passent au bon moment, au bon endroit."),
        (2, "Corriger un nom à l'antenne (saisie live, mode Envoyer).", "Correction propre, sans frappe visible."),
        (3, "Passer d'un dossier à l'autre au Stream Deck (FOLDER NEXT).", "Enchaînement maîtrisé par l'opérateur."),
        (4, "Validation visuelle par le réalisateur (lisibilité, durée, position).", "Validation obtenue ; corrections notées."),
        (5, "Enregistrement ou retour programme : vérifier les synthés à l'image finale.", "Rendu identique à la visu des sorties."),
    ]))

    # ------------------------------------------------------------------ 19
    s += H1("21. Synthèse et décision")
    rows = [["Domaine", "Tests", "OK", "Réserves", "NOK", "Commentaire"]]
    for dom, ref in (("Installation", "A"), ("Interface et chutier", "B"), ("Création", "C"), ("Couleurs", "D"),
                     ("Médias", "E"), ("Antenne", "F"), ("Transitions", "G"), ("Saisie live", "H"),
                     ("Sorties écran KEY / FILL", "I"), ("NDI", "J"), ("SDI DeckLink", "Q"), ("Minuteurs", "R"),
                     ("QR code", "S"), ("Mires", "T"), ("Preview PVW", "U"), ("Import tableau", "V"),
                     ("Secours et journal", "W"), ("Stream Deck", "K"), ("API HTTP", "L"),
                     ("Projets", "M"), ("Performances", "N"), ("Robustesse", "O"), ("Répétition", "P")):
        rows.append([dom, ref, CheckBox("s"), CheckBox("s"), CheckBox("s"), TextField("syn", height=16)])
    s.append(table(rows, [4.4, 1.2, 1.0, 1.9, 1.1, 7.4],
                   style_extra=[("ALIGN", (2, 1), (4, -1), "CENTER"), ("VALIGN", (0, 1), (-1, -1), "MIDDLE")]))
    s.append(Spacer(1, 10))
    s.append(table([[P("<b>Décision</b>", "cell"),
                     table([[CheckBox("dec"), "Apte à l'exploitation", CheckBox("dec"), "Apte avec réserves",
                             CheckBox("dec"), "Non apte"]], [0.6, 3.4, 0.6, 3.4, 0.6, 2.6], header=False, zebra=False,
                           style_extra=[("GRID", (0, 0), (-1, -1), 0, colors.white), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")])],
                    [P("<b>Réserves / conditions</b>", "cell"), TextField("res", height=50, multiline=True)],
                    [P("<b>Nom, date, signature</b>", "cell"), TextField("sig", height=30, multiline=True)]],
                   [4.0, 13.0], header=False, zebra=False))

    # ------------------------------------------------------------------ 20
    s.append(PageBreak())
    s += H1("22. Fiches d'anomalie")
    s.append(P("Une fiche par anomalie. Joindre si possible le fichier projet (.titrocast), les médias concernés et une capture "
               "ou une photo de l'écran. Ces fiches permettent de reproduire et corriger le problème."))
    for n in range(1, 5):
        s.append(anomaly_sheet(n))
    return s
