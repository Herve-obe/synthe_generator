<p align="center"><img src="docs/img/logo_titrocast.png" alt="Logo TitroCast" width="560"></p>

# TitroCast : générateur de caractères KEY / FILL

Logiciel de création et de diffusion de synthés (titrages) en direct pour l'événementiel :
sorties **KEY et FILL** (écrans, **SDI sur carte DeckLink**), **NDI**, ingest **PNG / TGA / séquences TGA / MOV avec alpha**,
pilotage **Stream Deck**. Python + Qt (PySide6), multiplateforme (Windows, macOS, Linux).

## Couverture du cahier des charges

| Exigence | Implémentation |
|---|---|
| Deux canaux de sortie key et fill | Sortie **SDI KEY/FILL sur carte Blackmagic DeckLink** (keyer externe ou deux sorties), 2 sorties plein écran (FILL, KEY) sur les écrans de votre choix, flux NDI « FILL » et « KEY » séparés. Fill **shaped** (prémultiplié) ou **unshaped** au choix |
| Ingest PNG avec alpha | `+ Image PNG/TGA` (Pillow, alpha conservé) |
| Ingest séquence d'images TGA | `+ Séquence TGA` : choisir une image, toute la séquence numérotée est détectée (`nom_0001.tga`...). TGA RLE, 24/32 bits. Cadence, boucle, cache et préchargement |
| Ingest .MOV avec alpha | `+ Vidéo MOV` : décodage FFmpeg (PyAV) en RGBA : ProRes 4444, QuickTime Animation, PNG-in-MOV... Boucle ou tenue sur la dernière image |
| Génération des caractères en live | Panneau **Saisie live** : les champs texte du titre à l'antenne (ou du suivant) se modifient à chaque frappe. Champs dynamiques `{HEURE}`, `{HM}`, `{DATE}`. API HTTP `/api/text` |
| Création graphique de base | Outils Texte, Rectangle (coins arrondis), Ellipse / Cercle (Maj), Ligne, Triangle. Panneau couleur **R, G, B + opacité (transparence) + hexa**, contour, ombre, rotation, opacité de calque |
| Gestion du NDI | 1 flux avec alpha et/ou 2 flux séparés `<nom> FILL` + `<nom> KEY`. Runtime NDI embarqué (cyndilib) |
| Pilotage Stream Deck (play, out, pause, previous, next, folder prev., folder next, accès direct aux dossiers et aux titres) | USB direct, touches illustrées avec l'état (PLAY rouge à l'antenne, PAUSE ambre, titre rouge à l'antenne et vert en attente). Disposition configurable par modèle (MK.2, XL, +, + XL, Mini, Neo), molettes des + et + XL. Alternative : API HTTP (Bitfocus Companion) |
| Chutier type PowerPoint | Dossiers + vignettes des titres, glisser-déposer pour réordonner, badges **PGM** (rouge) et **NEXT** (vert) |
| Fenêtre de création principale | Canevas WYSIWYG (même moteur que l'antenne), poignées, aimantation au centre, zones de sécurité 93 % / 90 %, annuler / rétablir |
| Fenêtre de visu des sorties key et fill | Moniteurs **FILL**, **KEY** et **PROGRAMME** (sur damier), état d'antenne, état des sorties, boutons de transport. Détachable en fenêtre flottante |

## Nouveautés 1.4.0 : touches Stream Deck configurables

| Fonction | Résumé |
|---|---|
| Disposition par modèle | *Paramètres > Contrôle* : grille qui reproduit le Stream Deck choisi (MK.2 15 touches, XL 32, + 8, + XL 36, Mini 6, Neo 8), modèle branché proposé en premier, bouton *Disposition par défaut*. Chaque modèle garde sa disposition, enregistrée sur le PC |
| Disposition par défaut | Ligne du haut : fonctions essentielles (PLAY, OUT, PAUSE, PREV., NEXT, puis FOLDER PREV., FOLDER NEXT, MIRE, MINUT. A selon la largeur). À partir de 3 lignes : une ligne de touches DOSSIER. Reste : touches TITRE |
| Touches TITRE | Titres du dossier en cours, dans l'ordre du chutier : un appui envoie le titre directement à l'antenne avec sa transition d'entrée ; déjà à l'antenne, rien. Rouge à l'antenne, vert en attente |
| Touches DOSSIER | Un dossier par touche : un appui en fait le dossier en cours et affiche ses titres, sans toucher à l'antenne |
| Pages | Plus de titres ou de dossiers que de touches : la dernière touche du groupe (AUTRES TITRES, AUTRES DOSSIERS) passe à la page suivante ; la page suit le titre en attente |
| Nom de touche | *Propriétés > Titre > Nom Stream Deck* (vide : nom du titre), enregistré avec le projet. Noms longs répartis sur plusieurs lignes |
| Molettes | Stream Deck + et + XL : molette 1 = dossiers (appui OUT), molette 2 = titre en attente (appui PLAY) |
| API | `/api/take?id=...` envoie un titre à l'antenne ; `/api/status` liste les dossiers et les titres du dossier en cours (identifiants) |
| Mise à jour | L'ancienne affectation des 15 touches est remplacée par la disposition par défaut |

## Nouveautés 1.3.5 : retours d'exploitation

| Fonction | Résumé |
|---|---|
| Réglages sans coupure | Valider *Sorties > Paramètres* ne rouvre que les sorties dont le réglage a changé : activer ou modifier le NDI ne coupe plus les écrans FILL et KEY ni la sortie SDI. L'API HTTP et le Stream Deck ne sont relancés que si leurs propres réglages changent |
| NDI sans à-coup | Runtime NDI chargé et flux créés en arrière-plan (« ouverture en cours » dans la visu) : l'antenne ne saute plus d'images. Le chargement bloquait l'interface environ 350 ms sur la machine de compilation |
| Stream Deck automatique | Recherché toutes les 2 s : branché après le lancement (premier branchement, pendant que Windows installe le pilote) ou rebranché, il est repris seul. Les touches sont dessinées dans le fil du Stream Deck, seules celles qui changent |
| Lecteur vidéo allégé | Propriétés > Lecture : Fin de lecture, Position et Lecture visibles ; Aller à, Marquer, Effacer et Points IN / OUT repliés dans « Découpe IN / OUT », dont l'en-tête résume la découpe |

## Nouveautés 1.3.4 : sorties plus rapides sous Windows et macOS

| Fonction | Résumé |
|---|---|
| Images recyclées | Les images FILL, KEY et NDI alpha sont réutilisées d'une image de sortie à l'autre, au lieu de demander au système des pages mémoire neuves (8,3 Mo par déclinaison en 1080p, 33,2 Mo en 2160p). L'autotest Windows 1.3.2 comptait environ 6 100 défauts de page par image en 1080p ; désormais aucun |
| Gain mesuré | Allocation de type Windows, même machine : 1080p de 7,8 à 8,6 ms vers 4,2 à 4,6 ms, 2160p de 18,2 à 19,8 ms vers 10,5 à 11,9 ms. Sous Linux (mémoire déjà recyclée par le système) : léger surcoût, moins de 1 ms en 1080p |

## Nouveautés 1.3.3 : logo définitif

| Fonction | Résumé |
|---|---|
| Logo | Accroche « Live video character generator » (fenêtre *Aide > À propos*, couverture des PDF, en-tête de ce README) |
| Documentation | Maj désigne la touche Shift : précisé dans le mode d'emploi (raccourcis) et le protocole de test |

## Nouveautés 1.3.2 : icône et logo

| Fonction | Résumé |
|---|---|
| Icône | Exécutable, fenêtres, barre des tâches, installeur, raccourcis, fichiers `.titrocast`, onglet de la télécommande web (`titrocast/resources/TitroCast.ico`, 16 à 256 px) |
| Logo | Fenêtre *Aide > À propos*, couverture des documents PDF, en-tête de ce README (`titrocast/resources/logo.png`, texte clair : sur fond sombre) |
| Autotest | Ligne « Ressources » : l'exécutable compilé contient bien l'icône et le logo |

## Nouveautés 1.3.1 : autotest de performance fiable

| Fonction | Résumé |
|---|---|
| Mesure stable | 30 images mesurées après 5 images de chauffe (7 auparavant), ramasse-miettes suspendu pendant la mesure. Sur une même machine, le 1080p variait de 6,2 à 9,6 ms d'une passe à l'autre ; désormais de 4,5 à 5,4 ms |
| Mesure détaillée | Ligne « Performance » : médiane, temps sous lequel restent 90 % des images, détail FILL, KEY, NDI alpha, défauts de page par image (pages mémoire neuves fournies par le système) |

## Nouveautés 1.3.0 : nouveau nom, TitroCast

| Fonction | Résumé |
|---|---|
| Nom | Le logiciel s'appelle **TitroCast** : installeur (`TitroCast-Setup.exe`), pack (`TitroCast-Pack.zip`), documentation, code (paquet Python `titrocast`) |
| Projets | Extension `.titrocast` |

## Nouveautés 1.2.8 : démarrage exact des vidéos

| Fonction | Résumé |
|---|---|
| Image du point IN | La première image diffusée au PLAY est celle du point IN (auparavant, l'image suivante) |
| Préchargement | Les vidéos du prochain titre (PLAY, ou NEXT en mode PowerPoint) sont décodées jusqu'à leur point IN pendant la mise en attente : au PLAY, la vidéo part sans délai |
| Sorties jamais figées | Le premier décodage n'est plus attendu par l'antenne. MP4 H.264 1080p, IN à 8 s, PLAY immédiat : avant, sorties figées 3 x 84 ms, rien pendant 0,25 s, puis départ à IN + 3 images ; maintenant, sorties fluides et départ exact au IN |

## Nouveautés 1.2.7 : raccourcis dans l'ordre des boutons

| Fonction | Résumé |
|---|---|
| Raccourcis clavier | F1 à F7 dans l'ordre des boutons : PLAY F1, OUT F2, PAUSE F3, PREVIOUS F4, NEXT F5, FOLDER PREV. F6, FOLDER NEXT F7. Tout effacer : Maj+F2 |
| Stream Deck | Touche PAUSE en ambre comme dans la visu (plus vive avec la mention EN PAUSE) ; PREVIOUS abrégé en PREV. sur la touche |

## Nouveautés 1.2.6 : retours du protocole de test (suite)

| Fonction | Résumé |
|---|---|
| Barre d'insertion | Pendant le glisser-déposer d'une vignette du chutier, une barre orange montre où elle sera insérée, comme la trieuse de diapositives de PowerPoint |
| Boutons de transport | Dans cet ordre : PLAY, OUT, PAUSE, PREVIOUS (ex-RETURN), NEXT, FOLDER PREV., FOLDER NEXT. Même ordre sur le Stream Deck par défaut, la télécommande web et le menu Antenne. Les configurations existantes gardent leur disposition ; `/api/return` reste accepté |
| Vignette des médias | Une vidéo ou une séquence qui commence au noir (ou transparente) montre dans sa vignette la première image visible (recherche en arrière-plan sur 10 s après le point IN) |
| Stream Deck | Police réduite automatiquement quand un libellé est trop large pour la touche |

## Nouveautés 1.2.5 : retours du protocole de test

| Fonction | Résumé |
|---|---|
| Décompte du média | Visu des sorties, ligne **Média** : nom et temps restant (hh:mm:ss:ii) de la vidéo ou séquence à l'antenne jusqu'à son point OUT, ou jusqu'au bouclage. Figé en pause |
| Barre de lecture sur MP4 | Les images de la barre de lecture et de la lecture d'essai sont décodées en arrière-plan ; le décodage avance sans repartir de l'image clé quand c'est inutile. MP4 H.264 1080p, image clé toutes les 10 s : interface bloquée 0,6 à 3,4 s par position avant, moins de 10 ms après |
| Chutier | Glisser une vignette sur une autre lui donne sa place ; dans le vide, fin du dossier. Plus de vignette hors grille ni de dépôt refusé |
| Tracé avec Maj | Le carré ou le cercle suit le sens du tracé (vers la gauche ou vers le haut) |
| Séquences d'images | Jouées une fois puis dernière image tenue par défaut, comme les vidéos |
| Menu Paramètres | Aussi dans *Fichier > Paramètres* (Ctrl+,) : sorties, contrôle et comportement (mode PowerPoint, édition en direct) |

## Nouveautés 1.2.4 : stabilité

| Fonction | Résumé |
|---|---|
| Relance automatique des sorties | Chaque sortie (écrans, NDI, SDI) est surveillée chaque seconde. Une sortie en panne est fermée et relancée seule après 2, 4, 8 puis toutes les 10 s, sans toucher aux autres. La visu affiche **EN DÉFAUT**, la cause et le délai avant le nouvel essai ; le journal note une ligne par cause et le rétablissement |
| Écran débranché | La fenêtre de sortie se masque au débranchement et revient seule au rebranchement ; un écran absent au lancement est attendu au lieu de bloquer les autres sorties |
| Messages d'erreur | Chaque message dit quoi faire : sorties écran, NDI, DeckLink, Stream Deck, médias, import de tableaux |
| Endurance automatisée | Test de 4 000 images avec changements de titre et panne répétée d'une sortie : la sortie saine reçoit toutes les images, la mémoire reste stable |

## Nouveautés 1.2.3 : performance

| Fonction | Résumé |
|---|---|
| Préparation des sorties | FILL, KEY et alpha calculés sans copie, en entiers 32 bits, répartis sur plusieurs cœurs en 4K, et seulement pour les sorties actives. FILL + KEY + alpha, même machine (4 cœurs) : 11,8 vers 3,6 ms en 1080p, 58,5 vers 9,5 ms en 2160p |
| Indicateur de charge | Barre d'état : part de la période image utilisée (pic sur 1 s), vert, orange au-delà de 80 %, rouge si des images sont sautées. L'infobulle dit quoi faire |
| Démarrage plus léger | NDI (cyndilib), Stream Deck et Pillow chargés seulement à l'usage, comme la vidéo, DeckLink et Excel |
| Autotest | Ligne « Performance » : temps de rendu et de préparation des sorties en 1080p et 2160p (médiane, 90 % des images, détail par sortie), comparés au budget (8 ms et 20 ms) |
| Qualité du code | `ruff` et `vulture` bloquent la compilation en cas de remarque ; consignes dans `CLAUDE.md` |

## Nouveautés 1.2.2

| Fonction | Résumé |
|---|---|
| Lecture des vidéos et séquences | Propriétés > **Lecture** : barre de lecture avec repère hh:mm:ss:ii, Lecture d'essai ; section repliée **Découpe IN / OUT** (Marquer IN / Marquer OUT, Aller à IN / OUT, saisie des points). **Fin de lecture** : tenir la dernière image (défaut des nouvelles vidéos), boucle IN vers OUT, disparition de l'élément, ou sortie automatique du titre. Les anciens projets gardent leur réglage de boucle |
| NDI et pare-feu | L'installeur ajoute la règle de pare-feu Windows « TitroCast » (entrant, tous profils) : sans elle, les récepteurs NDI voient la source mais ne reçoivent pas d'image. Retirée à la désinstallation |

## Nouveauté 1.2.1 : verrou du titrage à l'antenne

À chaque passage à l'antenne (IN : PLAY / F1, NEXT ou PREVIOUS en mode PowerPoint, Stream Deck, API HTTP, télécommande web, chutier), la zone de modification du titrage est **verrouillée et grisée** : fenêtre de création, barre d'outils, panneau Propriétés, menu Édition. Le **bouton cadenas** au-dessus de la fenêtre de création (ou Ctrl+L) déverrouille volontairement ; le verrou se réactive au passage IN suivant et se relâche quand plus rien n'est à l'antenne. Le chutier, la Saisie live, la télécommande web et l'API restent actifs. Les verrouillages manuels sont notés dans le journal (catégorie VERROU).

## Nouveautés 1.2

| Fonction | Résumé |
|---|---|
| Minuteurs | Élément **Minuteur** : compte à rebours, chronomètre, horloge. 4 canaux (A à D) partagés entre titres, couleurs d'alerte et de fin, dépassement négatif, départ automatique au PLAY. F9 / Maj+F9, touches Stream Deck, télécommande web, `/api/timer` |
| QR code | Élément **QR code** (segno, correction M), contenu modifiable en direct comme un texte |
| Mires | *Sorties > Mire de contrôle* : barres EBU 100/0/75/0, rampe de KEY 0 à 100 % par pas de 10 %, grille et zones de sécurité, blanc 100 %. Remplacent le programme sur toutes les sorties |
| Preview (PVW) | Titre en attente sur un écran, un flux NDI `<nom> PVW` ou une sortie SDI DeckLink libre |
| Import CSV / Excel | Clic droit sur les dossiers : un titre par ligne à partir d'un gabarit (colonnes associées aux noms d'éléments), resynchronisation du dossier avec le fichier |
| Formulaire web | La télécommande web affiche les champs du titre à l'antenne ou en attente, les minuteurs et les mires |
| Secours et journal | Copie de secours toutes les 60 s et reprise après plantage ; journal d'exploitation quotidien (PLAY, OUT, textes, minuteurs, mires, erreurs de sortie) dans *Aide > Ouvrir le dossier des journaux* |

## Installation

### Windows : installeur (recommandé)
Télécharger et exécuter **[TitroCast-Setup.exe](https://github.com/herve-obe/synthe_generator/releases/latest/download/TitroCast-Setup.exe)** (Windows 10/11 64 bits). Aucun Python à installer ; NDI et `hidapi.dll` (Stream Deck) sont inclus. Pour la sortie SDI : installer le pilote Blackmagic Desktop Video de la carte DeckLink.
Tout en un : **[TitroCast-Pack.zip](https://github.com/herve-obe/synthe_generator/releases/latest/download/TitroCast-Pack.zip)** contient l'installeur et la documentation de la dernière version (mode d'emploi, protocole de test remplissable, suggestions), régénérés à chaque version.
L'exécutable n'est pas signé : si Windows SmartScreen bloque, cliquer « Informations complémentaires » puis « Exécuter quand même ».

### Windows : depuis les sources
1. Installer Python 3.10 à 3.13 depuis python.org (cocher **Add python.exe to PATH**).
2. Double-cliquer `install_windows.bat`.
3. Lancer avec `lancer_windows.bat`.
4. (Optionnel) `build_exe_windows.bat` crée un exécutable autonome dans `dist\TitroCast\`.

### macOS / Linux
```bash
./install_linux_macos.sh
```
```bash
.venv/bin/python main.py
```

### Stream Deck en USB direct
- **Fermer le logiciel Elgato Stream Deck** (il garde l'accès exclusif au périphérique).
- Windows : `hidapi.dll` est fourni par l'installeur. Depuis les sources, la bibliothèque `streamdeck` a besoin de `hidapi.dll` (publiée par le projet libusb/hidapi sur GitHub), à placer à côté de `python.exe` ou dans le PATH. Linux : paquet `libhidapi-libusb0`. Voir la doc : https://python-elgato-streamdeck.readthedocs.io/
- Disposition par défaut (MK.2) : ligne 1 PLAY, OUT, PAUSE, PREVIOUS, NEXT ; ligne 2 dossiers du chutier ; ligne 3 titres du dossier en cours (un appui = à l'antenne). Modifiable par modèle dans *Fichier > Paramètres > Contrôle* ; nom d'un titre sur sa touche dans *Propriétés > Titre*.

Si vous préférez garder le logiciel Elgato ou Bitfocus Companion, utilisez l'API HTTP (ci-dessous).

## Utilisation

1. **Chutier** (gauche) : créer des dossiers (ex. « Intervenants », « Habillage ») et des titres (`+ Bandeau` = gabarit bas d'écran prêt à l'emploi).
2. **Fenêtre de création** (centre) : dessiner, importer, régler dans **Propriétés** (droite : Élément / Titre / Calques). Le **nom** d'un élément texte (ex. `NOM`, `FONCTION`) sert de champ pour la saisie live et l'API.
3. Onglet **Titre** : transitions d'entrée/sortie (cut, fondu, glissés) en images, sortie automatique après N secondes.
4. **Antenne** : cliquer un titre le met en attente (NEXT, vert), **PLAY** l'envoie à l'antenne (PGM, rouge).

| Commande | Effet | Clavier |
|---|---|---|
| PLAY | Envoie le titre en attente à l'antenne ; après PAUSE, reprend | F1 |
| OUT | Sortie du titre (transition de sortie) ; Maj : tout effacer | F2 / Maj+F2 |
| PAUSE | Fige vidéos, séquences et sortie auto (bascule) | F3 |
| PREVIOUS | Titre précédent du dossier | F4 / Page préc. |
| NEXT | Titre suivant du dossier | F5 / Page suiv. |
| FOLDER PREV. | Dossier précédent (son 1er titre passe en attente) | F6 |
| FOLDER NEXT | Dossier suivant (son 1er titre passe en attente) | F7 |
| Minuteur A | Départ / pause ; Maj : remise à zéro | F9 / Maj+F9 |

Les touches Page préc./Page suiv. permettent d'utiliser une télécommande de présentation.

**Mode PowerPoint** (par défaut, réglable dans *Comportement*) : quand un titre est à l'antenne, NEXT / PREVIOUS envoient directement le titre suivant / précédent. Désactivé, ils ne font que changer le titre en attente.

**Édition en direct** (par défaut) : modifier le titre à l'antenne dans la fenêtre de création modifie la sortie immédiatement (bandeau rouge « À L'ANTENNE » sur le canevas). Désactivée, le titre est figé au moment du PLAY ; la saisie live agit toujours sur l'antenne.

## Sorties

Réglages : *Fichier > Paramètres* ou *Sorties > Paramètres* (Ctrl+,) : sorties, contrôle et comportement.

- **Format** : 1920x1080, 1280x720, 3840x2160, 1080x1920 (vertical), 720x576... ; 23,976 à 60 i/s.
- **Écrans FILL / KEY** : chaque sortie occupe un écran entier (sortie GPU vers convertisseur HDMI/SDI, puis entrées fill et key du mélangeur). Régler ces écrans à la résolution et à la cadence du projet.
- **SDI DeckLink** : mode *keyer externe* (une sortie, la carte sort FILL et KEY sur deux connecteurs, synchrones) ou *deux sorties* (FILL et KEY sur deux sorties DeckLink, synchrones seulement si elles partagent la même référence). Accès par l'API COM du pilote Desktop Video (comtypes), lecture planifiée cadencée par la carte. Modes 576i50, 720p, 1080i/p, 2160p selon le format du projet. Test sans carte : `TITROCAST_DECKLINK_SIMULATION=1`.
- **NDI** : `<nom>` (BGRA avec alpha non prémultiplié), `<nom> FILL`, `<nom> KEY`, et `<nom> PVW` (preview) si activé.
- **Preview (PVW)** : titre en attente composé sur noir, vers un écran, un flux NDI ou une sortie DeckLink libre (onglet *Preview (PVW)*).
- **Mires** : *Sorties > Mire de contrôle*, ou `/api/pattern?name=bars|key_ramp|grid|white|off`.
- **Fill shaped / unshaped** : le réglage du keyer du mélangeur doit correspondre (shaped = prémultiplié ; unshaped = linear / non prémultiplié). KEY : blanc = opaque, noir = transparent.

## API HTTP (Companion, Stream Deck via requête HTTP, tablette)

Port par défaut 8765 (désactivable, limitable à la machine locale). Ouvrir `http://<ip>:8765/` dans un navigateur donne une **télécommande web**.

```text
GET|POST /api/play | /api/out | /api/pause | /api/previous | /api/next | /api/folder_previous | /api/folder_next
         (/api/return, ancien nom de /api/previous, reste accepté)
GET      /api/status                         état JSON (antenne, suivant, dossiers, titres, pause)
GET|POST /api/text?name=NOM&value=Jean%20DUPONT   texte live (target=cue pour le titre suivant)
GET|POST /api/cue?folder=0&title=2           mise en attente (index à partir de 0)
GET|POST /api/take?id=<identifiant>          ce titre à l'antenne, rien s'il y est déjà
                                             (identifiants : champ titles de /api/status)
GET      /api/fields?target=program|cue      champs modifiables (textes, QR codes) du titre
GET|POST /api/timer?ch=A&action=toggle       minuteur : start, pause, toggle, reset, restart,
                                             add&value=60, duration&value=300
GET|POST /api/pattern?name=bars              mire : bars, key_ramp, grid, white, off
```

Bitfocus Companion : module « Generic HTTP », action GET vers `http://<ip>:8765/api/next`, etc.
L'API n'a pas d'authentification : à n'utiliser que sur un réseau de régie maîtrisé.

## Fichiers projet

`.titrocast` = JSON lisible. Les chemins des médias sont enregistrés en absolu **et** en relatif au projet : on peut déplacer le dossier projet + médias sur une autre machine.

## Limites connues (à valider sur site)

- **Synchronisation key/fill par écrans** : les deux fenêtres sont rafraîchies au même moment mais rien ne garantit le verrouillage de phase entre deux sorties GPU, ni avec la référence (genlock / black burst) de la régie. Pour un key/fill SDI synchronisé à l'image près, utiliser la sortie SDI DeckLink (mode keyer externe).
- **Sortie SDI DeckLink** (programme et PVW) : développée sans carte (logique validée sur cartes simulées, autotest Windows sans pilote). À valider sur la carte réelle avec le protocole de test, section 12.
- **Fonctions 1.2** : validées par tests automatisés et scénario d'interface sous Linux ; lecture des QR codes par téléphone, niveaux des mires au moniteur de forme d'onde et touches de minuteur sur Stream Deck réel à confirmer (protocole, section 13).
- **Minuteurs** : horloge interne du PC, pas de synchronisation sur un timecode externe.
- **Performances mesurées** (conteneur Linux sans GPU, 1080p25, titre + MOV ProRes 4444 + séquence TGA, 2 écrans + 3 flux NDI) : médiane 19,7 ms, 95e centile 36,2 ms par image pour un budget de 40 ms. À 50 / 60 i/s (budget 20 / 16,7 ms), tester sur la machine cible avant exploitation.
- Le son des vidéos n'est pas lu (générateur de caractères).
- Testé sous Linux (tests automatisés + scénario interface). Non testé ici sous Windows / macOS, ni avec un Stream Deck physique (testé avec le périphérique factice de la bibliothèque).

## Développement

```bash
pip install -r requirements-dev.txt
```
```bash
python -m pytest
```

Avant chaque commit, ces deux contrôles doivent passer sans remarque (la CI les rejoue) :
```bash
ruff check .
```
```bash
vulture
```

Architecture :
```text
titrocast/model.py        projet > dossiers > titres > éléments (JSON)
titrocast/media.py        ingest PNG/TGA, séquences, MOV alpha (PyAV), cache
titrocast/renderer.py     moteur de rendu unique (éditeur, vignettes, antenne)
titrocast/frames.py       extraction KEY / FILL (shaped / unshaped / alpha), sans copie, multi-cœur, images recyclées
titrocast/playout.py      antenne : PLAY/OUT/PAUSE/PREVIOUS/NEXT/FOLDER PREV./FOLDER NEXT, transitions, PVW, mires
titrocast/timers.py       canaux de minuteur A à D
titrocast/patterns.py     mires de contrôle
titrocast/datasource.py   import CSV / Excel, resynchronisation
titrocast/autosave.py     sauvegarde de secours, reprise après plantage
titrocast/journal.py      journal d'exploitation et journal technique
titrocast/outputs/        sorties écran plein écran, SDI DeckLink, NDI
titrocast/control/        API HTTP + télécommande web, Stream Deck USB
titrocast/ui/             chutier, fenêtre de création, propriétés, visu sorties, saisie live
titrocast/resources/      icône (.ico, 16 à 256 px) et logo, livrés avec l'exécutable
```
