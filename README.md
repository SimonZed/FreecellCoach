# FreeCell Coach

> **Version 1.1.0** — Logiciel d'entraînement au FreeCell : donnes vérifiées,
> plan de jeu, explications, indices progressifs et suivi de progression.
> Voir le [CHANGELOG](CHANGELOG.md).

FreeCell Coach est une application **locale** : un serveur Flask embarqué,
une fenêtre native (ou le navigateur en mode développeur), une interface
HTML/CSS/JS sans framework lourd, une base SQLite et un solveur capable de
vérifier les donnes avant de les proposer. L'interface est en français ; les
textes sont centralisés pour une traduction future.

![Aperçu de FreeCell Coach](docs/screenshot.png)

---

## Démarrage rapide

### Version installée (recommandée, sans Python)

1. Copiez le dossier complet `FreeCellCoach` où vous voulez (par exemple
   `C:\Program Files\FreeCellCoach` ou un dossier de votre profil).
2. Double-cliquez sur **`FreeCellCoach.exe`**.
3. La fenêtre **FreeCell Coach** s'ouvre. Le serveur local démarre
   automatiquement sur un port libre, uniquement sur `127.0.0.1`.

Aucun Python n'est nécessaire pour cette version. La base utilisateur et les
journaux sont créés dans **`%APPDATA%\FreeCellCoach`** au premier lancement ;
la base seed fournie y est copiée automatiquement. Pour désinstaller, supprimez
le dossier de l'application et, si vous le souhaitez, ce dossier de données.

Windows 10/11 fournit normalement **Microsoft Edge WebView2**. S'il est absent,
FreeCell Coach affiche un message avec le lien de téléchargement Microsoft,
puis s'ouvre dans votre navigateur par défaut ; une petite fenêtre de contrôle
permet de rouvrir l'onglet ou de quitter proprement. L'application ne démarre
qu'une seule instance : relancer l'exécutable remet la fenêtre existante au
premier plan.

### Version développeur (avec Python)

Prérequis : **Python 3.11+** (testé avec Python 3.14), `pip`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # Windows
# ou : source .venv/bin/activate    # Linux / macOS
pip install -r requirements.txt

