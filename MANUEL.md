# Manuel d'utilisation — FreeCell Coach

## 1. Lancer le logiciel

### Version installée (recommandée, sans Python)

1. Copiez le dossier `FreeCellCoach` en entier sur votre ordinateur.
2. Double-cliquez sur **`FreeCellCoach.exe`**.
3. La fenêtre **FreeCell Coach** s'ouvre après quelques secondes.

La base de données, les journaux et les préférences de la fenêtre sont
enregistrés dans **`%APPDATA%\FreeCellCoach`**. La base de donnes fournie y
est copiée au premier lancement. Pour arrêter l'application, fermez simplement
la fenêtre : le serveur local et le travailleur de fond s'arrêtent proprement.

Une seule instance peut tourner à la fois. Si vous relancez l'exécutable, la
fenêtre déjà ouverte revient au premier plan au lieu d'en créer une seconde.

Windows 10/11 inclut normalement **Microsoft Edge WebView2**. S'il manque, un
message indique le lien de téléchargement officiel Microsoft, puis
l'application s'ouvre dans votre navigateur par défaut. Une petite fenêtre de
contrôle permet de rouvrir l'onglet ou de quitter le serveur. Après avoir
installé WebView2, relancez FreeCell Coach pour retrouver la fenêtre native.

### Version développeur (avec Python)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python desktop.py
```

`python desktop.py` ouvre la fenêtre native (mode par défaut). Pour utiliser
le navigateur, lancez `python app.py` puis ouvrez <http://127.0.0.1:5000>.
Dans ce mode, les données restent dans `data/` ; pour arrêter le serveur,
revenez à la console et faites `Ctrl+C`.

Si le port 5000 est occupé en mode navigateur, utilisez par exemple :

```powershell
$env:FREECELL_PORT=5050
python app.py
```

---

## 2. L'écran de jeu

- **Cellules libres** (en haut à gauche) : quatre emplacements pour une carte.
- **Fondations** (en haut à droite) : les quatre couleurs, de l'As au Roi.
- **Colonnes** : les huit piles de cartes. La carte du bas de l'écran est la
  carte du sommet de la colonne.
- **Panneau du coach** (à droite) : plan de jeu, indices, analyse et journal.
- **Barre de contrôle** : annuler, rétablir, indice, recommencer, solution,
  abandonner, nouvelle donne.
- **Mémo du joueur** : trois réflexes et les raccourcis clavier.

### Déplacer une carte

Deux méthodes :

1. **Cliquer-cliquer** : cliquez une carte, puis une destination légale.
   Les destinations légales sont surlignées.
2. **Glisser-déposer** : faites glisser la carte (ou la séquence) vers une
   colonne, une cellule ou une fondation.

Double-cliquer une carte joue automatiquement le meilleur déplacement trouvé
pour cette carte. C'est pratique pour poser une carte sur une fondation.

Une carte ne peut aller que :

- sur une carte de rang immédiatement supérieur et de couleur opposée ;
- sur une colonne vide ;
- dans une cellule libre ;
- sur sa fondation, si c'est la carte suivante de sa couleur.

### Supermove

Une séquence déjà construite peut être déplacée en bloc. La capacité est :

`(1 + cellules vides) × 2^(colonnes vides)`

Si la destination est une colonne vide, elle ne compte pas dans les colonnes
vides disponibles. Le nombre de cartes déplaçables est affiché dans
l'analyse ; en cas de doute, le coach vous le rappelle.

### Auto-play

Les As et les 2 montent automatiquement en fondation dès qu'ils sont
accessibles. Un rang R ≥ 3 ne monte automatiquement que si les deux cartes de
rang R‑1 de couleur opposée sont déjà en fondation. Ce comportement est
sécuritaire ; il peut être désactivé à la création d'une donne.

---

## 3. Commandes et raccourcis

| Commande | Raccourci | Rôle |
|---|---|---|
| Annuler | `Ctrl+Z` | Revient au coup précédent |
| Rétablir | `Ctrl+Y` ou `Ctrl+Shift+Z` | Rejoue le coup annulé |
| Indice | `H` | Demande l'indice au niveau par défaut |
| Nouvelle donne | `N` | Ouvre la fenêtre de choix |
| Échap | — | Ferme la fenêtre, la démonstration ou la sélection |
| Flèches ← / → | — | Navigation dans la démonstration |

Les boutons **Annuler** et **Rétablir** sont illimités pendant la partie.

---

## 4. Le coach

### Plan de jeu

Affiché après la donne, puis actualisé après chaque coup. Il contient 3 à 6
points prioritaires :

- cartes basses enterrées et nombre de cartes au-dessus ;
- colonnes faciles à vider ;
- As/2 coincés sous une carte haute ;
- rois mal placés ;
- économie des cellules ;
- capacité de supermove.

Le plan est **descriptif**, pas une solution imposée : vous restez libre de
jouer autrement.

### Les trois niveaux d'indice

- **Léger** : « Regardez la colonne 3. » Le coach donne une zone, pas le coup.
- **Moyen** : le principe (« Libérer une carte basse ») et la zone.
- **Complet** : le coup exact, son explication, et un bouton **Jouer ce coup**.

Un indice complet est comptabilisé séparément dans les statistiques.

### Analyse

L'onglet **Analyse** détaille :

- la capacité de supermove actuelle ;
- les colonnes vides et cellules libres ;
- la position de chaque As et 2 (accessible ou enterré) ;
- les colonnes et leur longueur de séquence ;
- les rois mal placés ;
- les cartes hautes bloquantes.

Le bouton **Rafraîchir** recalcule l'analyse de la position courante.

### Journal

L'onglet **Journal** liste vos coups avec leurs étiquettes pédagogiques
(`Libérer une carte basse`, `Vider une colonne`, etc.) et les erreurs
éventuelles.

### Vérification et point de non-retour

Après chaque coup, le coach lance une vérification en arrière-plan :

- **Gagnable** : une solution existe encore ;
- **Insoluble** : le solveur a **prouvé** qu'aucune solution n'existe ;
  un bandeau propose **Revenir au dernier coup sûr** ;
- **Analyse incertaine** : le solveur a dépassé son délai ; ce n'est **pas**
  une preuve d'insolubilité. Cette information reste discrète : aucun bandeau
  bloquant n'est affiché.

Le bouton **Revenir au dernier coup sûr** restaure la dernière position
prouvée gagnable.

### Mode sans filet

Cochez **Mode sans filet** à la création d'une donne : aucune alerte ni
vérification pendant la partie. Le bilan reste disponible à la fin. C'est le
mode recommandé pour un joueur qui veut jouer sans assistance.

---

## 5. Nouvelle donne

La fenêtre **Nouvelle donne** propose trois sources :

1. **Par niveau** : cinq niveaux, du débutant à l'expert. Le réservoir ne
   contient que des donnes vérifiées.
2. **N° Microsoft** : saisissez un numéro de 1 à 1 000 000. La donne est
   résolue avant d'être affichée. La donne n° 11982, insoluble, est refusée.
3. **Aléatoire** : graine 64 bits optionnelle. La graine est affichée et
   permet de rejouer exactement la même donne.

Vous pouvez choisir **4, 3, 2, 1 ou 0 cellule**. Le réservoir filtre les
donnes solubles avec cette variante. Les variantes à 0 ou 1 cellule sont plus
rares ; si aucune donne compatible n'est disponible, le coach vous le dit.

Options :

- **Auto-play sécuritaire** : recommandé.
- **Mode sans filet** : aucune alerte pendant la partie.

---

## 6. Démonstration de la solution

Le bouton **Solution** demande une solution au solveur depuis la position
courante, puis l'affiche pas à pas :

- **← / →** : coup précédent / suivant ;
- **▶ / ⏸** : lecture automatique ;
- **✕** : quitter la démonstration.

La démonstration ne modifie pas votre partie. Chaque étape est accompagnée
d'une explication. La solution n'est pas nécessairement la plus courte : le
solveur privilégie une solution trouvée rapidement.

---

## 7. Leçons

L'onglet **Leçons** contient neuf étapes :

1. Règles et vocabulaire.
2. Fondations et auto-play.
3. Économie des cellules libres.
4. Colonnes vides et supermove.
5. Libérer les cartes basses.
6. Planifier avant de jouer.
7. Placement des Rois.
8. Reconnaître le point de non-retour.
9. Jouer avec 3, 2 puis 1 cellule.

Chaque leçon contient un texte, une position commentée et un quiz. Une leçon
est validée lorsque toutes les réponses du quiz sont correctes. La suivante
est alors débloquée. Le bouton **Jouer** de la donne d'application lance une
donne complète.

---

## 8. Statistiques et progression

Le bouton **Statistiques** affiche :

- parties jouées, victoires, abandons ;
- taux de réussite et temps moyen ;
- indices et erreurs moyens ;
- taux de réussite par niveau ;
- erreurs les plus fréquentes ;
- dernières parties ;
- niveau suggéré.

Règle de progression :

- montée d'un niveau après **5 victoires sur les 6 dernières parties sans
  indice complet** ;
- descente d'un niveau après **3 abandons consécutifs**.

Le niveau suggéré est proposé au prochain démarrage, mais vous pouvez choisir
un autre niveau.

---

## 9. Réglages

- **Thème** : clair ou sombre.
- **Animations** : désactivables (utile sur machine lente).
- **Vitesse de démonstration** : de 0,5× à 2,5×.
- **Auto-play** et **mode sans filet** par défaut.
- **Niveau d'indice par défaut** du bouton du plateau.

Les réglages sont enregistrés dans le navigateur (localStorage) et sur le
serveur local (SQLite).

---

## 10. Import / export de position

Le bouton **Copier la position** de l'onglet Analyse copie un `state_text`
JSON. Vous pouvez le partager ou le réimporter.

Dans **Nouvelle donne → Importer**, collez un `state_text` ou un
`position_code`. La position doit contenir les 52 cartes (plateau +
fondations). Le solveur vérifie sa solvabilité. Une position **prouvée
insoluble** est refusée. Si le délai est dépassé, le bouton **« Jouer quand
même (solvabilité incertaine) »** permet de lancer la partie ; l'alerte
« point de non-retour » reste alors désactivée tant que la position conserve
le statut incertain. Une position qui serait ensuite prouvée insoluble
déclenche de nouveau l'alerte normale.

```bash
# Exporter
curl -X POST http://127.0.0.1:5000/api/position/export \
  -H "Content-Type: application/json" \
  -d '{"game_id":"VOTRE_ID"}'

