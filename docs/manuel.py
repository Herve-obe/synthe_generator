"""Contenu du mode d'emploi."""
from doclib import H1, H2, H3, P, box, bullets, code, cover, fig, steps, table, toc
from reportlab.lib.units import cm
from reportlab.platypus import CondPageBreak, Spacer


def story(version):
    s = []
    s += cover("Mode d'emploi", "Création et diffusion de synthés en direct",
               [f"<b>Version du logiciel :</b> {version}",
                "<b>Public :</b> opérateurs synthé, techniciens vidéo événementiel",
                "<b>Plateformes :</b> Windows 10 / 11 64 bits (installeur), macOS et Linux depuis les sources",
                "",
                "Ce document décrit l'installation, la création des titrages, la diffusion à l'antenne, "
                "les sorties KEY / FILL (écrans, SDI DeckLink, NDI) et preview, les minuteurs, QR codes, mires, "
                "l'import de tableaux, et le pilotage par Stream Deck ou par le réseau."])
    s += toc()

    # ------------------------------------------------------------------ 1
    s += H1("1. Présentation")
    s.append(P("TitroCast est un générateur de caractères (CG) : il sert à créer des synthés "
               "(bandeaux nominatifs, habillages, titres plein écran, logos animés) puis à les envoyer "
               "à l'antenne, en direct, vers un mélangeur vidéo. Le logiciel produit deux signaux "
               "complémentaires, le <b>FILL</b> (l'image) et le <b>KEY</b> (la transparence), sur des "
               "écrans de sortie dédiés, en <b>SDI</b> sur carte Blackmagic DeckLink et en <b>NDI</b> sur le réseau."))
    s.append(H3("Vocabulaire utilisé dans ce document"))
    s.append(table([
        ["Terme", "Signification"],
        ["Titre / synthé", "Une page graphique : pile d'éléments (textes, formes, images, vidéos) avec ses transitions."],
        ["Chutier", "Liste des titres rangés par dossiers, présentée en vignettes (comme une trieuse de diapositives)."],
        ["PGM (antenne)", "Titre actuellement diffusé. Repéré en rouge."],
        ["NEXT (en attente)", "Titre qui partira au prochain PLAY. Repéré en vert."],
        ["FILL", "Signal couleur du synthé, sur fond noir."],
        ["KEY", "Signal de découpe en niveaux de gris : blanc = opaque, noir = transparent, gris = semi-transparent."],
        ["Shaped / unshaped", "FILL prémultiplié par la transparence (shaped) ou couleur pleine (unshaped). "
                              "Doit correspondre au réglage du keyer du mélangeur."],
        ["SDI / DeckLink", "Liaison vidéo coaxiale de la régie. Les cartes Blackmagic DeckLink la produisent depuis un PC."],
        ["NDI", "Protocole vidéo sur réseau IP (NewTek / Vizrt). TitroCast émet jusqu'à 3 flux."],
    ], [3.6, 13.4]))
    s.append(H3("Fonctions principales"))
    s.append(bullets([
        "Deux canaux de sortie KEY et FILL : écrans plein écran, SDI sur carte DeckLink (keyer externe ou deux sorties) "
        "et NDI (alpha intégré ou flux KEY / FILL séparés).",
        "Ingest d'images PNG et TGA avec alpha, de séquences d'images TGA et de vidéos .MOV avec alpha.",
        "Création graphique : texte, rectangle, ellipse ou cercle, ligne, triangle, couleurs RGB et transparence.",
        "Génération des caractères en live : modification des textes à l'antenne, champs heure et date.",
        "Pilotage par Stream Deck (MK.2, XL, +, + XL, Mini, Neo : fonctions, accès direct aux dossiers et aux titres, "
        "touches configurables), clavier, réseau (HTTP).",
        "<b>Nouveautés 1.2</b> : minuteurs (compte à rebours, chronomètre, horloge) pilotables, QR codes, mires de "
        "contrôle des sorties, sortie preview (PVW), import de tableaux CSV / Excel (un titre par ligne), formulaire "
        "de saisie dans la télécommande web, sauvegarde de secours et journal d'exploitation.",
        "<b>Nouveauté 1.2.1</b> : verrou du titrage à l'antenne. Chaque passage IN grise la zone de modification ; "
        "un bouton cadenas permet de la déverrouiller volontairement (voir 5.3).",
        "<b>Nouveautés 1.2.2</b> : barre de lecture des vidéos et séquences avec points IN / OUT et choix de la fin de "
        "lecture (tenue, boucle, disparition, sortie automatique du titre, voir 7.1) ; règle de pare-feu Windows posée "
        "par l'installeur pour le NDI et la télécommande web.",
        "<b>Nouveautés 1.2.3</b> : préparation des sorties KEY / FILL de 3 à 6 fois plus rapide (répartie sur "
        "plusieurs cœurs en 4K), indicateur de charge dans la barre d'état, démarrage plus léger (NDI et Stream Deck "
        "chargés seulement à l'usage). Voir 11.9, Travailler en 4K.",
        "<b>Nouveautés 1.2.4</b> : relance automatique d'une sortie en panne (écran débranché, flux NDI ou carte "
        "DeckLink en erreur) sans toucher aux autres sorties, messages d'erreur qui disent quoi faire, test "
        "d'endurance automatisé. Voir 11.10.",
        "<b>Nouveautés 1.2.5</b> (retours du protocole de test) : décompte du média à l'antenne dans la visu (11.1), "
        "barre de lecture et lecture d'essai fluides sur les MP4 (7.1), réordonnancement des vignettes corrigé (4.2), "
        "séquences d'images jouées une fois par défaut, menu <i>Fichier &gt; Paramètres</i>.",
        "<b>Nouveautés 1.2.6</b> : barre d'insertion pendant le glisser-déposer des vignettes (4.2), boutons de transport "
        "PLAY, OUT, PAUSE, PREVIOUS, NEXT, FOLDER PREV., FOLDER NEXT (9.2 ; RETURN devient PREVIOUS), vignette des "
        "vidéos et séquences qui commencent au noir (7.1).",
        "<b>Nouveautés 1.2.7</b> : raccourcis F1 à F7 dans l'ordre des boutons (PLAY F1, OUT F2, PAUSE F3, PREVIOUS F4, "
        "NEXT F5, FOLDER PREV. F6, FOLDER NEXT F7 ; tout effacer : Maj+F2), touche PAUSE du Stream Deck en ambre "
        "comme dans la visu, libellé PREV. sur la touche Stream Deck (9.2, 12, 15).",
        "<b>Nouveautés 1.2.8</b> : chaque vidéo démarre à l'antenne sur l'image exacte de son point IN ; les vidéos "
        "du prochain titre sont préchargées et le décodage ne fige plus jamais les sorties (7.1).",
        "<b>Nouveautés 1.3.0</b> : le logiciel s'appelle <b>TitroCast</b> ; extension des projets : .titrocast.",
        "<b>Nouveautés 1.3.1</b> : autotest de performance plus fiable (30 images mesurées après 5 de chauffe) et "
        "détaillé : médiane, 90 % des images, temps par sortie, défauts de page (11.9).",
        "<b>Nouveautés 1.3.2</b> : icône et logo TitroCast (fenêtres, barre des tâches, installeur, fichiers "
        ".titrocast, <i>Aide &gt; À propos</i>, onglet de la télécommande web).",
        "<b>Nouveautés 1.3.3</b> : logo avec l'accroche « Live video character generator » ; dans la documentation, "
        "<b>Maj</b> est précisée : c'est la touche <b>Shift</b> (15).",
        "<b>Nouveautés 1.3.4</b> : sorties plus rapides sous Windows et macOS, les images FILL, KEY et NDI alpha "
        "sont recyclées d'une image à l'autre (plus de défauts de page) (11.9).",
        "<b>Nouveautés 1.3.5</b> (retours d'exploitation) : modifier les paramètres ne coupe plus les sorties "
        "dont le réglage n'a pas changé, activer ou régler le NDI ne fait plus sauter d'images (11.10) ; Stream "
        "Deck détecté automatiquement, même branché après le lancement ou rebranché (12) ; découpe IN / OUT des "
        "vidéos repliée dans les propriétés (7.1).",
        "<b>Nouveautés 1.4.0</b> (retours d'exploitation) : touches Stream Deck entièrement configurables, par "
        "modèle (MK.2, XL, +, + XL, Mini, Neo) ; touches DOSSIER et TITRE : un appui envoie un titre directement à "
        "l'antenne ; nom de touche propre à chaque titre, enregistré avec le projet ; molettes des Stream Deck + et "
        "+ XL (8, 12, 13).",
    ]))

    # ------------------------------------------------------------------ 2
    s += H1("2. Installation")
    s += H2("2.1 Installer avec l'installeur Windows")
    s.append(steps([
        "Télécharger <b>TitroCast-Setup.exe</b> : "
        "<font color='#1F3A5F'>https://github.com/herve-obe/synthe_generator/releases/latest/download/TitroCast-Setup.exe</font>",
        "Lancer le fichier. Si Windows SmartScreen affiche « Windows a protégé votre ordinateur », cliquer "
        "<b>Informations complémentaires</b> puis <b>Exécuter quand même</b> (l'exécutable n'est pas signé).",
        "Suivre l'assistant : dossier d'installation, icône sur le bureau (option), association des fichiers "
        "<b>.titrocast</b> (option).",
        "Lancer <b>TitroCast</b> depuis le menu Démarrer ou le bureau.",
    ]))
    s.append(P("L'installeur ajoute une règle au pare-feu Windows (« TitroCast », connexions entrantes autorisées sur tous "
               "les profils réseau). Elle est nécessaire pour que les récepteurs NDI reçoivent les images et que la "
               "télécommande web soit joignable depuis une tablette. Elle est retirée à la désinstallation. "
               "Autre pack : <b>TitroCast-Pack.zip</b>, même adresse en remplaçant le nom du fichier, regroupe "
               "l'installeur, ce mode d'emploi, le protocole de test et les suggestions."))
    s.append(P("Aucun autre logiciel n'est nécessaire : Python, le runtime NDI, FFmpeg (décodage vidéo) et la "
               "bibliothèque <b>hidapi.dll</b> (Stream Deck) sont inclus. Seule exception : pour la sortie SDI, installer le "
               "pilote <b>Blackmagic Desktop Video</b> de la carte DeckLink (site de Blackmagic Design). La désinstallation se fait par "
               "<i>Paramètres Windows &gt; Applications</i>."))
    s.append(box("Vérification rapide après installation",
                 ["Un autotest intégré contrôle le rendu, la performance (1080p et 2160p), les images, la vidéo, le NDI, le Stream Deck et les cartes DeckLink sans "
                  "ouvrir l'interface. Dans une invite de commandes :",
                  code('"C:\\Program Files\\TitroCast\\TitroCast.exe" --selftest %USERPROFILE%\\Desktop\\rapport.txt'),
                  "Le fichier <b>rapport.txt</b> doit se terminer par <b>RESULTAT : OK</b>."], "tip"))
    s += H2("2.2 Préparer la machine d'exploitation")
    s.append(bullets([
        "Machine dédiée, mises à jour Windows suspendues pendant l'événement, veille et économiseur d'écran désactivés.",
        "Notifications Windows désactivées (mode Ne pas déranger) : une notification ne doit jamais apparaître sur un écran de sortie.",
        "Écrans de sortie KEY et FILL réglés à la <b>résolution du projet</b>, à une <b>fréquence compatible avec la cadence</b> "
        "(50 Hz pour un projet 25 ou 50 i/s ; 59,94 Hz pour 29,97 ou 59,94 i/s) et à une <b>mise à l'échelle de 100 %</b>.",
        "Carte graphique : sortie en <b>RGB pleine plage (0-255)</b>, sans amélioration d'image. Voir le chapitre 11.",
        "Réseau NDI : liaison gigabit, de préférence dédiée à la vidéo.",
        "Carte DeckLink : pilote Desktop Video à jour, référence (blackburst ou tri-level) de la régie branchée sur "
        "l'entrée REF de la carte si elle en a une, aucun autre logiciel utilisant la carte (Media Express, etc.).",
    ]))
    s += H2("2.3 Premier lancement")
    s.append(P("Au premier lancement, TitroCast ouvre un <b>projet de démonstration</b> (dossiers « Intervenants » et "
               "« Habillage »). Ensuite, il rouvre automatiquement le dernier projet enregistré. Le projet de démonstration "
               "reste accessible par <i>Fichier &gt; Projet de démonstration</i>."))

    # ------------------------------------------------------------------ 3
    s += H1("3. L'interface")
    s.append(fig("01b_vue_generale_annotee.png", "les cinq zones de l'interface", max_h=12 * cm))
    s.append(table([
        ["N°", "Zone", "Rôle"],
        ["1", "Chutier", "Dossiers et titres en vignettes. Clic = mise en attente (NEXT). Repères PGM (rouge) et NEXT (vert)."],
        ["2", "Fenêtre de création", "Canevas de travail : dessin, sélection, déplacement, redimensionnement. Rendu identique à l'antenne. "
         "Au-dessus, le bouton cadenas du verrou de titrage (voir 5.3)."],
        ["3", "Propriétés", "Onglets Élément (réglages de l'objet sélectionné), Titre (transitions, sortie auto), Calques (ordre)."],
        ["4", "Sorties KEY / FILL", "Visu des signaux FILL, KEY et PROGRAMME, état d'antenne, état des sorties, boutons de commande."],
        ["5", "Saisie live", "Modification en direct des textes du titre à l'antenne ou du titre suivant."],
    ], [1, 3.6, 12.4]))
    s.append(P("Chaque zone est une fenêtre ancrable : elle peut être déplacée, détachée (double-clic sur sa barre de titre) "
               "ou masquée. Le menu <b>Fenêtres</b> permet de les réafficher ; <i>Fenêtres &gt; Détacher la visu des "
               "sorties</i> place les moniteurs dans une fenêtre indépendante, par exemple sur un second écran de contrôle. "
               "La disposition est mémorisée à la fermeture."))
    s.append(P("La barre d'état (en bas) rappelle le format du projet, le type de FILL, l'état de l'API HTTP et du Stream Deck. "
               "À droite, l'indicateur <b>Charge</b> donne la part de la période image utilisée par le rendu et l'envoi aux "
               "sorties (pic sur la dernière seconde) : <font color='#3A8A3A'><b>vert</b></font> sous 80 %, "
               "<font color='#C77800'><b>orange</b></font> de 80 à 100 %, <font color='#C4161C'><b>rouge</b></font> "
               "au-delà ou quand des images ont été sautées (le nombre s'affiche). Voir 11.9."))

    # ------------------------------------------------------------------ 4
    s += H1("4. Le chutier")
    s.append(fig("02_chutier.png", "chutier : dossiers en haut, titres en vignettes en dessous", width=0.42))
    s += H2("4.1 Dossiers")
    s.append(bullets([
        "<b>+ Dossier</b> crée un dossier ; <b>Renommer</b> (ou double-clic) ; <b>Supprimer</b> (au moins un dossier est conservé).",
        "Cliquer un dossier l'affiche et met son premier titre en attente.",
        "Le nombre entre parenthèses indique le nombre de titres du dossier.",
        "Organisation conseillée : un dossier par séquence de l'événement (ouverture, table ronde 1, pause, remise de prix...). "
        "La commande <b>FOLDER NEXT</b> passe au dossier suivant.",
    ]))
    s += H2("4.2 Titres")
    s.append(bullets([
        "<b>+ Bandeau</b> crée un bandeau bas d'écran prêt à l'emploi (fond, filet de couleur, champs NOM et FONCTION).",
        "<b>+ Vide</b> crée un titre vide. <b>Dupliquer</b> copie le titre sélectionné juste après lui.",
        "<b>Clic</b> sur une vignette : le titre devient le titre en attente (NEXT, cadre vert) et s'affiche dans la fenêtre de création.",
        "<b>Glisser-déposer</b> une vignette : pendant le glisser, une <b>barre orange</b> montre où elle sera insérée "
        "(entre deux vignettes, comme dans la trieuse de diapositives de PowerPoint). Au lâcher, la vignette prend cette "
        "place et les suivantes se décalent ; dans le vide après la dernière, elle passe en fin de dossier. "
        "C'est l'ordre utilisé par NEXT et PREVIOUS.",
        "<b>Clic droit</b> : Mettre à l'antenne, Renommer, Dupliquer, Déplacer vers un autre dossier, Supprimer, nouveaux titres.",
    ]))
    s.append(box("Repères de couleur", ["Cadre <font color='#C4161C'><b>rouge PGM</b></font> : titre à l'antenne. "
                                       "Cadre <font color='#1E9E50'><b>vert NEXT</b></font> : titre en attente. "
                                       "« PGM / NEXT » : le titre en attente est aussi celui à l'antenne."]))
    s += H2("4.3 Importer un tableau CSV ou Excel (un titre par ligne)")
    s.append(P("Pour une liste d'intervenants, un palmarès ou un ordre de passage, inutile de créer les bandeaux un par "
               "un : TitroCast fabrique un titre par ligne d'un tableau, à partir d'un <b>gabarit</b> (un titre modèle "
               "dont les éléments sont nommés comme les colonnes)."))
    s.append(steps([
        "Préparer le gabarit : par exemple le bandeau de démonstration, avec des éléments texte nommés <b>NOM</b> et "
        "<b>FONCTION</b> (nom de l'élément : chapitre 6). Une image nommée <b>PHOTO</b> peut recevoir un chemin de fichier.",
        "Préparer le tableau : première ligne = en-têtes (NOM, FONCTION, PHOTO...), une ligne par titre. Formats : "
        "<b>.xlsx</b> (feuille au choix, valeurs calculées) ou <b>.csv</b> (séparateur point-virgule ou virgule, "
        "export Excel français accepté). Le format .xls (Excel 97-2003) doit être réenregistré en .xlsx.",
        "Clic droit dans la liste des dossiers : <b>Importer un tableau (CSV / Excel)...</b>",
        "Choisir le fichier, la feuille, le gabarit. Les colonnes dont l'en-tête correspond au nom d'un élément sont "
        "associées automatiquement (majuscules, accents et espaces ignorés) ; corriger si besoin dans le tableau de "
        "correspondance. Choisir la colonne qui donne le nom des titres dans le chutier.",
        "<b>Créer les titres</b> : un nouveau dossier est ajouté au chutier, prêt pour NEXT / PLAY.",
    ]))
    s.append(fig("22_import_tableau.png", "import d'un fichier Excel : gabarit, correspondance des champs, aperçu", width=0.62))
    s.append(fig("23_import_chutier.png", "le dossier créé : un bandeau par ligne", width=0.26))
    s.append(bullets([
        "Les lignes vides sont ignorées. Une cellule d'image vide masque l'image du gabarit pour ce titre. Un chemin "
        "d'image relatif est résolu depuis le dossier du tableau.",
        "<b>Resynchroniser</b> : si l'option <i>Mémoriser la source</i> est cochée, le menu du dossier propose "
        "<i>Resynchroniser avec ...</i>. La régie corrige le tableau (faute, ordre de passage, intervenant ajouté) : "
        "les titres sont régénérés, à la même position dans le chutier.",
        "La resynchronisation remplace les titres du dossier : les retouches faites à la main dans ces titres sont perdues. "
        "Retoucher plutôt le gabarit, puis réimporter.",
    ]))

    # ------------------------------------------------------------------ 5
    s.append(CondPageBreak(14 * cm))
    s += H1("5. La fenêtre de création")
    s.append(fig("03_creation.png", "fenêtre de création : barre d'outils, canevas, zones de sécurité, élément sélectionné"))
    s += H2("5.1 Outils de dessin")
    s.append(table([
        ["Outil", "Utilisation", "Avec la touche Maj (Shift)"],
        ["Sélection", "Cliquer un élément pour le sélectionner, glisser pour le déplacer, tirer une poignée pour le redimensionner.",
         "Déplacement contraint à l'horizontale ou à la verticale ; redimensionnement proportionnel par une poignée d'angle."],
        ["Texte", "Cliquer dans l'image : un bloc « Texte » est créé et le champ de saisie s'active dans Propriétés.", "-"],
        ["Rectangle", "Glisser pour dessiner. Un simple clic crée un rectangle de 300 x 200 px.", "Carré"],
        ["Ellipse", "Glisser pour dessiner, dans n'importe quelle direction. Un simple clic crée un cercle de 300 px.",
         "Cercle"],
        ["Ligne", "Glisser du point de départ au point d'arrivée.", "Ligne horizontale ou verticale"],
        ["Triangle", "Glisser pour dessiner (pointe en haut).", "Triangle inscrit dans un carré"],
        ["Minuteur", "Cliquer pour placer un minuteur (compte à rebours de 5 min par défaut). Voir 6.5.", "-"],
        ["QR code", "Cliquer pour placer un QR code de 300 x 300 px. Voir 6.6.", "-"],
        ["+ PNG/TGA, + Séq. TGA, + MOV", "Import de médias, voir le chapitre 7.", "-"],
        ["Fond", "Fond d'aperçu du canevas : damier, noir ou gris. N'est jamais diffusé.", "-"],
    ], [3.4, 9.0, 4.6]))
    s += H2("5.2 Manipulation")
    s.append(bullets([
        "Les dimensions sont en <b>pixels de sortie</b> (référentiel 1920 x 1080 pour un projet HD), quel que soit le zoom d'affichage.",
        "Flèches du clavier : déplacement de 1 px ; avec Maj : 10 px. <b>Suppr</b> : supprime l'élément. <b>Échap</b> : désélectionne.",
        "Aimantation : en déplaçant un élément, son centre s'aimante au centre horizontal et vertical de l'image (repère magenta).",
        "Double-clic sur un texte : place le curseur dans le champ de texte des propriétés.",
        "<b>Ctrl+Z</b> / <b>Ctrl+Y</b> : annuler / rétablir (contenu des titres). <b>Ctrl+D</b> : dupliquer l'élément.",
        "Zones de sécurité (pointillés) : action 93 % (blanc) et graphisme 90 % (jaune), selon EBU R 95. Masquables dans les paramètres.",
    ]))
    s.append(box("Titre à l'antenne", "Quand le titre affiché est à l'antenne, le canevas est encadré de rouge. Depuis la "
                 "version 1.2.1, le titrage est verrouillé à chaque passage à l'antenne (voir 5.3) : la mention est alors "
                 "« À L'ANTENNE : titrage verrouillé ». Si l'opérateur déverrouille, la mention devient « À L'ANTENNE : "
                 "édition en direct » et toute modification est diffusée immédiatement (réglage <i>Édition en direct</i>, "
                 "voir 9.4).", "warn"))
    s += H2("5.3 Verrou du titrage à l'antenne")
    s.append(P("Pour éviter de modifier par erreur un titre diffusé, <b>chaque passage à l'antenne (IN)</b> verrouille la zone "
               "de modification du titrage : PLAY (F1), NEXT ou PREVIOUS en mode PowerPoint, touche Stream Deck, API HTTP ou "
               "télécommande web, <i>Mettre à l'antenne</i> depuis le chutier."))
    s.append(fig("25_verrou_titrage.png", "titrage verrouillé après un PLAY : cadenas rouge, zone grisée", max_h=9 * cm))
    s.append(table([
        ["Zone", "Titrage verrouillé"],
        ["Fenêtre de création", "Grisée (voile sur l'image), souris et clavier sans effet (Suppr, flèches, double-clic)."],
        ["Barre d'outils de création", "Grisée : outils de dessin, import de médias, fond d'aperçu."],
        ["Propriétés", "Onglets Élément, Titre et Calques grisés."],
        ["Menu Édition", "Annuler, Rétablir, Dupliquer, Supprimer, Premier plan, Arrière-plan désactivés."],
        ["Restent actifs", "Chutier (mise en attente du titre suivant), commandes d'antenne, Saisie live, "
                           "télécommande web et API (génération des caractères en direct), minuteurs, mires."],
    ], [4.6, 12.4]))
    s.append(Spacer(1, 8))
    s.append(steps([
        "Le bouton <b>cadenas</b>, au-dessus de la fenêtre de création, est rouge et indique "
        "« Titrage verrouillé (antenne) » après chaque passage IN.",
        "Cliquer sur le cadenas (ou <b>Ctrl+L</b>, menu <i>Édition &gt; Verrouiller / déverrouiller le titrage</i>) "
        "déverrouille la zone : le bouton devient gris, « Titrage déverrouillé ».",
        "Au <b>passage IN suivant</b>, le verrou se réactive automatiquement, même s'il avait été ouvert.",
        "Quand plus rien n'est à l'antenne (OUT, Tout effacer), le verrou posé par l'IN se relâche tout seul. "
        "Un verrou posé à la main hors antenne reste en place jusqu'au clic suivant.",
    ]))
    s.append(P("Chaque déverrouillage ou verrouillage manuel est noté dans le journal d'exploitation (catégorie VERROU, "
               "voir 14.2)."))

    # ------------------------------------------------------------------ 6
    s += H1("6. Propriétés des éléments")
    s.append(P("L'onglet <b>Élément</b> affiche les réglages de l'élément sélectionné. Le <b>nom</b> d'un élément est important : "
               "pour un texte, il sert d'étiquette dans la saisie live et de clé pour l'API HTTP (ex. NOM, FONCTION)."))
    s += H2("6.1 Texte")
    s.append(fig("04_prop_texte.png", "propriétés d'un élément texte", width=0.55))
    s.append(table([
        ["Réglage", "Effet"],
        ["Texte", "Contenu, sur plusieurs lignes si besoin (Entrée). Champs dynamiques : {HEURE} (hh:mm:ss), {HM} (hh:mm), {DATE} (jj/mm/aaaa)."],
        ["Police, taille (px)", "Toute police installée sur la machine. Taille en pixels de sortie."],
        ["Gras, italique", "Style de la police."],
        ["Ajuster à la largeur", "Réduit automatiquement la taille si le texte dépasse la largeur du bloc (utile pour les noms longs saisis en direct)."],
        ["Alignement / vertical", "Position du texte dans son bloc : gauche, centré, droite ; haut, milieu, bas."],
        ["Interlettrage", "Espacement supplémentaire entre les lettres, en pixels (négatif possible)."],
        ["Couleur, contour, épaisseur", "Couleur du texte et contour extérieur (0 = pas de contour)."],
        ["Ombre portée", "Ombre décalée en bas à droite, couleur et décalage réglables."],
    ], [4.2, 12.8]))
    s.append(box("Polices et machine de diffusion", "Le projet mémorise le nom de la police, pas le fichier. Installer les "
                 "mêmes polices sur la machine de diffusion que sur la machine de préparation, sinon une police de remplacement "
                 "est utilisée.", "warn"))
    s += H2("6.2 Formes et panneau couleur")
    s.append(fig("05_prop_forme.png", "propriétés d'un rectangle : panneau couleur RGB et opacité", width=0.55))
    s.append(P("Chaque couleur se règle avec le <b>panneau couleur</b> :"))
    s.append(bullets([
        "<b>Nuancier</b> (carré de couleur) : ouvre le sélecteur complet (RGB, TSV, pipette, couleurs personnalisées, canal alpha).",
        "<b>R, G, B</b> : composantes de 0 à 255. <b>Code hexadécimal</b> : #RRGGBB, validé par Entrée.",
        "<b>Opacité</b> : de 0 % (totalement transparent) à 100 % (opaque). C'est la transparence de la couleur, qui se retrouve "
        "dans le signal KEY (une opacité de 50 % donne un gris à 50 % sur le KEY).",
    ]))
    s.append(P("Rectangle : <b>rayon des angles</b> pour des coins arrondis. Ellipse : bouton <b>Rendre circulaire</b> "
               "(hauteur = largeur). Ligne : couleur et épaisseur."))
    s += H2("6.3 Position, taille et calque")
    s.append(bullets([
        "X, Y, largeur, hauteur en pixels ; <b>rotation</b> en degrés autour du centre.",
        "<b>Opacité calque</b> : transparence globale de l'élément, qui s'ajoute à celle des couleurs.",
        "<b>Centrer horizontalement</b> : place l'élément au milieu de l'image.",
        "<b>Visible</b> : masque l'élément sans le supprimer. <b>Verrouillé</b> : empêche de le déplacer à la souris.",
    ]))
    s += H2("6.4 Calques")
    s.append(fig("07_prop_calques.png", "onglet Calques : le haut de la liste est au premier plan", width=0.55))
    s.append(P("La liste présente les éléments du premier plan (en haut) à l'arrière-plan (en bas). Les boutons ▲ et ▼, "
               "<b>Premier plan</b> et <b>Arrière-plan</b> changent l'ordre d'empilement (raccourcis Ctrl+Maj+Haut / Bas)."))
    s.append(CondPageBreak(14 * cm))
    s += H2("6.5 Minuteurs")
    s.append(P("Le minuteur est un texte dont la valeur est calculée à chaque image : compte à rebours de temps de parole, "
               "chronomètre de session, horloge. Il garde tous les réglages d'apparence d'un texte (police, couleur, "
               "contour, ombre)."))
    s.append(fig("19_canevas_minuteur_qr.png", "un titre avec texte, minuteur et QR code, à l'antenne", width=0.6))
    s.append(fig("17_prop_minuteur.png", "propriétés d'un minuteur", width=0.45))
    s.append(table([
        ["Réglage", "Effet"],
        ["Mode", "Compte à rebours, chronomètre (temps écoulé) ou horloge (heure de la machine)."],
        ["Canal (A à D)", "Les minuteurs sont pilotés par canal. Tous les éléments d'un même canal affichent le même temps, "
                          "dans tous les titres : on peut changer d'habillage sans perdre le décompte."],
        ["Durée", "Durée du compte à rebours, en secondes (300 s = 5 min)."],
        ["Format", "Automatique (mm:ss, puis hh:mm:ss au-delà d'une heure), mm:ss, hh:mm:ss, secondes seules. "
                   "En mode horloge, mm:ss affiche HH:MM."],
        ["Alerte à, couleur alerte", "Sous ce nombre de secondes restantes, le texte prend la couleur d'alerte (orange par défaut). 0 = pas d'alerte."],
        ["Couleur fin", "Couleur à zéro et pendant le dépassement (rouge par défaut)."],
        ["Afficher le dépassement", "Après zéro, le temps continue en négatif (-00:12), utile pour signaler un dépassement à l'orateur."],
        ["Départ automatique au PLAY", "Le canal est remis à zéro et démarre quand ce titre passe à l'antenne."],
    ], [4.4, 12.6]))
    s.append(H3("Piloter un minuteur"))
    s.append(table([
        ["Depuis", "Départ / pause", "Remise à zéro", "Autres"],
        ["Clavier", "F9 (canal A)", "Maj+F9 (canal A)", "Menu Antenne > Minuteurs : canaux A à D"],
        ["Stream Deck", "Touche MINUT. A / MINUT. B", "Touche RAZ A / RAZ B", "La touche affiche le temps restant, en couleur"],
        ["Télécommande web", "Départ / pause", "RAZ", "+1 min, -1 min"],
        ["API HTTP", "/api/timer?ch=A&amp;action=toggle", "action=reset", "action=add&amp;value=60, action=duration&amp;value=300"],
    ], [3.0, 4.4, 3.8, 5.8]))
    s.append(box("Rappel", "Le temps est mesuré par l'horloge interne de la machine (indépendante des changements "
                 "d'heure système). Il n'est pas synchronisé sur un timecode externe : pour un décompte partagé avec "
                 "d'autres équipements de la régie, partir d'une même consigne et vérifier en répétition."))
    s += H2("6.6 QR codes")
    s.append(fig("18_prop_qrcode.png", "propriétés d'un QR code", width=0.45))
    s.append(bullets([
        "<b>Contenu</b> : adresse web, texte, ou format Wi-Fi (WIFI:T:WPA;S:nom_du_reseau;P:mot_de_passe;;). Le QR code est "
        "recalculé à chaque modification, y compris en direct (saisie live, formulaire web, API).",
        "<b>Modules</b> et <b>Fond</b> : couleurs. Garder des modules foncés sur fond clair et un contraste fort : beaucoup de "
        "téléphones ne lisent pas les QR codes inversés (clairs sur fond foncé).",
        "Niveau de correction d'erreur <b>M</b> (environ 15 % du code peut être masqué) et marge de 2 modules autour du code.",
        "Le QR code reste carré dans son cadre. Taille conseillée à l'écran : au moins 1/8 de la hauteur de l'image "
        "(135 px en 1080) pour une lecture depuis la salle ; plus pour un grand écran vu de loin. À valider en répétition.",
        "Comme un texte, le QR code prend son nom comme champ : par exemple LIEN dans la saisie live et l'API "
        "(/api/text?name=LIEN&amp;value=https://...).",
    ]))

    # ------------------------------------------------------------------ 7
    s += H1("7. Importer des médias")
    s.append(fig("10_medias_creation.png", "titre contenant une vidéo MOV avec alpha et une séquence TGA"))
    s.append(table([
        ["Bouton", "Formats", "Détails"],
        ["+ PNG/TGA", "PNG, TGA (8, 24, 32 bits, RLE), TIFF, WebP, JPEG, BMP",
         "La couche alpha est conservée. L'image est placée au centre, à sa taille d'origine (réduite si elle dépasse l'image de sortie)."],
        ["+ Séq. TGA", "Séquences TGA, PNG ou TIFF numérotées",
         "Choisir <b>une seule</b> image : toute la séquence est détectée (ex. logo_0000.tga, logo_0001.tga...). "
         "Cadence réglable (par défaut celle du projet). Points IN / OUT et fin de lecture : voir 7.1."],
        ["+ MOV", "MOV, MP4, MKV, AVI, WebM, MXF",
         "Décodage FFmpeg. Pour l'alpha : <b>ProRes 4444</b>, <b>QuickTime Animation</b> ou <b>PNG</b> en MOV. "
         "Lue une fois puis tenue sur la dernière image (réglable, voir 7.1). Le son n'est pas lu."],
    ], [2.6, 4.4, 10.0]))
    s.append(fig("11_prop_media.png", "propriétés d'une vidéo : format, ajustement, barre de lecture et points IN / OUT",
                 width=0.6))
    s.append(bullets([
        "<b>Infos</b> : résolution, cadence, durée, codec et format de pixel (un format « yuva » ou « argb » confirme la présence d'alpha).",
        "<b>Ajustement</b> : <i>Contenir</i> (proportions conservées), <i>Remplir</i> (rognage), <i>Étirer</i> (déformation).",
        "<b>Taille d'origine</b> : redonne au cadre la taille native du média. <b>Changer...</b> : remplace le fichier.",
        "Dans la fenêtre de création, vidéos et séquences affichent l'image du point IN ; elles sont lues à l'antenne à "
        "partir du PLAY.",
    ]))
    s += H2("7.1 Lecture des vidéos et séquences : points IN / OUT et fin de lecture")
    s.append(P("Le groupe <b>Lecture</b> des propriétés prépare la lecture à l'antenne. Il n'agit pas sur l'antenne en cours : "
               "la barre de lecture et le bouton Lecture servent à visionner le média dans la fenêtre de création."))
    s.append(table([
        ["Commande", "Effet"],
        ["Fin de lecture", "<b>Tenir la dernière image</b> (défaut à l'import d'une vidéo depuis la 1.2.2, d'une séquence "
                           "depuis la 1.2.5) ; <b>Boucle</b> de IN à "
                           "OUT ; <b>Disparaître</b> : l'élément s'efface, le reste du titre reste à l'antenne ; <b>Sortie "
                           "automatique du titre</b> : OUT du titre avec sa transition de sortie quand le média est fini."],
        ["Position", "Barre de lecture : l'image correspondante s'affiche dans la fenêtre de création. Repère en "
                     "hh:mm:ss:ii (ii = image dans la seconde, à la cadence du média). Les images sont décodées en "
                     "arrière-plan : l'interface reste fluide, même sur un MP4 H.264 aux images clés espacées "
                     "(l'image exacte arrive une fraction de seconde après l'arrêt du curseur)."],
        ["Lecture", "Lecture d'essai du curseur jusqu'au point OUT (en boucle si la fin de lecture est Boucle). "
                    "Nouveau clic : arrêt."],
        ["Découpe IN / OUT", "Section repliée : son en-tête résume la découpe (« fichier entier » ou IN, OUT et durée "
                             "jouée). Un clic la déplie ; elle reste dépliée jusqu'à la fermeture de TitroCast. "
                             "Elle contient les commandes ci-dessous."],
        ["Aller à IN / Aller à OUT", "Place le curseur sur le point d'entrée ou de sortie."],
        ["Marquer IN / Marquer OUT", "Le point d'entrée ou de sortie prend la position du curseur. Un IN placé après le OUT "
                                     "ramène le OUT à la fin du fichier."],
        ["Effacer", "IN au début, OUT à la fin du fichier."],
        ["Point IN / Point OUT", "Saisie directe en secondes, au pas d'une image. OUT à 0 = fin du fichier."],
    ], [4.0, 13.0]))
    s.append(Spacer(1, 8))
    s.append(bullets([
        "À l'antenne, la lecture démarre au point IN à chaque PLAY : la première image diffusée est celle du point IN. "
        "<b>PAUSE</b> (F3) fige la vidéo, nouvel appui : reprise.",
        "Les vidéos du prochain titre (celui que PLAY, ou NEXT en mode PowerPoint, enverra à l'antenne) sont "
        "préchargées jusqu'à leur image du point IN : au PLAY, la vidéo part sans délai. Si PLAY suit de trop près "
        "la mise en attente, les sorties continuent sans se figer et la vidéo démarre au point IN dès que son "
        "image est décodée (quelques centièmes de seconde, jusqu'à 0,5 s pour un MP4 H.264 1080p dont le IN est "
        "loin d'une image clé).",
        "La sortie preview (PVW) et la fenêtre de création montrent l'image du point IN.",
        "Les vignettes du chutier montrent la première image visible après le point IN : une vidéo ou une séquence "
        "qui commence au noir (ou transparente) affiche ainsi son contenu dès l'import. La recherche se fait en "
        "arrière-plan sur les 10 premières secondes ; si tout est noir, la vignette garde l'image du point IN.",
        "Les projets enregistrés avant la 1.2.2 gardent leur réglage : une vidéo « en boucle » reste en boucle.",
        "Chaque sortie automatique sur fin de média est notée dans le journal (catégorie AUTO).",
    ]))
    s.append(box("Habillage animé", "Pour un générique ou une virgule animée : fin de lecture <b>Sortie automatique du "
                 "titre</b>. Pour un fond animé sous un bandeau : <b>Boucle</b> avec IN et OUT sur des images qui se "
                 "raccordent. Pour une animation d'entrée suivie d'un logo fixe : <b>Tenir la dernière image</b>."))
    s.append(box("Exporter une vidéo avec alpha", [
        "Depuis le logiciel de montage ou d'animation, exporter en <b>QuickTime ProRes 4444</b> en activant l'export de la "
        "couche alpha, à la résolution et à la cadence du projet TitroCast.",
        "Pour une séquence TGA : 32 bits (RGBA), numérotation continue avec un nombre fixe de chiffres."], "tip"))
    s.append(P("Les chemins des médias sont enregistrés en absolu et en relatif au fichier projet. En copiant ensemble le "
               "dossier du projet et ses médias, le projet s'ouvre sur une autre machine sans relier les fichiers."))

    # ------------------------------------------------------------------ 8
    s += H1("8. Réglages du titre")
    s.append(fig("06_prop_titre.png", "onglet Titre : nom Stream Deck, transitions et sortie automatique", width=0.55))
    s.append(table([
        ["Réglage", "Effet"],
        ["Nom du titre", "Nom affiché dans le chutier, sur le Stream Deck et dans la visu des sorties."],
        ["Nom Stream Deck", "Nom sur la touche TITRE du Stream Deck (12), par exemple « S. MARTIN » pour un nom long. "
                            "Vide : nom du titre. Enregistré avec le projet."],
        ["Transition entrée / sortie", "Cut, Fondu, Glissé depuis la gauche, la droite, le bas ou le haut."],
        ["Durée", "En images (frames). À 25 i/s : 12 images = 0,48 s ; 25 images = 1 s."],
        ["Sortie auto après", "Le titre sort seul après la durée indiquée (en secondes). « Manuelle » = reste jusqu'à OUT ou au titre suivant."],
        ["Notes", "Notes de conduite pour l'opérateur, jamais diffusées."],
    ], [4.2, 12.8]))
    s.append(P("Quand un nouveau titre remplace celui à l'antenne, la sortie de l'ancien et l'entrée du nouveau se déroulent "
               "en même temps (enchaînement croisé)."))

    # ------------------------------------------------------------------ 9
    s += H1("9. Passer à l'antenne")
    s += H2("9.1 Principe")
    s.append(P("Le titre <b>en attente</b> (NEXT, vert) est celui sélectionné dans le chutier. <b>PLAY</b> l'envoie à l'antenne "
               "(PGM, rouge). Le titre en attente est aussi celui affiché dans la fenêtre de création."))
    s += H2("9.2 Commandes")
    s.append(table([
        ["Commande", "Effet", "Clavier", "Stream Deck"],
        ["PLAY", "Envoie le titre en attente à l'antenne. Si le titre à l'antenne est en pause, reprend la lecture.", "F1", "Touche 1 ; molette 2 (appui)"],
        ["OUT", "Sortie du titre à l'antenne avec sa transition de sortie.", "F2", "Touche 2 ; molette 1 (appui)"],
        ["PAUSE", "Fige vidéos, séquences et décompte de sortie auto. Nouvel appui : reprise.", "F3", "Touche 3"],
        ["PREVIOUS", "Titre précédent du dossier (s'appelait RETURN avant la 1.2.6 ; PREV. sur la touche Stream Deck).", "F4, Page préc.", "Touche 4"],
        ["NEXT", "Titre suivant du dossier.", "F5, Page suiv.", "Touche 5 (sauf Mini, +, Neo)"],
        ["FOLDER PREV.", "Dossier précédent (le premier titre passe en attente, l'antenne n'est pas modifiée). Boucle au dernier dossier.", "F6", "Touche 6 (XL, + XL) ; molette 1"],
        ["FOLDER NEXT", "Dossier suivant (le premier titre passe en attente, l'antenne n'est pas modifiée). Boucle au premier dossier.", "F7", "Touche 7 (XL, + XL) ; molette 1"],
        ["Tout effacer", "Coupe immédiatement tout ce qui est à l'antenne (sans transition).", "Maj+F2", "-"],
    ], [2.8, 7.6, 2.6, 4.0]))
    s.append(P("Les touches Page précédente / Page suivante permettent d'utiliser une télécommande de présentation (pointeur "
               "type « clicker ») pour PREVIOUS et NEXT. Les boutons de la visu des sorties suivent le même ordre."))
    s += H2("9.3 Mode PowerPoint")
    s.append(P("Activé par défaut (<i>Fichier &gt; Paramètres &gt; Comportement</i>). Quand un titre est à l'antenne, <b>NEXT</b> et "
               "<b>PREVIOUS</b> envoient <b>directement</b> le titre suivant ou précédent à l'antenne, comme dans une présentation. "
               "Quand rien n'est à l'antenne, ils déplacent seulement le titre en attente."))
    s.append(P("Désactivé, NEXT et PREVIOUS ne font que déplacer le titre en attente : il faut ensuite PLAY. Ce mode est plus sûr "
               "quand l'opérateur prépare le titre suivant pendant qu'un autre est à l'antenne."))
    s.append(P("En fin et en début de dossier, NEXT et PREVIOUS restent sur le dernier ou le premier titre (pas de bouclage)."))
    s += H2("9.4 Édition en direct ou copie figée")
    s.append(P("Activée par défaut : le titre à l'antenne et le titre modifié dans la fenêtre de création sont le même objet, toute "
               "modification est diffusée immédiatement. Désactivée (<i>Fichier &gt; Paramètres &gt; Comportement</i>), une copie du titre est "
               "figée au moment du PLAY : on peut retoucher le titre sans effet à l'antenne jusqu'au prochain PLAY. La saisie live "
               "agit toujours sur ce qui est diffusé. Dans les deux cas, le titrage est verrouillé à chaque PLAY (voir 5.3)."))

    # ------------------------------------------------------------------ 10
    s += H1("10. Saisie live (génération des caractères en direct)")
    s.append(fig("09_saisie_live.png", "saisie live : un champ par élément texte du titre ciblé", width=0.6))
    s.append(steps([
        "Choisir la <b>cible</b> : <i>Titre à l'antenne (PGM)</i> ou <i>Titre suivant (NEXT)</i>.",
        "Chaque élément texte du titre apparaît avec son nom (ex. NOM, FONCTION), ainsi que les QR codes (mention « (QR) »).",
        "<b>Direct à chaque frappe</b> coché : chaque caractère tapé part immédiatement à l'antenne.",
        "Décoché : le texte part à la validation (Entrée) ou avec le bouton <b>Envoyer</b>. Recommandé pour corriger un nom à "
        "l'antenne sans montrer la frappe.",
    ]))
    s.append(box("Bonne pratique", "Préparer le titre suivant avec la cible <i>Titre suivant (NEXT)</i>, puis PLAY. "
                 "L'option <i>Ajuster à la largeur</i> du texte évite qu'un nom long déborde du bandeau.", "tip"))
    s.append(P("Les saisies à l'antenne sont notées dans le journal d'exploitation (14.2), une ligne par champ après "
               "une seconde sans frappe : le journal garde la valeur finale, pas chaque lettre."))

    # ------------------------------------------------------------------ 11
    s += H1("11. Les sorties KEY / FILL : écrans, SDI et NDI")
    s += H2("11.1 Visu des sorties")
    s.append(fig("08_sorties.png", "visu des sorties : état d'antenne, FILL, KEY, PROGRAMME et commandes"))
    s.append(bullets([
        "Pavé d'état : <b>À L'ANTENNE</b> (rouge), <b>EN PAUSE</b> (orange), <b>HORS ANTENNE</b> (gris).",
        "<b>FILL</b> : signal couleur sur noir. <b>KEY</b> : transparence en niveaux de gris. <b>PROGRAMME</b> : rendu final sur damier.",
        "Ligne <b>Sorties</b> : écrans actifs, flux NDI avec le nombre de récepteurs connectés, sortie SDI avec "
        "son mode vidéo, l'état de la référence et le nombre d'images manquées. Une sortie en panne affiche "
        "<b>EN DÉFAUT</b>, la cause, ce qu'il faut faire et le délai avant le nouvel essai (voir 11.10).",
        "Ligne <b>Média</b> : nom et temps restant (hh:mm:ss:ii) de la première vidéo ou séquence du titre à "
        "l'antenne, jusqu'à son point OUT, ou jusqu'au bouclage avec la mention « (boucle) ». Figé en pause.",
    ]))
    s += H2("11.2 Paramètres des sorties")
    s.append(fig("12_param_sorties.png", "Sorties > Paramètres : format, type de FILL, écrans, NDI", width=0.62))
    s.append(table([
        ["Paramètre", "Description"],
        ["Résolution", "1920x1080, 1280x720, 3840x2160, 1080x1920 (vertical), 1024x576, 720x576."],
        ["Cadence", "23,976 / 24 / 25 / 29,97 / 30 / 50 / 59,94 / 60 i/s. Détermine la durée des transitions et la lecture des médias."],
        ["Type de fill", "Shaped (prémultiplié) ou unshaped (non prémultiplié). Voir 11.3."],
        ["Écran FILL / Écran KEY", "Écran recevant chaque signal en plein écran. Choisir des écrans autres que celui de l'interface."],
        ["NDI", "Activation, nom de la source, mode : 1 flux avec alpha, 2 flux FILL + KEY, ou les 3."],
        ["Onglet Sortie SDI DeckLink", "Carte, mode keyer externe ou deux sorties, mode vidéo SDI. Voir 11.6."],
    ], [4.2, 12.8]))
    s += H2("11.3 FILL shaped ou unshaped : accorder le keyer")
    s.append(table([
        ["Réglage TitroCast", "Réglage du keyer du mélangeur", "Résultat si mal accordé"],
        ["Shaped (prémultiplié), par défaut", "Shaped / premultiplied / « key multiplié »",
         "Unshaped au mélangeur : bords et zones semi-transparentes trop sombres (halo noir)."],
        ["Unshaped (non prémultiplié)", "Unshaped / linear / non prémultiplié",
         "Shaped au mélangeur : bords et zones semi-transparentes trop claires ou délavées."],
    ], [4.6, 5.6, 6.8]))
    s.append(P("Pour vérifier : afficher un rectangle gris à 50 % d'opacité sur une image fixe et comparer au même gris "
               "obtenu dans un autre outil ; aucun liseré ne doit apparaître sur les bords d'un texte blanc antialiasé."))
    s += H2("11.4 Sorties écran")
    s.append(P("Chaque sortie occupe un écran entier, sans bordure ni curseur. Chaîne type : sortie de la carte graphique "
               "(HDMI ou DisplayPort) vers un convertisseur HDMI/SDI, puis entrées FILL et KEY du mélangeur."))
    s.append(box("Niveaux vidéo : point de contrôle essentiel", [
        "Le KEY doit atteindre <b>100 % (blanc)</b> pour un élément opaque et <b>0 % (noir)</b> pour le transparent. "
        "Si la carte graphique envoie une plage limitée (16-235) alors que le convertisseur attend une pleine plage, ou "
        "l'inverse, le KEY plafonne à environ 92 % (le synthé paraît légèrement transparent) ou les noirs sont écrasés.",
        "Régler la sortie de la carte graphique en <b>RGB pleine plage (0-255)</b> et contrôler au moniteur de forme d'onde "
        "du mélangeur ou d'un analyseur."], "warn"))
    s.append(P("Les deux sorties sont rafraîchies au même moment par le logiciel, mais la synchronisation à l'image près entre "
               "deux sorties de carte graphique n'est pas garantie, ni le verrouillage sur la référence de la régie (genlock). "
               "Vérifier l'absence de décalage KEY / FILL avec un élément en mouvement (voir le protocole de test). "
               "Pour un KEY et un FILL synchrones et verrouillés sur la référence, utiliser la sortie SDI DeckLink (11.6)."))
    s += H2("11.5 Sortie NDI")
    s.append(table([
        ["Mode", "Flux émis", "Usage"],
        ["1 flux avec alpha", "« TitroCast »", "Mélangeurs et logiciels NDI qui gèrent l'alpha (une seule source à ajouter)."],
        ["2 flux FILL + KEY", "« TitroCast FILL » et « TitroCast KEY »", "Mélangeurs ou convertisseurs NDI vers SDI qui reçoivent key et fill séparément."],
        ["Les 3 flux", "Les trois", "Polyvalent ; triple la bande passante réseau."],
    ], [3.6, 5.6, 7.8]))
    s.append(P("Le nom de la source NDI est celui choisi dans les paramètres (« TitroCast » par défaut), précédé du nom de "
               "l'ordinateur dans la liste des sources des récepteurs."))
    s += H2("11.6 Sortie SDI KEY / FILL sur carte DeckLink")
    s.append(P("TitroCast pilote directement les cartes Blackmagic DeckLink par le pilote Desktop Video. C'est la carte "
               "qui cadence la sortie (lecture planifiée) : l'image est stable, au rythme exact du mode vidéo, et "
               "verrouillée sur la référence de la régie si elle est branchée sur la carte."))
    s.append(fig("12b_param_sdi.png", "Paramètres > Sortie SDI DeckLink (ici avec une carte simulée)", width=0.62))
    s.append(table([
        ["Mode", "Câblage", "Synchronisation KEY / FILL"],
        ["Keyer externe (recommandé)", "Une sortie DeckLink : FILL sur un connecteur SDI, KEY sur le connecteur associé, "
         "vers les entrées fill et key du mélangeur", "Assurée par la carte : même image, même horloge"],
        ["Deux sorties", "FILL sur une sortie DeckLink, KEY sur une autre (cartes sans keyer externe, ou deux cartes)",
         "Garantie seulement si les deux sorties partagent la même référence ; à vérifier"],
    ], [3.8, 8.0, 5.2]))
    s.append(Spacer(1, 6))
    s.append(steps([
        "Installer le pilote <b>Blackmagic Desktop Video</b>, redémarrer, vérifier la carte dans <i>Blackmagic Desktop "
        "Video Setup</i>. Pour les cartes à plusieurs connecteurs (Duo, Quad), choisir un profil qui autorise le "
        "keyer externe : le manuel Desktop Video indique quel connecteur porte le KEY.",
        "Dans TitroCast : <i>Sorties &gt; Paramètres</i>, onglet <b>Sortie SDI DeckLink</b>, cocher <b>Activer</b>.",
        "Choisir le mode, la ou les sorties DeckLink (la mention « keyer externe » indique les sorties compatibles) et "
        "le mode vidéo. <b>Automatique</b> choisit le 1080i50 pour un projet 1920 x 1080 à 25 i/s.",
        "Valider : la ligne <b>Sorties</b> de la visu affiche « SDI : » avec la carte et le mode. En cas d'erreur, le "
        "message s'affiche dans la barre d'état.",
        "Régler le keyer du mélangeur en accord avec le type de fill (11.3) et contrôler les niveaux.",
    ]))
    s.append(table([
        ["Format du projet", "Modes SDI proposés"],
        ["1920 x 1080 à 25 i/s", "1080i50 (automatique), 1080p25"],
        ["1920 x 1080 à 50 i/s", "1080p50"],
        ["1920 x 1080 à 29,97 / 30 i/s", "1080i59.94 / 1080i60 (automatique), 1080p29.97 / 1080p30"],
        ["1920 x 1080 à 59,94 / 60 / 23,98 / 24 i/s", "1080p correspondant"],
        ["1280 x 720 à 50 / 59,94 / 60 i/s", "720p correspondant"],
        ["3840 x 2160 à 25 / 29,97 / 30 / 50 / 59,94 / 60 i/s", "2160p correspondant, si la carte le permet"],
        ["720 x 576 à 25 i/s", "576i50 (PAL)"],
    ], [7.0, 10.0]))
    s.append(Spacer(1, 4))
    s.append(P("Le format vertical (1080 x 1920) n'existe pas en SDI. La carte doit aussi accepter le mode choisi : "
               "sinon, l'ouverture de la sortie échoue et le message d'erreur s'affiche."))
    s.append(box("Niveaux et contrôle en SDI", [
        "La carte convertit l'image RVB du logiciel en vidéo YUV. Contrôler au moniteur de forme d'onde : KEY "
        "à <b>100 %</b> (940 en 10 bits) sur un élément opaque, <b>0 %</b> (64) sur le transparent, et aucun "
        "décalage entre KEY et FILL sur un élément en mouvement.",
        "La mention « réf. verrouillée » apparaît quand la carte est calée sur la référence ; « images manquées » "
        "compte les images que la machine n'a pas fournies à temps (elle doit rester à 0)."], "warn"))
    s += H2("11.7 Mires de contrôle")
    s.append(P("<i>Sorties &gt; Mire de contrôle</i> remplace l'image programme par une mire sur <b>toutes</b> les sorties "
               "(écrans, SDI, NDI) : pour caler le keyer du mélangeur et vérifier la chaîne avant l'antenne. Le pavé d'état "
               "affiche <b>MIRE ACTIVE</b> (violet). Choisir <i>Aucune (programme)</i> pour revenir à l'antenne."))
    s.append(table([
        ["Mire", "Contenu", "Ce qu'on vérifie"],
        ["Barres EBU 100/0/75/0", "Blanc 100 %, puis jaune, cyan, vert, magenta, rouge, bleu à 75 %, noir ; opaques",
         "Couleurs et niveaux du FILL au vecteurscope et à la forme d'onde ; KEY à 100 % partout"],
        ["Rampe de KEY 0 à 100 %", "11 paliers blancs de 0 à 100 % d'opacité, par pas de 10 %",
         "Linéarité du KEY (11 niveaux de gris réguliers), accord shaped / unshaped du keyer"],
        ["Grille et zones de sécurité", "Grille 16 x 9, cadres 93 % (vert) et 90 % (jaune), croix centrale, format ; fond transparent",
         "Cadrage, recadrage éventuel du mélangeur ou du projecteur, centrage"],
        ["Blanc 100 %", "Image blanche opaque", "KEY plein blanc (940 en SDI 10 bits), FILL blanc"],
    ], [3.8, 6.6, 6.6]))
    s.append(fig("20_mire_barres.png", "mire de barres EBU : FILL, KEY (blanc : opaque) et programme"))
    s.append(fig("21_mire_rampe_key.png", "rampe de KEY : 11 paliers de 0 à 100 % sur le KEY"))
    s.append(box("Niveaux attendus", [
        "Barres EBU 100/0/75/0 : valeurs RVB pleine échelle 255 (100 %) et 191 (75 %). La carte ou le convertisseur les "
        "transforme en niveaux vidéo : luminance du blanc 100 % = 940 en 10 bits (235 en 8 bits), noir = 64 (16).",
        "Rampe de KEY : chaque palier doit monter d'environ 10 % à la forme d'onde du KEY. Le bandeau d'étiquettes, "
        "opaque, apparaît en blanc 100 % sur le KEY."]))
    s += H2("11.8 Sortie preview (PVW)")
    s.append(P("La sortie preview montre le <b>titre en attente</b> (cadre vert du chutier), c'est-à-dire ce que PLAY "
               "enverra à l'antenne, composé sur fond noir et opaque. Usage : un moniteur de régie pour le réalisateur, "
               "ou l'entrée preview d'un mélangeur ou d'un enregistreur."))
    s.append(fig("24_param_pvw.png", "Paramètres > Preview (PVW)", width=0.62))
    s.append(table([
        ["Sortie", "Réglage", "Remarque"],
        ["Écran PVW", "Choisir un écran", "Comme les sorties FILL et KEY : un écran entier, sans bordure"],
        ["NDI", "Cocher « Flux NDI ... PVW »", "Source « <nom de la source> PVW »"],
        ["SDI", "Choisir une sortie DeckLink libre", "Image seule (pas de keyer), même mode vidéo que l'onglet SDI ; "
                                                   "ne doit pas être une sortie du programme"],
    ], [3.0, 5.4, 8.6]))
    s.append(P("Le preview est une image fixe (première image des vidéos et séquences, à l'instant zéro des transitions) ; "
               "les minuteurs et champs {HEURE} y restent vivants. Si le titre en attente est aussi celui à l'antenne "
               "(« PGM / NEXT »), le preview montre le même titre que le programme."))

    # ------------------------------------------------------------------ 12
    s += H2("11.9 Travailler en 4K (2160p)")
    s.append(P("TitroCast rend et envoie la 4K UHD (3840 x 2160) sur toutes ses sorties. Une image 4K pèse 4 fois une image "
               "HD : 3840 x 2160 x 4 octets = 33 177 600 octets, soit environ 33,2 Mo par image et par déclinaison "
               "(FILL, KEY, alpha), donc environ 830 Mo/s par déclinaison à 25 i/s. Seules les déclinaisons demandées par "
               "les sorties actives sont calculées, et en 4K le calcul est réparti sur plusieurs cœurs. Les temps "
               "ci-dessous ont été mesurés sur la machine de compilation : les vérifier sur la machine de diffusion "
               "avec l'autotest."))
    s.append(table([
        ["Repère", "1080p25", "2160p25"],
        ["Budget de préparation des sorties (charte)", "8 ms par image", "20 ms par image"],
        ["Période image à 25 i/s", "40 ms", "40 ms"],
        ["FILL + KEY + alpha mesurés en 1.2.2 (4 cœurs)", "11,8 ms", "58,5 ms"],
        ["FILL + KEY + alpha mesurés en 1.2.3 (même machine)", "3,6 ms", "9,5 ms"],
        ["Mesurés en 1.3.2 sous Windows (machine de compilation)", "6,6 ms", "16,6 ms"],
        ["Allocation de type Windows, 1.3.3 (2 passes)", "7,8 à 8,6 ms", "18,2 à 19,8 ms"],
        ["Allocation de type Windows, 1.3.4 (3 passes)", "4,2 à 4,6 ms", "10,5 à 11,9 ms"],
    ], [7.0, 4.5, 5.5]))
    s.append(P("Jusqu'à la 1.3.0, l'autotest mesurait 7 images : sur une même machine, le 1080p variait de 6,2 à 9,6 ms "
               "d'une passe à l'autre. Depuis la 1.3.1, il mesure 30 images après 5 images de chauffe, ramasse-miettes "
               "suspendu : sur la même machine, de 4,5 à 5,4 ms. Le code des sorties n'a pas changé, seule la mesure."))
    s.append(P("Sous Windows, l'autotest 1.3.2 comptait environ 6 100 défauts de page par image en 1080p et 24 000 en "
               "2160p : le système fournissait à chaque image des pages mémoire neuves, remises à zéro, pour chaque "
               "déclinaison (8,3 Mo en 1080p, 33,2 Mo en 2160p). Depuis la 1.3.4, les images des déclinaisons sont "
               "recyclées d'une image de sortie à l'autre : plus aucun défaut de page, et le temps des sorties baisse "
               "d'environ 45 % avec une allocation de type Windows (tableau ci-dessus). Sous Linux, qui recyclait déjà "
               "sa mémoire, aucun gain : léger surcoût (moins de 1 ms en 1080p), largement dans le budget."))
    s.append(box("Travailler en 4K", [
        "Avant l'événement, lancer l'autotest (commande en 2.1) : la ligne <b>Performance</b> donne, en 1080p et en "
        "2160p, le temps de rendu et le temps médian de préparation des sorties sur 30 images (après 5 images de "
        "chauffe), son détail par déclinaison (FILL, KEY, NDI alpha), le temps sous lequel restent 90 % des images, "
        "le nombre de défauts de page par image (pages mémoire neuves que le système doit fournir : nombreux, ils "
        "ralentissent les sorties) et indique si la médiane tient le budget.",
        "Pendant l'exploitation, surveiller l'indicateur <b>Charge</b> : en orange, désactiver les sorties inutiles "
        "(un flux NDI non regardé coûte autant qu'un flux regardé), fermer la fenêtre de visu détachée, ou passer le "
        "projet en 1080p si la régie le permet.",
        "En SDI 4K, la carte DeckLink doit gérer le 2160p (modèle 12G-SDI) : la sortie 2160p n'est proposée que si la "
        "carte la gère.",
        "En NDI 4K, compter environ 250 Mbit/s par flux en 2160p60 (SpeedHQ) : réseau gigabit dédié conseillé.",
    ]))
    s += H2("11.10 Sortie en panne : relance automatique")
    s.append(P("Chaque sortie (écran FILL, KEY ou PVW, NDI, SDI) est surveillée chaque seconde. Une sortie en panne "
               "est fermée et relancée seule, sans toucher aux autres : l'antenne continue sur les sorties saines. Les "
               "nouveaux essais ont lieu après 2 s, 4 s, 8 s, puis toutes les 10 s tant que la cause persiste ; "
               "<i>Sorties &gt; Relancer les sorties</i> force un essai immédiat des sorties en défaut, sans toucher "
               "aux autres."))
    s.append(P("Valider <i>Sorties &gt; Paramètres</i> ne rouvre que les sorties dont le réglage a changé : activer, "
               "renommer ou changer le mode du NDI ne coupe ni les écrans ni la sortie SDI. Les flux NDI sont créés "
               "en arrière-plan (« ouverture en cours » dans la visu) : l'antenne ne saute aucune image. L'API HTTP "
               "et le Stream Deck ne sont relancés que si leurs propres réglages changent. Changer le format du "
               "projet (résolution, cadence) rouvre toutes les sorties, ce qui est normal."))
    s.append(table([
        ["Situation", "Ce qui se passe", "Ce qu'il faut faire"],
        ["Écran de sortie débranché", "La fenêtre de sortie se masque, la visu affiche « EN DÉFAUT, écran débranché »",
         "Le rebrancher : la sortie revient dès que Windows le détecte."],
        ["Écran absent au lancement", "La barre d'état indique l'écran manquant ; nouvel essai automatique",
         "Le brancher, ou choisir un autre écran dans Sorties &gt; Paramètres."],
        ["Flux NDI en erreur", "Les flux sont recréés à chaque essai", "Si l'erreur persiste, redémarrer TitroCast."],
        ["Carte DeckLink occupée ou en erreur", "La sortie SDI est rouverte à chaque essai",
         "Fermer Media Express et les autres logiciels Blackmagic ; vérifier la carte dans Desktop Video Setup."],
    ], [4.2, 6.4, 6.4]))
    s.append(P("Le journal d'exploitation note une ligne <b>ERREUR</b> par cause (« en panne : ... ; relance "
               "automatique ») et une ligne <b>SORTIE</b> au rétablissement, jamais une ligne par image ni par essai."))

    s += H1("12. Pilotage par Stream Deck")
    s.append(fig("16_streamdeck.png", "disposition par défaut d'un Stream Deck MK.2 (15 touches) : fonctions, "
                 "dossiers (dossier en cours plus clair), titres (rouge : à l'antenne, vert : en attente)", width=0.55))
    s.append(steps([
        "<b>Fermer le logiciel Elgato Stream Deck</b> (y compris dans la zone de notification) : il bloque l'accès au périphérique.",
        "Brancher le Stream Deck en USB, avant ou après le lancement de TitroCast : il est recherché toutes les "
        "2 s. Au premier branchement sur un ordinateur, Windows installe son pilote pendant quelques secondes : "
        "le Stream Deck est repris dès qu'il est prêt.",
        "La barre d'état affiche le modèle détecté, par exemple « Stream Deck Original (15 touches) », ou "
        "« non connecté (détection automatique) » ; la cause s'affiche en survolant la barre d'état. Débranché "
        "puis rebranché, il est repris seul, avec la disposition de son modèle.",
    ]))
    s += H2("12.1 Disposition par défaut")
    s.append(P("La ligne du haut garde les fonctions essentielles ; à partir de 3 lignes de touches, la deuxième "
               "ligne donne un accès direct aux dossiers du chutier ; les autres touches affichent les titres du "
               "dossier en cours, dans l'ordre du chutier."))
    s.append(table([
        ["Modèle", "Ligne 1", "Ligne 2", "Lignes suivantes"],
        ["MK.2 / Original, 15 touches (3 x 5)", "PLAY, OUT, PAUSE, PREV., NEXT", "5 touches DOSSIER", "5 touches TITRE"],
        ["XL, 32 touches (4 x 8)", "idem + FOLDER PREV., FOLDER NEXT, MIRE", "8 touches DOSSIER", "16 touches TITRE"],
        ["+ XL, 36 touches (4 x 9)", "idem XL + MINUT. A", "9 touches DOSSIER", "18 touches TITRE"],
        ["+ et Neo, 8 touches (2 x 4)", "PLAY, OUT, PAUSE, PREV.", "4 touches TITRE", "-"],
        ["Mini, 6 touches (2 x 3)", "PLAY, OUT, PAUSE", "3 touches TITRE", "-"],
    ], [5.2, 4.8, 3.3, 3.7]))
    s += H2("12.2 Touches DOSSIER et TITRE")
    s.append(table([
        ["Touche", "Affichage", "Appui"],
        ["TITRE", "Nom du titre (ou son nom Stream Deck, 8) ; rouge à l'antenne, vert en attente, gris sinon, "
                  "comme les badges PGM et NEXT du chutier.",
         "Le titre passe directement à l'antenne avec sa transition d'entrée, comme PLAY. Déjà à l'antenne : rien."],
        ["DOSSIER", "Nom du dossier ; violet clair pour le dossier en cours.",
         "Ce dossier devient le dossier en cours : ses titres s'affichent sur les touches TITRE ; son premier "
         "titre est mis en attente. Rien ne change à l'antenne."],
        ["AUTRES TITRES / AUTRES DOSSIERS", "Bleu, avec le numéro de page (page 1/3).",
         "Plus de titres (ou de dossiers) que de touches : la dernière touche du groupe passe à la page suivante "
         "(après la dernière, retour à la première) et met en attente le premier titre de la page."],
    ], [3.6, 6.4, 7]))
    s.append(P("La page affichée suit le titre en attente : PREV., NEXT, FOLDER PREV., FOLDER NEXT, le chutier ou "
               "l'API font défiler les touches. Un titre renommé, ajouté ou déplacé dans le chutier met les touches "
               "à jour aussitôt."))
    s += H2("12.3 Molettes des Stream Deck + et + XL")
    s.append(table([
        ["Molette", "Rotation", "Appui"],
        ["1 (gauche)", "Dossier suivant / précédent (FOLDER NEXT / PREV.)", "OUT"],
        ["2", "Titre en attente suivant / précédent, sans passage à l'antenne", "PLAY"],
    ], [3, 9, 5]))
    s.append(P("Les autres molettes et l'écran tactile ne sont pas utilisés."))
    s += H2("12.4 Modifier la disposition")
    s.append(fig("13_param_controle.png", "Paramètres > Contrôle : API HTTP et disposition des touches par modèle", width=0.62))
    s.append(P("<i>Paramètres &gt; Contrôle</i>, groupe Stream Deck : choisir le modèle dans <b>Disposition pour</b> "
               "(le modèle branché est proposé en premier), puis l'action de chaque touche dans la grille, qui "
               "reproduit le Stream Deck (gauche à droite, haut en bas). <b>Disposition par défaut</b> rétablit celle "
               "du tableau 12.1. Chaque modèle garde sa propre disposition, enregistrée sur ce PC ; les noms des "
               "touches TITRE sont enregistrés avec le projet."))
    s.append(P("Actions possibles : PLAY, OUT, PAUSE, PREVIOUS, NEXT, FOLDER PREV., FOLDER NEXT, les commandes de "
               "minuteur (MINUT. A ou B : départ / pause ; RAZ A ou B : remise à zéro), MIRE (barres EBU, nouvel "
               "appui : retour au programme), DOSSIER, TITRE ou rien. Les touches de minuteur affichent le temps "
               "restant, en vert (normal), orange (alerte) ou rouge (fin), en gris à l'arrêt. PLAY est rouge quand un "
               "titre est à l'antenne et affiche le titre en attente ; PAUSE est ambre, plus vive avec la mention EN "
               "PAUSE. La luminosité est réglable."))
    s.append(P("Depuis la 1.4.0, l'ancienne affectation des 15 touches est remplacée par la disposition par défaut "
               "ci-dessus : la refaire dans la grille si elle avait été modifiée."))
    s.append(box("Garder le logiciel Elgato ou utiliser Bitfocus Companion",
                 "Si le logiciel Elgato doit rester ouvert (autres usages du Stream Deck), désactiver le Stream Deck dans "
                 "TitroCast et piloter par l'API HTTP (chapitre 13) avec Bitfocus Companion ou toute action capable "
                 "d'envoyer une requête HTTP."))

    # ------------------------------------------------------------------ 13
    s += H1("13. Télécommande web et API HTTP")
    s.append(P("TitroCast intègre un petit serveur web (port <b>8765</b> par défaut). Depuis un téléphone, une tablette ou un "
               "autre ordinateur du même réseau, ouvrir <b>http://&lt;adresse IP de la machine&gt;:8765/</b> affiche une "
               "télécommande qui se met à jour deux fois par seconde."))
    s.append(fig("15_telecommande_web.png", "télécommande web : transport, minuteurs, champs du titre, mires", width=0.42))
    s.append(bullets([
        "<b>Minuteurs</b> : temps affiché par le titre (couleur d'alerte et de fin comprises), départ / pause, RAZ, plus ou "
        "moins une minute, pour les canaux A à D. Le symbole || signale un minuteur arrêté.",
        "<b>Champs du titre</b> : formulaire des textes et QR codes du titre <i>À l'antenne</i> ou <i>En attente</i>. "
        "Le formulaire se recharge quand le titre change. Entrée ou <b>ENVOYER TOUT</b> envoie les valeurs ; "
        "<i>direct à chaque frappe</i> envoie au fil de la saisie. Pratique pour confier la saisie des noms à un "
        "assistant sur tablette.",
        "<b>Mires</b> : barres EBU, rampe de KEY, grille, blanc, arrêt (voir 11.7).",
    ]))
    s.append(table([
        ["Adresse (GET ou POST)", "Effet"],
        ["/api/play, /api/pause, /api/out", "PLAY, PAUSE, OUT"],
        ["/api/next, /api/previous", "NEXT, PREVIOUS (/api/return reste accepté)"],
        ["/api/folder_next, /api/folder_previous", "Dossier suivant, précédent"],
        ["/api/status", "État en JSON : titre à l'antenne, en attente, dossiers, titres du dossier en cours (nom, identifiant), pause, format"],
        ["/api/text?name=NOM&amp;value=Jean%20DUPONT", "Change le texte NOM du titre à l'antenne (ajouter &amp;target=cue pour le titre suivant)"],
        ["/api/cue?folder=0&amp;title=2", "Met en attente le 3e titre du 1er dossier (numérotation à partir de 0)"],
        ["/api/take?id=&lt;identifiant&gt;", "Ce titre à l'antenne avec sa transition d'entrée, rien s'il y est déjà ; "
                                             "identifiants des titres du dossier en cours : champ titles de /api/status"],
        ["/api/fields?target=program", "Champs modifiables (textes, QR codes) du titre à l'antenne (target=cue : en attente)"],
        ["/api/timer?ch=A&amp;action=toggle", "Minuteur : start, pause, toggle, reset, restart ; add&amp;value=60 ajoute 60 s ; "
                                              "duration&amp;value=300 impose 5 min au canal"],
        ["/api/pattern?name=bars", "Mire : bars, key_ramp, grid, white ; off pour revenir au programme"],
    ], [7.2, 9.8]))
    s.append(H3("Exemple avec Bitfocus Companion"))
    s.append(P("Ajouter une connexion « Generic HTTP », puis sur chaque bouton une action <i>GET</i> vers "
               "<b>http://192.168.1.20:8765/api/next</b> (remplacer par l'adresse de la machine TitroCast)."))
    s.append(box("Sécurité", "L'API n'a pas d'authentification. Ne l'activer que sur un réseau de régie maîtrisé, ou "
                 "décocher <i>Accessible depuis le réseau</i> pour la limiter à la machine locale. Le pare-feu Windows peut "
                 "demander une autorisation au premier lancement.", "warn"))

    # ------------------------------------------------------------------ 14
    s += H1("14. Projets et fichiers")
    s.append(table([
        ["Action", "Menu", "Raccourci"],
        ["Nouveau projet (un dossier, un bandeau)", "Fichier > Nouveau projet", "Ctrl+N"],
        ["Ouvrir un projet .titrocast", "Fichier > Ouvrir...", "Ctrl+O"],
        ["Enregistrer", "Fichier > Enregistrer", "Ctrl+S"],
        ["Enregistrer sous", "Fichier > Enregistrer sous...", "Ctrl+Maj+S"],
        ["Projet de démonstration", "Fichier > Projet de démonstration", "-"],
    ], [7, 6.5, 3.5]))
    s.append(bullets([
        "Le fichier <b>.titrocast</b> est un fichier texte (JSON) : format, dossiers, titres, éléments, transitions.",
        "Les médias ne sont pas copiés dans le projet : les ranger dans un sous-dossier du projet et copier l'ensemble.",
        "Un astérisque dans la barre de titre signale des modifications non enregistrées ; la fermeture propose d'enregistrer.",
        "Format et cadence sont enregistrés dans le projet ; écrans, NDI, Stream Deck et comportement sont des réglages "
        "de la machine (dossier de configuration de l'utilisateur).",
    ]))
    s.append(fig("14_param_comportement.png", "Paramètres > Comportement", width=0.62))
    s += H2("14.1 Sauvegarde de secours")
    s.append(bullets([
        "Toutes les 60 secondes (réglable dans <i>Fichier &gt; Paramètres &gt; Comportement</i>, 0 = désactivée), si le projet a changé, "
        "une copie de secours est écrite dans le dossier de configuration (sous-dossier <b>autosave</b>). Le fichier "
        "projet .titrocast n'est <b>jamais</b> écrasé par cette copie.",
        "À la fermeture normale, la copie est supprimée. Après un plantage ou une coupure de courant, le lancement suivant "
        "propose : « Restaurer cette sauvegarde ? ». Oui : le projet revient tel qu'à la dernière copie, marqué modifié ; "
        "Ctrl+S l'enregistre à son emplacement d'origine. Non : la copie est supprimée.",
        "Deux instances de TitroCast ouvertes en même temps ne déclenchent pas de fausse alerte.",
    ]))
    s += H2("14.2 Journal d'exploitation")
    s.append(P("<i>Aide &gt; Ouvrir le dossier des journaux</i>. Un fichier par jour, <b>journal_AAAA-MM-JJ.txt</b>, lisible "
               "dans un éditeur de texte ou un tableur (colonnes séparées par des tabulations) : heure à la milliseconde, "
               "catégorie, détail."))
    s.append(table([
        ["Catégorie", "Événement noté"],
        ["PLAY, OUT, PAUSE, CLEAR, AUTO", "Passages à l'antenne (titre et dossier), sorties, pauses, sortie automatique"],
        ["TEXTE", "Valeur finale d'un champ modifié en direct (saisie live, formulaire web, API)"],
        ["MINUTEUR, MIRE", "Commandes de minuteur, mires activées ou arrêtées"],
        ["VERROU", "Verrouillage ou déverrouillage du titrage par l'opérateur, relâchement en fin d'antenne"],
        ["IMPORT", "Import et resynchronisation de tableaux"],
        ["ERREUR, SORTIE", "Panne d'une sortie et relance automatique (une ligne par cause, pas une par essai), rétablissement"],
        ["SESSION", "Démarrage, fermeture normale, reprise après incident"],
    ], [5.0, 12.0]))
    s.append(P("Le même dossier contient <b>titrocast.log</b> (journal technique, 3 fichiers de 1 Mo en rotation) et "
               "<b>crash.log</b> (trace en cas de plantage). Les joindre à toute remontée de bug."))

    # ------------------------------------------------------------------ 15
    s += H1("15. Raccourcis clavier")
    s.append(table([
        ["Raccourci", "Action", "Raccourci", "Action"],
        ["F1", "PLAY", "Ctrl+Z / Ctrl+Y", "Annuler / rétablir"],
        ["F2", "OUT", "Ctrl+D", "Dupliquer l'élément"],
        ["Maj+F2", "Tout effacer (cut)", "Suppr", "Supprimer l'élément"],
        ["F3", "PAUSE", "Flèches (Maj)", "Déplacer de 1 px (10 px)"],
        ["F4 / Page préc.", "PREVIOUS", "Ctrl+Maj+Haut / Bas", "Premier plan / arrière-plan"],
        ["F5 / Page suiv.", "NEXT", "Échap", "Outil Sélection, désélection"],
        ["F6", "FOLDER PREV.", "Ctrl+,", "Paramètres"],
        ["F7", "FOLDER NEXT", "Ctrl+N / O / S", "Nouveau / Ouvrir / Enregistrer"],
        ["F9", "Minuteur A : départ / pause", "Maj+F9", "Minuteur A : remise à zéro"],
        ["Ctrl+L", "Verrouiller / déverrouiller le titrage", "", ""],
    ], [3.2, 3.9, 4.4, 5.5]))
    s.append(P("Les commandes d'antenne (F1 à F9, Page préc. / suiv.) fonctionnent quelle que soit la fenêtre active de TitroCast. "
               "<b>Maj</b> désigne la touche <b>Shift</b> (majuscule, flèche vers le haut sur la plupart des claviers)."))

    # ------------------------------------------------------------------ 16
    s += H1("16. Dépannage")
    s.append(table([
        ["Symptôme", "Cause probable", "Solution"],
        ["Windows bloque l'installeur", "Exécutable non signé (SmartScreen)", "Informations complémentaires > Exécuter quand même."],
        ["« Stream Deck : non connecté (détection automatique) »", "Logiciel Elgato ouvert, câble, port USB, pilote en cours d'installation au premier branchement", "Fermer le logiciel Elgato, vérifier le câble : la reprise est automatique (2 s). Le détail s'affiche en survolant la barre d'état."],
        ["Source NDI absente sur le récepteur", "NDI désactivé, pare-feu, réseau différent", "Activer NDI dans les paramètres, autoriser TitroCast dans le pare-feu, vérifier le sous-réseau."],
        ["La vidéo repart en boucle", "Fin de lecture réglée sur Boucle (projets antérieurs à 1.2.2)",
         "Propriétés &gt; Lecture &gt; Fin de lecture : Tenir la dernière image, Disparaître ou Sortie automatique (7.1)."],
        ["Source NDI visible mais aucune image", "Rien à l'antenne (les 3 flux sont alors noirs ou transparents), "
         "pare-feu Windows bloquant la connexion entrante",
         "Mettre un titre à l'antenne ou activer Sorties &gt; Mire de contrôle &gt; Barres EBU. Lire le compteur "
         "« NDI : ... (n connexion(s)) » de la visu : 0 avec un récepteur ouvert = pare-feu ou réseau. L'installeur 1.2.2 "
         "ajoute la règle de pare-feu « TitroCast » ; sinon l'autoriser à la main (profils Privé et Public)."],
        ["Synthé un peu transparent au mélangeur", "Plage de niveaux limitée / pleine mal accordée", "Carte graphique en RGB pleine plage ; vérifier le KEY à 100 % à la forme d'onde."],
        ["Halo sombre ou clair autour des textes", "Fill shaped / unshaped différent du keyer", "Accorder le réglage (11.3)."],
        ["Décalage entre KEY et FILL", "Sorties de carte graphique non synchrones", "Utiliser les flux NDI ou un mélangeur qui resynchronise ; voir le protocole de test."],
        ["Vidéo MOV sans transparence", "Codec sans alpha (H.264, ProRes 422)", "Réexporter en ProRes 4444 ou Animation avec alpha. Vérifier « yuva » ou « argb » dans Infos."],
        ["Saccades à l'antenne", "Machine chargée, cadence élevée, médias lourds", "Fermer les autres logiciels, réduire le nombre de flux NDI, vérifier avec le protocole de test."],
        ["Police différente à l'antenne", "Police absente de la machine", "Installer la police, rouvrir le projet."],
        ["Visu : « EN DÉFAUT » sur une sortie", "Écran débranché, carte ou flux en erreur",
         "Lire la cause et l'action affichées ; la sortie se relance seule (11.10). Sorties &gt; Relancer les sorties "
         "force un essai immédiat, sans couper les autres sorties."],
        ["Écran de sortie recouvre l'interface", "Sortie affectée à l'écran principal", "Choisir un autre écran dans les paramètres (un avertissement s'affiche)."],
        ["Port 8765 indisponible", "Autre logiciel sur ce port", "Changer le port dans Paramètres > Contrôle."],
        ["« Aucune carte DeckLink disponible »", "Pilote Desktop Video absent, carte non reconnue",
         "Installer le pilote, redémarrer, vérifier la carte dans Desktop Video Setup."],
        ["« ne propose pas le keyer externe »", "Carte sans keyer externe ou profil inadapté",
         "Changer le profil dans Desktop Video Setup, ou choisir le mode deux sorties."],
        ["Ouverture de la sortie SDI impossible", "Mode vidéo refusé par la carte, carte utilisée par un autre logiciel",
         "Fermer Media Express et les autres logiciels Blackmagic, essayer un autre mode vidéo."],
        ["Images manquées sur la sortie SDI", "Machine trop chargée", "Mêmes mesures que pour les saccades ; éviter la 4K sur une petite machine."],
        ["Indicateur Charge orange ou rouge", "Trop de sorties actives, 4K sur une machine modeste, autres logiciels",
         "Désactiver les sorties inutiles, fermer la visu détachée et les autres logiciels, passer en 1080p ; lancer "
         "l'autotest pour connaître la marge de la machine (11.9)."],
        ["QR code illisible par les téléphones", "Trop petit, contraste faible, couleurs inversées",
         "Agrandir, modules foncés sur fond clair, éviter la transparence du fond ; tester depuis le fond de la salle."],
        ["Le minuteur ne bouge pas", "Canal arrêté ou autre canal piloté",
         "Vérifier le canal de l'élément (A à D) et lancer ce canal (F9 = canal A)."],
        ["Import : colonnes non associées", "En-têtes différents des noms d'éléments",
         "Associer à la main dans le tableau de correspondance, ou renommer les éléments du gabarit."],
        ["Import : caractères accentués faux", "CSV dans un encodage inattendu",
         "Enregistrer le CSV en UTF-8 depuis le tableur, ou importer directement le fichier .xlsx."],
        ["La sortie reste sur une mire", "Mire activée (pavé MIRE ACTIVE)",
         "Sorties > Mire de contrôle > Aucune (programme), ou /api/pattern?name=off."],
    ], [4.2, 4.6, 8.2]))

    # ------------------------------------------------------------------ 17
    s += H1("17. Annexe : rappels techniques")
    s.append(table([
        ["Sujet", "Rappel"],
        ["Zones de sécurité (EBU R 95)", "Action : 93 % de l'image (3,5 % de marge de chaque côté). Graphisme : 90 % (5 % de marge)."],
        ["Durées en images", "Durée (s) = nombre d'images / cadence. À 25 i/s : 1 image = 40 ms ; à 50 i/s : 20 ms."],
        ["Alpha prémultiplié", "Couleur prémultipliée = couleur x alpha / 255. Un blanc à 50 % devient un gris 128 dans le FILL shaped."],
        ["KEY", "Luminance du KEY = alpha : 255 (100 %) opaque, 0 transparent. En SDI 10 bits plage légale : blanc 940, noir 64."],
        ["Plages RGB", "Pleine plage : 0-255. Plage limitée (vidéo) : 16-235. Un écart entre émetteur et récepteur fausse le KEY."],
        ["SDI 10 bits", "Plage légale : noir 64, blanc 940 (luminance). Le KEY suit la même échelle."],
        ["NDI et alpha", "TitroCast envoie le flux avec alpha en BGRA non prémultiplié, format prévu par le SDK NDI."],
        ["Fichier de réglages", "Dossier de configuration de l'utilisateur (Windows : sous %LOCALAPPDATA%), fichier settings.json, "
                                "sous-dossiers autosave (secours) et logs (journaux)."],
        ["Barres EBU 100/0/75/0", "Blanc à 100 %, noir à 0 %, couleurs primaires et complémentaires à 75 % d'amplitude "
                                  "(RVB 191 sur 255), saturation 100 %."],
        ["QR code", "Norme ISO/IEC 18004. Correction M : environ 15 % de redondance. Jusqu'à 26 caractères : 25 x 25 modules "
                    "(version 2) ; jusqu'à 42 : 29 x 29 (version 3). Plus le contenu est long, plus les modules sont petits."],
    ], [4.4, 12.6]))
    return s