python desktop.py                   # fenêtre native (mode par défaut)
python app.py                       # mode navigateur : http://127.0.0.1:5000
```

Le mode bureau (`python desktop.py`) utilise lui aussi
`%APPDATA%\FreeCellCoach`. Le mode navigateur historique (`python app.py`)
continue d'utiliser `data/` dans le projet : la base de travail
`data/freecell.db` y est créée automatiquement depuis la seed.

Au premier lancement, le réservoir de donnes se remplit en arrière-plan. Une
base pré-remplie (`data/seed/freecell_seed.db`, copiée en base de travail)
est fournie pour que la première donne soit disponible immédiatement :
85 donnes vérifiées, réparties en
18 / 21 / 21 / 18 / 7 selon les niveaux 1 à 5 après reclassement. Le
travailleur continue ensuite vers l'objectif de 50 donnes par niveau, avec
un throttle d'une seconde entre deux générations pour ne pas monopoliser le
processeur. Les tentatives de génération et les rejets de donnes sont
journalisés dans le journal du mode utilisé (`data/freecell_coach.log` en
mode navigateur, `%APPDATA%\FreeCellCoach\freecell_coach.log` en mode bureau).

### Construire l'exécutable Windows

Le fichier **`FreeCellCoach.spec`** est versionné dans le dépôt ; il produit
une distribution **onedir** avec l'icône, les ressources, le solveur C et la
base seed. Le script `build.ps1` installe les dépendances de construction,
lance les tests, puis appelle PyInstaller :

```powershell
.\build.ps1
# variantes : .\build.ps1 -SkipTests   ou   .\build.ps1 -NoInstall
```

Résultat : **`dist\FreeCellCoach\FreeCellCoach.exe`**. Distribuez le dossier
`dist\FreeCellCoach` en entier, pas seulement le `.exe`.

---

## Le solveur, honnêtement

Le cahier des charges recommande **fc-solve** (Freecell Solver, C, licence
MIT/Expat) comme solveur de secours. FreeCell Coach l'utilise comme moteur
principal lorsque le binaire est disponible, car il est beaucoup plus rapide
et sait **prouver l'insolubilité**. Le binaire Windows 64 bits est fourni
dans `vendor/fc-solve/` avec sa licence (`vendor/fc-solve/COPYING`).

Sur Linux ou macOS, installez-le dans le `PATH` :

```bash
sudo apt install freecell-solver-bin     # Debian / Ubuntu
# ou
brew install freecell-solver             # macOS (Homebrew)
```

Sinon, définissez `FC_SOLVE_PATH=/chemin/vers/fc-solve` dans `.env`.
Le solveur Python (`solver/solver.py`) reste un **repli portable** : il
fonctionne sans dépendance C, mais il est moins puissant sur les donnes
difficiles. L'application le signale dans les journaux.

### Binaire fourni — version, source et empreintes

Le binaire Windows x64 fourni est **Freecell Solver 6.6.0**. Sa source
officielle est <https://fc-solve.shlomifish.org/> (archive
`freecell-solver-6.6.0-win64.msi` sur le projet SourceForge `fc-solve`).
Les empreintes SHA-256 sont :

| Fichier | SHA-256 |
|---|---|
| `vendor/fc-solve/fc-solve.exe` | `B96BF234F1D86FDAF22C9D5164F225BFE89F7E142C0D4B58608C94BBD2618205` |
| `vendor/fc-solve/libfreecell-solver.dll` | `DD7C159531577A0446AAE2301FA5EA560332E2A5EB8E43DEF356D9B9D33BC932` |

Vérification : `Get-FileHash .\vendor\fc-solve\fc-solve.exe -Algorithm SHA256`.
La licence MIT/Expat complète est dans `vendor/fc-solve/COPYING` ; les
détails de provenance sont aussi dans `vendor/fc-solve/README.md`.

> **Note importante** : le solveur renvoie *une* solution valide, pas
> nécessairement la plus courte. Il n'existe pas une « meilleure stratégie »
> unique au FreeCell. La valeur pédagogique vient du module d'analyse par
> règles (`coach/`), pas du solveur seul.

---

## Ce que fait l'application

- **Application de bureau** : fenêtre native 1280×800 (minimum 1024×700),
  serveur local sur port libre, une seule instance, arrêt propre du serveur
  et du travailleur à la fermeture. Repli navigateur si WebView2 manque.
- **Donnes vérifiées** : aucune donne n'est proposée sans une solution
  rejouée par le moteur. La donne Microsoft n° 11982, insoluble, est refusée.
- **Générateur Microsoft** compatible (n° 1 à 1 000 000) et générateur
  aléatoire à graine 64 bits reproductible.
- **Réservoir** SQLite pré-généré : l'utilisateur ne subit pas le temps du
  solveur. Un travailleur de fond maintient un objectif de 50 donnes par
  niveau (configurable).
- **Difficulté** calculée à partir du nombre minimal de cellules libres, de
  l'effort du solveur, de la profondeur des As/2 et de la longueur de la
  solution.
- **Coach** : plan de jeu en 3 à 6 points, analyse structurée, indices léger /
  moyen / complet, explication de chaque coup de la solution.
- **Point de non-retour** : vérification asynchrone après chaque coup. Si
  fc-solve prouve l'insolubilité, une alerte propose de revenir au dernier
  coup sûr. Un délai dépassé n'est jamais présenté comme une preuve : il
  donne seulement une « Analyse incertaine » discrète. Une position importée
  incertaine peut être jouée, mais l'alerte reste désactivée tant qu'elle
  n'est pas prouvée insoluble.
- **Mode sans filet** : aucune alerte en cours de partie.
- **Apprentissage** : 9 leçons progressives avec quiz, positions commentées et
  donne d'application, déblocage séquentiel.
- **Progression** : victoires par niveau, temps moyen, indices, erreurs
  fréquentes, niveau suggéré (montée après 5 victoires sur 6 sans indice
  complet, descente après 3 abandons consécutifs).
- **Annuler / rétablir illimités**, recommencer, démonstration de la solution
  pas à pas, glisser-déposer et clic-clic, raccourcis clavier.
- **Variantes 4, 3, 2, 1 ou 0 cellule** : le réservoir filtre les donnes dont
  le minimum de cellules est compatible ; l'interface et le solveur changent
  de capacité en conséquence.
- **Import de position** : collez un `state_text` ou un `position_code`,
  vérification de solvabilité, puis partie libre. Le bouton « Copier la
  position » de l'onglet Analyse facilite le partage.
- **Thèmes clair/sombre**, animations désactivables, vitesse de démonstration.

---

## Utilisation

Voir le **[manuel d'utilisation](MANUEL.md)** pour le détail de l'interface,
des raccourcis et des modes d'aide.

Raccourcis principaux :

| Raccourci | Action |
|---|---|
| `Ctrl+Z` | Annuler |
| `Ctrl+Y` / `Ctrl+Shift+Z` | Rétablir |
| `H` | Indice (niveau par défaut) |
| `N` | Nouvelle donne |
| `Échap` | Fermer / désélectionner |
| `←` / `→` | Coup précédent / suivant en démonstration |

---

## Architecture

```text
.
├── desktop.py              # mode bureau : Flask en thread + pywebview
├── app.py                  # Flask : pages et API JSON (mode navigateur)
├── config.py               # paramètres, .env, journalisation
├── FreeCellCoach.spec      # recette PyInstaller onedir
├── build.ps1               # tests + construction de l'exécutable
├── assets/                 # icône .ico de l'application
├── game_service.py         # sessions, coups, coach, vérification asynchrone
├── engine/
│   ├── cards.py             # cartes, couleurs, notation
│   ├── state.py             # état immuable + hash canonique
│   ├── rules.py             # coups légaux, supermove, auto-play, décomposition
│   └── deals.py             # générateur Microsoft et aléatoire
├── solver/
│   ├── solver.py            # solveur Python (DFS ordonné + best-first)
│   ├── fcsolve.py           # adaptateur fc-solve, parsing et rejeu
│   ├── heuristics.py        # évaluations et ordonnancement
│   └── difficulty.py        # score et niveaux 1–5
├── coach/
│   ├── analyzer.py          # rapport de position
│   ├── plan.py              # plan global
│   ├── explainer.py         # étiquettes et explications
│   ├── mistakes.py          # erreurs et point de non-retour
│   ├── summary.py           # bilan de fin de partie
│   ├── lessons.py           # parcours et progression
│   ├── narration.py         # narration OpenRouter optionnelle
│   └── texts_fr.py          # tous les textes affichés
├── workers/deal_pool.py     # réservoir et travailleur de fond
├── db/
│   ├── schema.sql            # schéma baseline (user_version = 1)
│   ├── migrator.py           # migrations, sauvegardes, contrôle de version
│   ├── migrations/            # futures migrations 002_..., 003_...
│   └── repository.py
├── lessons/                 # 9 leçons JSON
├── static/                  # CSS, JS, cartes SVG/PNG et crédits
├── templates/
├── tests/                   # tests pytest
├── vendor/fc-solve/         # binaire Windows + licence MIT/Expat
├── data/seed/freecell_seed.db # base de départ suivie, lecture seule
└── data/freecell.db           # base de travail locale, ignorée par Git
```

### Structure du dépôt

```text
assets/       icône de l'application
coach/        analyse, plan, explications, erreurs, leçons
data/         seed suivie, calibration ; base de travail ignorée
db/           schéma, migrateur, migrations et accès SQLite
docs/         captures, benchmarks et manuel illustré
engine/       cartes, état, règles et générateur de donnes
lessons/      neuf leçons JSON
solver/       solveur Python, adaptateur fc-solve et difficulté
static/       CSS, JS, cartes et ressources web
templates/    pages HTML Flask
tests/        suite pytest
tools/        import, calibration, benchmarks et reclassement
vendor/       binaire fc-solve et licences
workers/      réservoir et travailleur de fond
```

### Le hash canonique

`State.canonical_key()` trie les colonnes et les cellules libres. Deux
positions identiques à une permutation près partagent donc la même clé, ce
qui réduit fortement l'espace de recherche et permet au solveur de fusionner
les symétries.

### Supermove

Capacité : `(1 + cellules vides) × 2^(colonnes vides)`. Si la destination est
une colonne vide, elle ne compte pas dans les colonnes vides disponibles. Un
supermove peut être décomposé en coups unitaires réels pour l'animation, avec
parking temporaire ; si les ressources ne le permettent pas, l'animation le
montre en bloc.

### Auto-play sécuritaire

Les As et les 2 montent toujours. Pour un rang R ≥ 3, la montée est
automatique seulement si les deux cartes de rang R‑1 de couleur opposée sont
déjà en fondation.

---

## Calcul de la difficulté

Le module `solver/difficulty.py` détermine d'abord :

1. le **minimum de cellules libres** avec lequel la donne reste soluble :
   on teste 1, 2 puis 3 cellules ; la variante 0 n'est testée que si la
   variante 1 est soluble (une donne soluble avec 0 cellule l'est aussi
   avec 1) ; si aucune variante 1–3 ne passe, on retient 4 ;
2. l'effort du solveur sur la variante standard à 4 cellules ;
3. la profondeur des cartes basses via `coach/analyzer.py` ;
4. la longueur de la solution trouvée.

### Formule exacte du score

```text
base    = 0   si min_freecells ∈ {0, 1}
          25  si min_freecells = 2
          50  si min_freecells = 3
          76  si min_freecells = 4

