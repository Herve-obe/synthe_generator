# Consignes de développement TitroCast

TitroCast est destiné à être vendu : chaque modification doit le garder léger, stable,
optimal et facile à utiliser.

## Charte produit (filtre de toute nouvelle fonction)
1. Léger : un module lourd (NDI, vidéo, DeckLink, Excel) se charge seulement à l'usage.
2. Stable : une sortie en panne ne bloque ni les autres sorties ni l'interface ; en surcharge,
   répéter la dernière image, ne jamais figer.
3. Optimal : ne calculer que ce que les sorties actives demandent.
   Budget de préparation des sorties : < 8 ms par image en 1080p25, < 20 ms en 2160p25.
4. Facile : réglages experts repliés, chaque message d'erreur dit quoi faire.
Une fonction qui ne passe pas ces 4 filtres devient une option ou attend.

## Règle du code (obligatoire)
- Code court, optimal, stable, propre et professionnel à 100 %.
- Pas de patch ni de contournement : corriger la cause, réécrire proprement si besoin.
- Aucune ligne inutile ni morte : pas d'import, variable, paramètre, fonction ou constante
  non utilisés, pas de code commenté, pas de doublon.
- Relire tout le code modifié ET le code voisin touché avant chaque commit.
- Avant chaque commit, les trois commandes doivent passer sans aucune remarque :
  `ruff check .` (analyse statique, configuration dans pyproject.toml),
  `vulture` (code mort ; seuls les faux positifs justifiés vont dans vulture_whitelist.py),
  `QT_QPA_PLATFORM=offscreen python -m pytest -q`.
  La CI les rejoue et bloque la publication en cas d'échec.
- Toute fonction nouvelle a ses tests.

## Versions et documentation
- Numéro de version : titrocast/__init__.py. Chaque version régénère les PDF
  (`python docs/build_docs.py`) : la CI refuse de publier des PDF d'une autre version.
- Mettre à jour le mode d'emploi, le protocole de test et le README avec chaque fonction.
- Langue : français, sans émoji, sans tiret cadratin ni double tiret.