# Lancer une partie depuis une position
curl -X POST http://127.0.0.1:5000/api/game/import \
  -H "Content-Type: application/json" \
  -d '{"state_text":"...","auto_play":1,"no_net":0}'
```

L'analyse seule reste disponible via `/api/position/import`.

---

## 11. Dépannage

### « Impossible de lancer la donne »

Le réservoir est peut-être en cours de remplissage pour ce niveau rare.
Attendez quelques secondes, ou choisissez un autre niveau. Vérifiez
`/api/health` et le journal : `%APPDATA%\FreeCellCoach\freecell_coach.log`
en mode fenêtre, `data/freecell_coach.log` en mode navigateur.

### Le solveur est lent

Vérifiez que `vendor/fc-solve/fc-solve.exe` (Windows) existe ou que
`fc-solve` est dans le `PATH`. Sinon, le solveur Python de secours est utilisé
et peut rejeter des donnes difficiles.

### La vérification reste « Analyse incertaine »

Le solveur n'a pas terminé dans le délai de 2,4 s. Ce n'est pas une preuve
d'insolubilité. Vous pouvez continuer, demander un indice, ou revenir au
dernier coup sûr.

### La fenêtre ou la page ne s'ouvre pas

En mode fenêtre, vérifiez que **WebView2** est installé (le message de
FreeCell Coach contient le lien Microsoft) et consultez le journal dans
`%APPDATA%\FreeCellCoach`. Une deuxième instance ne crée pas de nouvelle
fenêtre : elle remet la première au premier plan.

En mode navigateur, vérifiez le port affiché par Flask, ou lancez avec
`FREECELL_PORT=5050`. Vérifiez qu'aucun autre programme n'occupe le port.

---

## 12. Données locales

En mode fenêtre (version installée) :

- Base : `%APPDATA%\FreeCellCoach\freecell.db`.
- Journal : `%APPDATA%\FreeCellCoach\freecell_coach.log`.
- Stockage de la fenêtre : `%APPDATA%\FreeCellCoach\webview`.

En mode navigateur développeur :

- Base de travail : `data/freecell.db`, créée depuis
  `data/seed/freecell_seed.db` au premier lancement.
- Journal : `data/freecell_coach.log`.

Les cartes (SVG ou PNG selon leur taille) sont dans `static/cards/`. Aucune
donnée n'est envoyée sur
Internet, sauf si vous activez la narration OpenRouter. Au premier lancement
de la version installée, la base seed fournie est copiée dans
`%APPDATA%\FreeCellCoach` si elle n'existe pas encore ; les nouvelles donnes
seed sont ensuite ajoutées sans doublon, sans toucher aux parties ni aux
statistiques. Les mises à jour du schéma sont automatiques ; une sauvegarde
`freecell.db.bak-AAAAMMJJ-HHMMSS` est créée avant une migration et les
trois dernières sont conservées.

Pour repartir d'une base vierge en mode fenêtre, fermez l'application,
renommez `%APPDATA%\FreeCellCoach\freecell.db`, puis relancez
`FreeCellCoach.exe`. Le réservoir se reconstruit en arrière-plan. En mode
navigateur, faites de même avec `data/freecell.db` puis relancez
`python app.py`.