effort  = min(18, log10(max(1, expanded)) × 3.5)
percentile = (L + E/2) / N
buried  = min(12, 12 × percentile)
length  = min(8, max(0, (solution_length - 100) / 15))

score   = min(100, base + effort + buried + length)
```

- `expanded` : nombre d'états développés par le solveur à 4 cellules
  (`SolveStats.expanded`).
- `buried_score` : somme, pour chaque As et chaque 2 hors fondation, du
  nombre de cartes posées au-dessus de lui. Une carte en cellule libre a une
  profondeur de 0.
- `percentile` : rang percentile empirique du `buried_score` brut dans la
  distribution de référence des 1 000 donnes Microsoft
  (`data/calibration_1000.json`). `L` est le nombre de valeurs de référence
  **strictement inférieures**, `E` le nombre de valeurs **égales** et `N` la
  taille de la référence (1 000). Les égalités partagent donc le même rang.
  Le fichier est lu une seule fois par processus ; s'il manque, le code
  retombe sur l'ancienne échelle linéaire `raw / 30`, plafonnée à 1.
- `solution_length` : nombre de coups de la solution de référence.
- Le score brut peut atteindre 114 ; il est **borné à 100**. Chaque terme est
  lui-même plafonné, ce qui évite qu'un seul critère explose.

La normalisation par percentile remplace l'ancien `min(12, buried_score ×
1,2)`, qui était presque toujours saturé à 12. `buried` discrimine désormais
les donnes de même `min_freecells` : son écart-type passe de 0,04 à 3,46,
avec une moyenne de 6,00. À l'intérieur des paliers 1 à 3 cellules, son
écart-type reste compris entre 3,3 et 3,6.

### Normalisation et poids relatif

| Composante | Plage de calcul | Plafond | Moyenne observée | Écart-type observé |
|---|---:|---:|---:|---:|
| `base` (cellules) | 0–76 | 76 | 26,62 | 17,44 |
| `effort` (états) | 0–∞ → 18 | 18 | 10,05 | 2,63 |
| `buried` (percentile) | 0–12 | 12 | 6,00 | 3,46 |
| `length` (coups) | 0–8 | 8 | 1,00 | 0,81 |

Le percentile brut a lui-même une moyenne de 0,500 et un écart-type de 0,288.
Le score global, borné à 100, a une moyenne de **43,66** et un écart-type de
**19,22** sur ces 1 000 donnes.

Poids nominal : `base` varie sur **76 points**, `effort` sur **18 points**,
soit un rapport maximal d'environ **4,2:1** en faveur du nombre minimal de
cellules. Sur l'échantillon, le rapport des écarts-types est encore plus
marqué (17,44 contre 2,63, soit environ 6,6:1). **Le minimum de cellules
reste donc la composante dominante** ; aucun avertissement inverse n'est
nécessaire.

Corrélations sur les 1 000 donnes Microsoft (`data/calibration_1000.json`,
n = 1000) :

| Mesure | Valeur |
|---|---:|
| Pearson score ↔ `min_freecells` | **0,9649** |
| Spearman score ↔ `min_freecells` | 0,8956 |
| R² régression score ~ `min_freecells` | **0,9311** |
| Pearson score ↔ `log10(expanded)` | 0,3374 |
| R² régression score ~ `log10(expanded)` | 0,1138 |

Corrélations avec les composantes du score : `base` 0,968 ; `buried` 0,369 ;
`effort` 0,338 ; `length` 0,257. `buried` apporte donc un signal supérieur à
l'effort du solveur, sans remettre en cause la primauté de `base`.

Le Spearman est plus bas que le Pearson parce que `min_freecells` est une
variable discrète à cinq valeurs et que les scores restent structurés en
bandes. Le minimum de cellules demeure le facteur principal.

| `min_freecells` | Nombre de donnes | Score moyen | Écart-type |
|---:|---:|---:|---:|
| 0 | 2 | 20,88 | 4,51 |
| 1 | 193 | 15,13 | 4,93 |
| 2 | 563 | 41,99 | 4,91 |
| 3 | 225 | 68,56 | 4,65 |
| 4 | 17 | 96,06 | 3,54 |

Deux remarques honnêtes :

- `buried` n'est plus saturé, mais il reste **secondaire** face à `base` :
  il sert surtout à départager des donnes d'un même palier de cellules ;
- le terme `length` ne s'active qu'au-delà de 100 coups et reste donc
  marginal sur la majorité des donnes.

### Seuils calibrés

Calibration complète sur les **1 000 donnes Microsoft** (score strictement
inférieur) :

| Niveau | Score |
|---|---:|
| 1 — Débutant | `< 32,3616` |
| 2 — Intermédiaire | `< 41,3956` |
| 3 — Confirmé | `< 48,0506` |
| 4 — Avancé | `< 70,3259` |
| 5 — Expert | `≥ 70,3259` |

Chaque seuil est le **mi-point exact** entre les deux scores encadrant les
rangs cumulés 200, 450, 700 et 900. Les valeurs sont conservées avec quatre
décimales : arrondir à deux décimales déplacerait les donnes situées à moins
de 0,005 d'un seuil et casserait la répartition cible.

Répartition obtenue : **200 / 250 / 250 / 200 / 100** donnes, soit exactement
**20 / 25 / 25 / 20 / 10 %**. Les données détaillées sont dans
`data/calibration_1000.json`, y compris les scores/composantes par donne et
les anciennes valeurs sous `score_v1` / `level_v1`.

Le minimum de cellules reste le facteur dominant, mais le score composite
peut promouvoir une donne à 3 cellules très exigeante en Expert. Les niveaux
4 et 5 restent plus rares dans le réservoir courant : le travailleur de fond
continue à les générer. La base fournie contient 85 donnes reclassées :
**18 / 21 / 21 / 18 / 7** (débutant à expert).

Pour recalculer les seuils et reclasser la base :

```bash
python tools/calibrate_difficulty.py --count 1000 --start 1 --jobs 3 \
  --output data/calibration_1000.json
python tools/relevel_deals.py --db data/freecell.db
```

`relevel_deals.py` ne relance pas le solveur : il relit les features brutes
déjà stockées (`min_freecells`, `solver_expanded`, `buried_score`,
`solution_length`) et recalcule `difficulty_score`, les composantes et le
niveau avec la formule courante.

---

## Import d'une position

L'onglet **Importer** de la fenêtre de nouvelle donne accepte un `state_text`
(JSON) ou un `position_code`. La position doit contenir les 52 cartes
(plateau + fondations). Le solveur vérifie qu'elle est soluble avant de
créer la partie. Une position **prouvée insoluble** est toujours refusée.
Si le solveur dépasse son délai, l'interface propose le bouton
**« Jouer quand même (solvabilité incertaine) »** : la partie démarre alors
avec le statut `unknown_timeout`, et l'alerte « point de non-retour » reste
désactivée tant que la position n'a pas été prouvée insoluble. Une
confirmation est requise via `allow_uncertain=1` dans l'API.

```bash
curl -X POST http://127.0.0.1:5000/api/game/import \
  -H "Content-Type: application/json" \
  -d '{"state_text":"...","auto_play":1,"no_net":0}'
```

Le bouton **Copier la position** de l'onglet Analyse appelle
`/api/position/export` et copie le `state_text` dans le presse-papiers.

## Latence du coach

Mesure du 29 octobre 2026 sur 50 positions **déviées** (aucune dans le cache
de solution initiale) :

| Appel | p50 | p95 | max | < 2 s |
|---|---:|---:|---:|---:|
| `POST /api/hint` | 443 ms | 1 291 ms | 1 711 ms | **100 %** |
| `POST /api/check` | 456 ms | 1 307 ms | 1 813 ms | **100 %** |

Les 50 appels de chaque endpoint sont sous la cible de 2 secondes. Les
latences sont journalisées dans `data/freecell_coach.log` avec le champ
`cache=hit/miss` ; le détail est dans
`docs/benchmarks/latency_benchmark.json`. Le benchmark est rejouable avec :

```bash
python tools/benchmark_latency.py --positions 50
```

## Réservoir de donnes

```bash
# Pré-remplir 5 donnes par niveau dans la base par défaut
python -m workers.deal_pool --target 5 --max-seconds 1800

# Niveaux choisis, base explicite
python -m workers.deal_pool --target 10 --levels 1,2,3 --db data/freecell.db
```

En fonctionnement normal, `app.py` démarre `DealPool` en thread daemon : il
complète le réservoir sans bloquer les requêtes. `GET /api/pool` expose l'état
du réservoir.

---

## Migrations SQLite

Le schéma est versionné par `PRAGMA user_version`. La version de base est
**1** (`db/schema.sql`). Le migrateur `db/migrator.py` est exécuté par
`Database.init_schema()` au démarrage de l'application.

- Les migrations futures vont dans `db/migrations/` et sont nommées
  `002_description.sql`, `003_description.sql`, etc.
- Chaque fichier est appliqué dans **sa propre transaction**, avec la mise à
  jour de `PRAGMA user_version` dans la même transaction.
- Un fichier de migration ne doit pas contenir `BEGIN` ni `COMMIT`.
- Avant la première migration d'une série, la base est sauvegardée dans
  `%APPDATA%\FreeCellCoach\freecell.db.bak-AAAAMMJJ-HHMMSS` (3 sauvegardes
  conservées).
- Si `user_version` est supérieure à la version connue de l'application, le
  démarrage est refusé **sans aucune écriture**, avec un message explicite.
- Au démarrage du mode bureau, les donnes absentes de la base seed sont
  fusionnées par `deal_key` (source + numéro Microsoft ou graine). Les donnes
  existantes, les parties, les coups et les statistiques ne sont pas modifiés.

À ce jour, le schéma courant est la version **1** : `db/migrations/` contient
la procédure et accueillera les fichiers `002_...` lors de la prochaine
évolution.

### Ajouter une migration

1. Créer le fichier suivant dans `db/migrations/`, par exemple
   `002_ajout_colonne_exemple.sql` :

   ```sql
   ALTER TABLE deals ADD COLUMN exemple TEXT;
   ```

2. Tester la migration sur une copie de base et lancer la suite de tests :

   ```bash
   python -m pytest -q
   ```

3. Redémarrer l'application : la migration est appliquée automatiquement et
   une sauvegarde est créée avant l'opération.

   Pour migrer explicitement une base de développement :

   ```bash
   python -c "from db.repository import Database; Database('data/freecell.db').init_schema()"
   ```

Le détail des conventions est aussi dans `db/migrations/README.md`.

---

## API Flask (principales routes)

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/deal/new?level=3&cells=4` | Nouvelle donne du réservoir |
| GET | `/api/deal/ms/<n>` | Donne Microsoft précise (`cells` optionnel) |
| GET | `/api/deal/random?seed=...` | Donne aléatoire reproductible |
| POST | `/api/move` | Valide un coup et renvoie l'état + auto-play |
| POST | `/api/hint` | Indice `light`, `medium` ou `full` |
| POST | `/api/analyze` | Rapport d'analyse + plan (session ou position) |
| GET/POST | `/api/check` | Vérification de solvabilité (session ou position) |
| GET | `/api/solution/<deal_id>` | Solution expliquée d'une donne |
| GET | `/api/solution?game_id=...` | Solution expliquée de la position courante |
| POST | `/api/undo`, `/api/redo`, `/api/restart`, `/api/last-safe` | Historique de session |
| GET | `/api/stats` | Tableau de bord |
| GET | `/api/lessons` | Parcours et progression |
| POST | `/api/lessons/<id>/submit` | Correction du quiz et déblocage |
| POST | `/api/game/import` | Lancer une partie libre depuis une position vérifiée |
| POST | `/api/position/import` | Analyse d'une position partagée |
| POST | `/api/position/export` | Exporter la position courante (`state_text`, `position_code`) |
| POST | `/api/narration` | Reformulation IA optionnelle (OpenRouter) |
| GET | `/api/health` | Diagnostic solveur / réservoir / version |

Le client n'est jamais la source de vérité : chaque coup est revalidé par le
moteur côté serveur.

---

## Tests

```bash
pytest
```

Les tests couvrent les règles, le supermove, l'auto-play, le générateur
Microsoft (vecteur de la donne #1), le hash canonique, le solveur, le rejeu
intégral d'une solution, le coach, les leçons, la base, l'API, le serveur
Flask en thread et les chemins/copie de base du mode bureau.

Pour lancer la résolution des 100 premières donnes (plus long) :

```bash
RUN_SOLVER_RANGE=1 pytest tests/test_solver.py -q
```

Pour le banc d'essai complet des 1 000 premières donnes :

```bash
python tools/benchmark_solver.py --start 1 --count 1000 --time-limit 10
```

Sans fc-solve, les tests d'intégration et de résolution complète sont
ignorés ; les tests du moteur, du coach structurel, des leçons et de la base
restent exécutés, ainsi que le test du solveur Python sur une position déjà
gagnée.

Sur la machine de développement, le banc d'essai des 1 000 premières donnes
Microsoft a résolu **1 000 / 1 000** donnes, avec un temps maximal de
**1,46 s** par donne et un total d'environ 8 minutes 33 secondes. Les temps
varient évidemment selon la machine.

---

## Narration IA (optionnelle)

La narration est **désactivée par défaut**. Pour l'activer, renseignez dans
`.env` :

```dotenv
OPENROUTER_ENABLED=1
OPENROUTER_API_KEY=sk-or-...
OPENROUTER_MODEL=openai/gpt-4o-mini
```

Le contenu factuel (positions, plan, erreurs) vient toujours de
`coach/analyzer.py` et `coach/plan.py`. L'IA ne fait que reformuler un rapport
JSON ; elle ne décide jamais des coups.

---

## Données et vie privée

Tout est local : SQLite, fichiers de cartes SVG/PNG, solveur C. Aucun appel réseau n'est
effectué si la narration IA est désactivée. Les préférences d'interface sont
aussi stockées dans `localStorage`. En mode bureau, la base, les journaux et
le stockage WebView sont regroupés dans `%APPDATA%\FreeCellCoach` ; le mode
navigateur conserve ses données dans `data/`.

---

## Cartes et crédits

Les 52 cartes proviennent du projet **SVGCards** :

- dépôt : <https://github.com/saulspatz/SVGCards> ;
- commit : `f8df28774736ea2545fc8e7fb693eb55ce031945` ;
- dossier : `Decks/Horizontal2/svgs` (index côte à côte, deux couleurs) ;
- licence : **domaine public** ;
- figures : **Byron Knoll**, domaine public.

Le script reproductible `tools/import_cards.py` télécharge ce commit précis,
renomme les fichiers aux codes du jeu (`clubAce` → `AC`, `heart10` → `TH`,
etc.), localise les figures en français (`J` → `V`, `Q` → `D`, `K` → `R`),
optimise les SVG avec scour (précision 6, transformations conservées), retire
les attributs `width`/`height` de la racine `<svg>` pour que les cartes
s'adaptent à leur conteneur, et exporte en PNG 420×630 les figures qui
dépassent 250 Kio. Le manifeste `static/cards/formats.json` indique le format
réellement utilisé par chaque carte ; `static/cards/CREDITS.md` contient les
crédits complets. Le dos `static/cards/back.svg` reste le dessin original de
FreeCell Coach.

Pour régénérer les cartes :

```bash
python tools/import_cards.py
# ou depuis une copie locale :
python tools/import_cards.py --source-dir /chemin/vers/SVGCards
```

---

## Licence et composants tiers

- Le code de FreeCell Coach est fourni dans ce dépôt pour l'usage du projet.
- **Freecell Solver** (`vendor/fc-solve/`) est distribué sous licence
  MIT/Expat ; voir `vendor/fc-solve/COPYING` et `vendor/fc-solve/AUTHORS`.
- Les cartes sont documentées ci-dessus et dans `static/cards/CREDITS.md`.
