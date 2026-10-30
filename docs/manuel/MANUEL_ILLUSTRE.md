<!--
  MANUEL_ILLUSTRE.md — Manuel d'utilisation complet et illustré de FreeCell Coach (version 1.0.0).
  Public visé : un débutant complet, en informatique comme au FreeCell.
  Contenu : installation et lancement, lecture de l'écran, règles du jeu, première partie pas à pas,
  utilisation du coach (plan, indices, analyse, journal, point de non-retour), démonstration de la
  solution, choix des donnes, leçons, bilan, statistiques, réglages, import/export de position,
  programme d'entraînement, dépannage, glossaire et aide-mémoire des raccourcis.
  Les images se trouvent dans le dossier « images » à côté de ce fichier ; ce sont de vraies
  captures du logiciel. Une version PDF du même contenu est fournie : Manuel_FreeCell_Coach.pdf.
-->

# FreeCell Coach — Manuel d'utilisation illustré

**Version du logiciel : 1.0.0 · Manuel rédigé le 29 octobre 2026**

FreeCell Coach est un jeu de FreeCell qui vous apprend à devenir un très bon joueur. Toutes les donnes proposées ont été **vérifiées gagnables** par un programme de résolution avant d'arriver à l'écran. Un **coach** vous explique la stratégie de chaque donne, vous donne des indices sans jouer à votre place, et vous prévient si vous venez de rendre la partie impossible à gagner.

Ce manuel part de zéro. Vous n'avez besoin d'aucune connaissance en informatique ni au FreeCell. Suivez les chapitres dans l'ordre la première fois ; ensuite, servez-vous de la table des matières pour retrouver une information.

---

## Table des matières

1. [Avant de commencer](#1-avant-de-commencer)
2. [Installer et lancer le logiciel](#2-installer-et-lancer-le-logiciel)
3. [Découvrir l'écran](#3-découvrir-lécran)
4. [Lire les cartes](#4-lire-les-cartes)
5. [Les règles du FreeCell en 5 minutes](#5-les-règles-du-freecell-en-5-minutes)
6. [Votre première partie, pas à pas](#6-votre-première-partie-pas-à-pas)
7. [Le coach : plan, indices et alertes](#7-le-coach--plan-indices-et-alertes)
8. [Voir la solution (démonstration)](#8-voir-la-solution-démonstration)
9. [Choisir une donne](#9-choisir-une-donne)
10. [Les leçons](#10-les-leçons)
11. [Fin de partie et bilan](#11-fin-de-partie-et-bilan)
12. [Statistiques et progression](#12-statistiques-et-progression)
13. [Réglages](#13-réglages)
14. [Copier et importer une position](#14-copier-et-importer-une-position)
15. [Programme d'entraînement pour devenir expert](#15-programme-dentraînement-pour-devenir-expert)
16. [Dépannage (questions fréquentes)](#16-dépannage-questions-fréquentes)
17. [Glossaire](#17-glossaire)
18. [Aide-mémoire](#18-aide-mémoire)
19. [Annexe : lancement pour développeur](#19-annexe--lancement-pour-développeur)

---

## 1. Avant de commencer

### Ce qu'il vous faut

- Un ordinateur sous **Windows 10 ou Windows 11**.
- Une souris (ou un pavé tactile).
- Aucune connexion Internet n'est nécessaire pour jouer.

### Comment lire ce manuel

- Les mots en **gras** désignent un bouton, un onglet ou un élément que vous verrez à l'écran. Exemple : cliquez sur **Nouvelle donne**.
- Les touches du clavier sont écrites ainsi : `Ctrl` + `Z` veut dire « maintenez la touche Ctrl enfoncée, appuyez sur Z, puis relâchez les deux ».
- Les images sont de vraies captures du logiciel. Les **pastilles rouges numérotées** et les **cadres rouges** ont été ajoutés pour le manuel : ils n'apparaissent pas dans le logiciel.
- Un encadré **💡 Conseil** donne une astuce de joueur. Un encadré **⚠️ Attention** signale un piège.

### Trois mots à connaître tout de suite

| Mot | Signification |
|---|---|
| **Donne** | Une partie : la façon dont les 52 cartes ont été distribuées au départ. |
| **Coup** | Un déplacement de carte (ou d'une suite de cartes). |
| **Coach** | La partie du logiciel qui vous conseille et vous explique. |

Un glossaire complet se trouve au [chapitre 17](#17-glossaire).

---

## 2. Installer et lancer le logiciel

### 2.1 Installer (une seule fois)

Le logiciel est livré sous forme d'un **dossier** nommé `FreeCellCoach`. Il ne s'installe pas comme un programme classique : il suffit de copier ce dossier.

1. Ouvrez l'**Explorateur de fichiers** (l'icône en forme de dossier jaune dans la barre des tâches, ou touches `Windows` + `E`).
2. Allez à l'endroit où se trouve le dossier `FreeCellCoach`. Si vous l'avez construit vous-même, il se trouve dans le dossier du projet, sous `dist\FreeCellCoach`.
3. Faites un clic droit sur le dossier `FreeCellCoach` puis choisissez **Copier**.
4. Allez dans votre dossier **Documents** (colonne de gauche de l'Explorateur), faites un clic droit dans un espace vide puis **Coller**.

> ⚠️ **Attention :** copiez **le dossier entier**, jamais le fichier `FreeCellCoach.exe` seul. Le programme a besoin de tous les fichiers qui l'accompagnent (cartes, leçons, solveur). Un `.exe` copié seul ne démarrera pas correctement.

### 2.2 Créer un raccourci sur le bureau (recommandé)

1. Ouvrez le dossier `FreeCellCoach` que vous venez de copier.
2. Faites un clic droit sur **`FreeCellCoach.exe`** (le fichier avec l'icône du jeu).
3. Choisissez **Afficher d'autres options** (Windows 11 seulement), puis **Envoyer vers** → **Bureau (créer un raccourci)**.

Désormais, un double-clic sur l'icône **FreeCellCoach** de votre bureau lance le jeu.

### 2.3 Premier lancement

1. Double-cliquez sur **`FreeCellCoach.exe`** (ou sur le raccourci du bureau).
2. Windows peut afficher un écran bleu **« Windows a protégé votre ordinateur »**. C'est normal pour un programme fait maison, qui n'a pas de signature numérique payante. Cliquez sur **Informations complémentaires**, puis sur **Exécuter quand même**. Ce message n'apparaît généralement qu'une fois.
3. Attendez quelques secondes : la fenêtre **FreeCell Coach** s'ouvre et une première donne est distribuée automatiquement.

> 💡 **Conseil :** au premier lancement, le logiciel prépare ses fichiers personnels. Le démarrage peut prendre un peu plus de temps que les fois suivantes.

### 2.4 Si un message parle de « WebView2 »

FreeCell Coach utilise un composant de Windows appelé **Microsoft Edge WebView2** pour afficher sa fenêtre. Il est déjà présent sur presque tous les ordinateurs Windows 10 et 11. S'il manque :

1. Un message s'affiche avec le lien officiel de téléchargement de Microsoft.
2. En attendant, le jeu s'ouvre dans votre navigateur Internet habituel, et une petite fenêtre de contrôle vous permet de rouvrir l'onglet ou de quitter le jeu.
3. Installez WebView2 depuis le lien indiqué, puis relancez FreeCell Coach : il s'ouvrira dans sa propre fenêtre.

### 2.5 Quitter le jeu

Fermez simplement la fenêtre avec la croix **✕** en haut à droite. Votre progression (statistiques, leçons réussies, réglages) est enregistrée automatiquement.

> 💡 **Bon à savoir :** si vous double-cliquez sur le programme alors qu'il est déjà ouvert, il n'ouvre pas une deuxième fenêtre : la fenêtre existante revient simplement au premier plan.

### 2.6 Où sont enregistrées vos données ?

Vos parties, statistiques et réglages sont dans un dossier caché de Windows : `%APPDATA%\FreeCellCoach`. Pour l'ouvrir :

1. Appuyez sur `Windows` + `R` (une petite fenêtre « Exécuter » apparaît).
2. Tapez `%APPDATA%\FreeCellCoach` puis appuyez sur `Entrée`.

Vous y trouverez notamment `freecell.db` (vos données) et `freecell_coach.log` (le journal technique, utile en cas de problème). Vous n'avez normalement jamais besoin d'y toucher. Le chapitre 16 explique quand c'est utile.

---

## 3. Découvrir l'écran

Voici l'écran principal, tel qu'il apparaît pendant une partie. Chaque zone est numérotée.

![L'écran principal de FreeCell Coach, zones numérotées de 1 à 10](images/01_ecran_principal.png)

| N° | Zone | À quoi elle sert |
|---|---|---|
| **1** | Nom de la donne et niveau | Indique quelle donne vous jouez (ici « Donne Microsoft n° 1 ») et son niveau de difficulté (ici « Niv. 4 »). |
| **2** | Menu principal | **Statistiques**, **Leçons**, **Réglages** et **Nouvelle donne**. |
| **3** | Cellules libres | Quatre cases de rangement temporaire, une carte par case. Le chiffre « 4/4 » indique combien sont vides. |
| **4** | Fondations | Les quatre piles d'arrivée, une par couleur (♣ ♦ ♥ ♠). Le but est d'y monter les 52 cartes. « 0/52 » compte les cartes déjà montées. |
| **5** | Les huit colonnes | Le cœur du jeu. Toutes les cartes y sont visibles dès le départ. |
| **6** | Compteurs | Nombre de coups, temps, indices demandés, erreurs signalées et état de la **Vérification** (« Gagnable » ici). |
| **7** | Commandes de jeu | **Annuler**, **Rétablir**, **Indice**, **Recommencer**, **Solution**, **Abandonner**, **Nouvelle donne**. |
| **8** | Fiche de la donne | Nom, niveau, difficulté (sur 100), longueur de la solution trouvée, nombre minimal de cellules nécessaires, origine de la donne. |
| **9** | Panneau du coach | Trois onglets : **Coach** (plan de jeu, indices), **Analyse** (lecture détaillée de la position) et **Journal** (historique de vos coups). |
| **10** | Mémo du joueur | Les trois réflexes les plus importants et les raccourcis clavier. |

Plus bas dans la colonne de droite (faites défiler avec la molette de la souris), le **Réservoir de donnes vérifiées** montre combien de donnes prêtes à jouer sont disponibles pour chaque niveau :

![Le réservoir de donnes vérifiées, une barre par niveau](images/26_reservoir.png)

Le logiciel remplit ce réservoir tout seul en arrière-plan, sans que vous ayez rien à faire. C'est ce qui permet de lancer une nouvelle donne instantanément.

---

## 4. Lire les cartes

Les cartes utilisent les **lettres françaises** :

| Lettre | Carte | Valeur |
|---|---|---|
| **A** | As | 1 (la plus basse) |
| **2** à **10** | Cartes numérotées | 2 à 10 |
| **V** | Valet | 11 |
| **D** | Dame | 12 |
| **R** | Roi | 13 (la plus haute) |

Il y a deux **couleurs de cartes** :

- **Rouge** : cœur ♥ et carreau ♦.
- **Noire** : pique ♠ et trèfle ♣.

![Gros plan sur quatre colonnes : seul le coin supérieur des cartes recouvertes est visible](images/02_cartes.png)

Dans une colonne, les cartes se chevauchent. On ne voit que le **coin supérieur** des cartes recouvertes (le chiffre et le petit symbole), et la carte entière **en bas** de la colonne.

> ⚠️ **Attention, point essentiel :** dans une colonne, **seule la carte du bas** (celle qu'on voit en entier) est libre et peut être déplacée. Les cartes au-dessus d'elle sont bloquées tant qu'on ne les a pas dégagées.

**Exemple** : sur l'image ci-dessus, dans la première colonne, la carte libre est le **6 de pique** (en bas). Le **2 de pique** est enterré sous 4 cartes (le 4♣, le 3♠, le 6♦ et le 6♠).

---

## 5. Les règles du FreeCell en 5 minutes

### 5.1 Le but

Monter les **52 cartes** sur les **4 fondations**, une fondation par couleur, dans l'ordre : **As, 2, 3, 4… jusqu'au Roi**.

### 5.2 Les quatre déplacements possibles

Une carte libre (en bas d'une colonne, ou dans une cellule) peut aller :

1. **Sur une autre colonne**, à condition de se poser sur une carte **d'une valeur immédiatement supérieure** et **de couleur opposée**.
   - *Exemple :* le **8 de cœur** (rouge) peut se poser sur le **9 de pique** ou le **9 de trèfle** (noirs). Il ne peut pas aller sur le 9 de carreau (rouge) ni sur le 10 de pique (pas la valeur juste au-dessus).
2. **Dans une colonne vide** : n'importe quelle carte peut y aller.
3. **Dans une cellule libre vide** : n'importe quelle carte, une seule par cellule.
4. **Sur sa fondation**, si c'est la carte suivante de sa couleur.
   - *Exemple :* si la fondation ♥ contient déjà l'As et le 2 de cœur, le **3 de cœur** peut y monter.

### 5.3 Déplacer plusieurs cartes d'un coup (« supermove »)

Une suite de cartes déjà bien rangée (valeurs qui descendent et couleurs qui alternent, par exemple 9♠ – 8♥ – 7♣) peut être déplacée **en un seul geste**. Le nombre de cartes que vous pouvez déplacer d'un coup dépend des cases vides disponibles :

> **Nombre maximal = (1 + nombre de cellules vides) × 2 à la puissance (nombre de colonnes vides)**

Pas de panique, voici le tableau tout fait :

| Cellules vides | 0 colonne vide | 1 colonne vide | 2 colonnes vides |
|---|---|---|---|
| 0 | 1 carte | 2 cartes | 4 cartes |
| 1 | 2 cartes | 4 cartes | 8 cartes |
| 2 | 3 cartes | 6 cartes | 12 cartes |
| 3 | 4 cartes | 8 cartes | 16 cartes |
| 4 | 5 cartes | 10 cartes | 20 cartes |

**Exemple :** vous avez 2 cellules vides et 1 colonne vide. Vous pouvez déplacer une suite de 6 cartes d'un seul coup.

**Cas particulier :** si vous déplacez la suite **vers** une colonne vide, cette colonne-là ne compte pas. Avec 2 cellules vides et 1 seule colonne vide (la destination), vous ne pouvez déplacer que 3 cartes.

> 💡 **Conseil :** une **colonne vide** vaut plus que deux cellules, car elle **double** la capacité de déplacement. C'est le réflexe n° 3 du Mémo du joueur : « Videz avant de remplir ».

Vous n'avez jamais besoin de calculer : l'onglet **Analyse** affiche votre capacité actuelle (voir [section 7.6](#76-longlet-analyse)).

### 5.4 Les cartes qui montent toutes seules (auto-play)

Quand l'option **Auto-play sécuritaire** est active (c'est le réglage par défaut), certaines cartes montent automatiquement sur les fondations :

- les **As** et les **2**, dès qu'ils sont libres ;
- une carte plus haute, **seulement** quand c'est sans risque : par exemple le 5♥ monte automatiquement si le 4♠ et le 4♣ sont déjà sur les fondations (plus aucune carte noire de valeur 4 n'aura besoin de se poser sur lui).

Un petit message en bas à droite de l'écran vous indique quelles cartes sont montées automatiquement.

---

## 6. Votre première partie, pas à pas

Dans ce chapitre, vous allez jouer vos premiers coups sur une donne facile. Les images de démonstration des gestes proviennent de la donne n° 1 : votre écran sera un peu différent, mais les gestes sont identiques.

### 6.1 Lancer la donne n° 2 (une donne facile)

1. Cliquez sur **Nouvelle donne** (bouton doré en haut à droite).
2. Dans la fenêtre qui s'ouvre, cliquez sur l'onglet **N° Microsoft**.
3. Dans la case **Numéro de donne Microsoft**, tapez `2` (c'est la valeur proposée par défaut).
4. Laissez **Cellules libres** sur **4 — standard**.
5. Cliquez sur **Jouer cette donne**.

![La fenêtre Nouvelle donne, onglet N° Microsoft](images/14_nouvelle_donne_microsoft.png)

Les cartes sont distribuées. La donne n° 2 est de niveau 1 (Débutant).

### 6.2 Regarder le plan de jeu avant de jouer

Avant de toucher une carte, lisez le **Plan de jeu** dans le panneau de droite (onglet **Coach**). Il liste de 3 à 6 priorités pour cette donne. Pour la donne n° 2, il affiche :

- « Cartes basses : 3 As, 4 2 · 0 colonne(s) vide(s) · 4 cellule(s) libre(s). » → l'As de pique est déjà monté tout seul en fondation (auto-play) ; il reste 3 As et 4 deux à libérer.
- « Priorité : libérer le 2♣ (colonne 6, 5 cartes au-dessus). » → le 2 de trèfle est enterré sous 5 cartes dans la colonne 6 ; il faudra les dégager.
- « Priorité : libérer le 2♦ (colonne 7, 4 cartes au-dessus). »
- « Le R♣ n'est pas au fond de la colonne 3 : gardez une colonne vide pour lui. » → un Roi ne peut aller que dans une cellule ou une colonne vide ; prévoyez-lui une place.
- « Les As restants sont enterrés : dégagez les cartes qui les recouvrent. »
- « Économisez les cellules libres : chaque carte en cellule doit ressortir tôt ou tard. »

> 💡 **Conseil :** les meilleurs joueurs passent du temps à **lire la donne** avant le premier coup. Repérez où sont les quatre As et les quatre 2, et comptez les cartes qui les recouvrent.

### 6.3 Déplacer une carte : trois méthodes

**Méthode 1 — Cliquer, puis cliquer (la plus simple)**

1. Cliquez une fois sur la carte à déplacer. Elle s'entoure d'un cadre.
2. Les **destinations possibles** s'éclairent.
3. Cliquez sur la destination voulue. La carte s'y déplace.

![Sélection d'une carte : la carte choisie (A) et les deux destinations autorisées (B)](images/03_selection.png)

Sur cette image, le **8 de cœur** a été sélectionné (**A**). Le logiciel éclaire les deux endroits où il peut aller (**B**) : la cellule libre vide, et la colonne 2 dont la carte du bas est le **9 de trèfle** (9 noir, juste au-dessus de 8 rouge : c'est permis).

Pour annuler une sélection sans jouer, appuyez sur la touche `Échap` ou cliquez dans un espace vide.

**Méthode 2 — Glisser-déposer**

Maintenez le bouton gauche de la souris enfoncé sur la carte, déplacez la souris jusqu'à la destination, puis relâchez. Les destinations autorisées s'éclairent pendant le glisser.

Pour déplacer une **suite** de cartes (supermove), cliquez ou glissez la **carte la plus haute** de la suite : toutes les cartes en dessous d'elle partent avec elle.

**Méthode 3 — Double-clic (coup automatique)**

Double-cliquez sur une carte : le logiciel la joue automatiquement vers la meilleure destination trouvée. C'est très pratique pour envoyer une carte sur sa fondation.

> ⚠️ **Attention :** si vous essayez un déplacement interdit, la carte « tremble » brièvement et reste à sa place. Rien n'est perdu.

### 6.4 Annuler une erreur

- **Annuler** (ou `Ctrl` + `Z`) : revient au coup précédent. Vous pouvez annuler autant de coups que vous voulez, jusqu'au début de la partie.
- **Rétablir** (ou `Ctrl` + `Y`) : rejoue un coup que vous venez d'annuler.
- **Recommencer** : remet la donne dans son état de départ.

### 6.5 Surveiller les compteurs

![Les compteurs sous le plateau : coups, temps, indices, erreurs et vérification](images/11_compteurs.png)

- **Coups** : nombre de déplacements que vous avez joués.
- **Temps** : durée de la partie.
- **Indices** : nombre d'indices demandés.
- **Erreurs** : nombre de coups que le coach a signalés comme maladroits.
- **Vérification** : après chaque coup, le logiciel vérifie si la partie est encore gagnable. « Gagnable » en vert signifie : tout va bien. Les autres valeurs sont expliquées en [section 7.4](#74-la-vérification-après-chaque-coup).

---

## 7. Le coach : plan, indices et alertes

### 7.1 Le plan de jeu

Le **Plan de jeu** (onglet **Coach**) apparaît au début de chaque donne et se met à jour après chacun de vos coups. Sa première ligne résume la situation, par exemple : « Cartes basses : 4 As, 4 2 · 0 colonne(s) vide(s) · 4 cellule(s) libre(s). » Ensuite viennent les priorités, chacune précédée d'une petite pastille qui indique de quelle carte il s'agit.

Le plan **décrit** la position ; il ne vous oblige à rien. Vous restez libre de jouer autrement.

### 7.2 Le dernier coup expliqué

Après chaque coup, le cadre **Dernier coup** explique ce que votre coup a apporté.

![Le cadre Dernier coup, avec son explication et son étiquette](images/08_dernier_coup.png)

Une **étiquette** résume le rôle du coup. Les étiquettes possibles sont :

| Étiquette | Ce que fait le coup |
|---|---|
| Libérer une carte basse | Dégage un As, un 2 ou une petite carte bloquée. |
| Vider une colonne | Crée une colonne vide (très précieux). |
| Construire une séquence | Range une carte sur une autre pour former une suite. |
| Libérer une cellule | Fait sortir une carte d'une cellule. |
| Placer un roi | Pose un Roi dans une colonne vide, au bon endroit. |
| Monter en fondation | Envoie une carte sur sa fondation. |
| Préparation | Prépare un coup suivant, sans gain immédiat. |
| Supermove | Déplace plusieurs cartes d'un coup. |
| Économiser une cellule | Évite d'utiliser une cellule. |
| Fondation manuelle | Monte une carte en fondation alors que ce n'était pas automatique (voir 7.5). |

### 7.3 Demander un indice (trois niveaux)

Quand vous êtes bloqué, demandez de l'aide dans le cadre **Demander un indice**. Commencez toujours par l'indice le plus léger : vous apprendrez davantage en trouvant le coup vous-même.

**Indice léger** — le coach vous indique seulement **où regarder**, sans donner le coup ni son principe :

![Indice léger : « Regardez la colonne 5. »](images/05_indice_leger.png)

**Indice moyen** — le coach donne le **principe** du coup et la zone :

![Indice moyen : le principe et la colonne concernée](images/06_indice_moyen.png)

**Indice complet** — le coach donne **le coup exact**, avec son explication, et un bouton **Jouer ce coup** :

![Indice complet : le coup exact et le bouton Jouer ce coup](images/07_indice_complet.png)

Sur le plateau, la carte concernée par l'indice est entourée d'un cadre vert (ici le 6♣, en bas de la colonne 5) :

![La carte concernée par l'indice est encadrée en vert sur le plateau](images/07b_indice_plateau.png)

- Le bouton **Indice** sous le plateau (ou la touche `H`) donne un indice **moyen** par défaut. Vous pouvez changer ce niveau dans les **Réglages** (chapitre 13).
- Chaque indice est compté dans les **statistiques**. Les indices complets comptent à part : ils empêchent la montée automatique de niveau (chapitre 12).

### 7.4 La vérification après chaque coup

Après chacun de vos coups, le logiciel recherche en arrière-plan s'il existe encore une façon de gagner. Le résultat s'affiche dans le compteur **Vérification** et en bas de l'onglet **Coach** :

![Le message de vérification en bas de l'onglet Coach](images/11b_verification.png)

| Résultat affiché | Signification | Que faire ? |
|---|---|---|
| **Gagnable** (point vert) | Une solution existe encore. | Continuez. |
| **Analyse incertaine** | Le logiciel n'a pas eu le temps de conclure (il cherche environ 2 secondes). Ce n'est **pas** une preuve que la partie est perdue. | Continuez, ou demandez un indice. |
| **Insoluble** (rouge) | Le logiciel a **prouvé** qu'il n'existe plus aucune solution. | Revenez en arrière (voir ci-dessous). |

### 7.5 Le point de non-retour

Si votre dernier coup a rendu la partie **impossible à gagner**, un bandeau rouge apparaît sous le plateau :

![Le bandeau Point de non-retour (1) et son bouton Revenir au dernier coup sûr (2)](images/21_point_de_non_retour.png)

Dans cet exemple, le joueur a rempli les quatre cellules avec des cartes hautes (Dame ♥, Valet ♥, Roi ♣) et un 2♠ : plus aucun déplacement utile n'est possible. Le compteur **Vérification** indique **Insoluble**.

- **(1)** Le bandeau explique la situation.
- **(2)** Le bouton **Revenir au dernier coup sûr** vous ramène automatiquement à la dernière position dont on sait qu'elle était encore gagnable.

![Après Revenir au dernier coup sûr : la position est de nouveau Gagnable](images/22_apres_coup_sur.png)

Vous pouvez aussi fermer le bandeau avec **✕** et continuer à jouer pour voir ce qui se passe, mais vous ne pourrez plus gagner cette partie sans revenir en arrière.

> 💡 **Conseil :** à chaque point de non-retour, demandez-vous **quel coup** a tout bloqué. Presque toujours, c'est une cellule remplie trop tôt avec une carte haute (Roi, Dame, Valet). C'est la leçon n° 8 du parcours.

### 7.6 Les autres alertes du coach

Certains coups maladroits sont signalés par un petit message et comptés dans **Erreurs**. Ce ne sont pas des fautes graves, mais des habitudes à corriger. Un coup identique à celui que recommande le coach (indice complet) n'est jamais compté comme erreur.

| Alerte | Signification |
|---|---|
| **Coup gaspillé** | Votre coup annule exactement le précédent : vous avez perdu un coup. |
| **Cellule gaspillée** | La carte pouvait aller sur une colonne ; vous avez utilisé une cellule pour rien. |
| **Coût en ressources** | Le coup consomme une cellule ou une colonne sans faire progresser les fondations. |
| **Fondation risquée** | Vous avez monté une carte en fondation alors qu'elle aurait pu servir de support à une autre carte. |
| **Point de non-retour** | Voir section 7.5. |

### 7.7 L'onglet Analyse

Cliquez sur l'onglet **Analyse** pour une lecture détaillée de la position :

![L'onglet Analyse : capacités, cartes basses, colonnes, rois mal placés et cartes bloquantes](images/09_analyse.png)

- **Supermove** : nombre de cartes que vous pouvez déplacer d'un coup en ce moment.
- **Colonnes vides**, **Cellules libres**, **Fondation** (cartes montées sur 52).
- **Cartes basses** : position de chaque As et 2 encore en jeu, et nombre de cartes au-dessus. « accessible » veut dire qu'elle est libre.
- **Colonnes** : nombre de cartes par colonne (barre) et longueur de la suite déjà rangée en bas (« séq. »). Une colonne courte est souvent facile à vider.
- **Rois mal placés** : Rois qui ne sont pas tout en haut d'une colonne. Ils devront tôt ou tard partir dans une colonne vide.
- **Cartes bloquantes** : cartes hautes posées sur des cartes basses.
- Le bouton **Rafraîchir** recalcule l'analyse. Le bouton **Copier la position** (**C**) est expliqué au [chapitre 14](#14-copier-et-importer-une-position).

### 7.8 L'onglet Journal

L'onglet **Journal** liste tous vos coups, du premier au dernier, avec leur explication et leur étiquette. Les coups signalés par une alerte sont en rouge, avec le nom de l'alerte à droite.

![L'onglet Journal : la liste des coups avec leurs explications](images/10_journal.png)

Relisez le journal après une partie difficile : c'est le meilleur moyen de comprendre où vous avez perdu des ressources.

---

## 8. Voir la solution (démonstration)

Le bouton **Solution** montre, coup par coup, une façon de gagner **à partir de la position actuelle**.

1. Cliquez sur **Solution** (sous le plateau).
2. Patientez une ou deux secondes : une barre **Démonstration** apparaît sous le plateau.

![La barre de démonstration et ses commandes](images/12_demonstration.png)

| N° | Commande | Rôle |
|---|---|---|
| **1** | **←** | Revenir au coup précédent de la démonstration (ou flèche gauche du clavier). |
| **2** | **▶ / ⏸** | Lecture automatique / pause. |
| **3** | **→** | Coup suivant (ou flèche droite du clavier). |
| **4** | **✕** | Quitter la démonstration (ou touche `Échap`). |
| **5** | Texte | Numéro du coup (« Coup 4 / 101 ») et son explication. |

> 💡 **Bon à savoir :**
> - La démonstration **ne touche pas** à votre partie. En la quittant, vous retrouvez exactement votre position.
> - La solution montrée est **une** solution valide, pas forcément la plus courte. Le programme cherche une solution rapide à trouver, pas la plus élégante.
> - La vitesse de la lecture automatique se règle dans les **Réglages**.

---

## 9. Choisir une donne

Cliquez sur **Nouvelle donne** (ou appuyez sur `N`). La fenêtre propose quatre onglets.

> ⚠️ **Attention :** lancer une nouvelle donne alors qu'une partie est en cours compte cette partie comme **abandonnée** dans vos statistiques.

### 9.1 Par niveau (recommandé)

![Onglet Par niveau : cinq niveaux, du Débutant à l'Expert](images/13_nouvelle_donne_niveau.png)

Cliquez sur la carte du niveau voulu, puis sur **Jouer cette donne**. Sous chaque niveau, « dispo. » indique combien de donnes vérifiées sont prêtes.

| Niveau | Nom | Description |
|---|---|---|
| 1 | Débutant | Cartes basses accessibles, rythme tranquille. |
| 2 | Intermédiaire | Quelques manœuvres pour débloquer la donne. |
| 3 | Confirmé | Planification et économie des cellules. |
| 4 | Avancé | Cartes basses profondes, ressources comptées. |
| 5 | Expert | Ressources rares et effort de recherche élevé. |

Le niveau est calculé surtout à partir du **nombre minimal de cellules** nécessaire pour gagner la donne (affiché dans la fiche de la donne sous « Cellules min. »).

### 9.2 N° Microsoft

Les donnes du FreeCell de Windows sont numérotées de 1 à 1 000 000. Tapez un numéro pour rejouer exactement la même donne que dans le jeu de Windows, ou pour partager une donne avec un ami (« essaie la n° 617 ! »).

**Exemple :** tapez `617` pour une donne de niveau Expert.

La donne n° **11982** est célèbre parce qu'elle est **impossible à gagner** : le logiciel la refuse.

### 9.3 Aléatoire

![Onglet Aléatoire : la graine est facultative](images/15_nouvelle_donne_aleatoire.png)

Laissez la case **Graine** vide pour obtenir une donne totalement nouvelle. Le numéro de la donne (sa « graine ») s'affiche en haut de l'écran : notez-le si vous voulez rejouer exactement la même donne plus tard, en le tapant dans cette case.

### 9.4 Importer

Sert à lancer une partie à partir d'une **position copiée** (voir [chapitre 14](#14-copier-et-importer-une-position)).

### 9.5 Les options communes

En bas de la fenêtre, quel que soit l'onglet :

- **Cellules libres** : jouer avec **4 — standard**, **3 — confirmé**, **2 — difficile**, **1 — expert** ou **0 — défi**. Moins il y a de cellules, plus c'est difficile. Le logiciel choisit uniquement des donnes gagnables avec ce nombre de cellules. Les donnes à 0 ou 1 cellule sont rares : si aucune n'est prête, le logiciel vous le dit ; réessayez un peu plus tard.
- **Auto-play sécuritaire** : coché par défaut (recommandé). Voir [section 5.4](#54-les-cartes-qui-montent-toutes-seules-auto-play).
- **Mode sans filet** : aucune alerte et aucune vérification pendant la partie. Vous êtes seul face à la donne ; le bilan s'affiche à la fin. À utiliser quand vous vous sentez prêt.

---

## 10. Les leçons

Cliquez sur **Leçons** en haut de l'écran. Le parcours compte **neuf leçons**, à suivre dans l'ordre.

![La liste des neuf leçons ; seule la première est disponible au départ](images/17_lecons_liste.png)

| N° | Leçon |
|---|---|
| 1 | Règles et vocabulaire |
| 2 | Fondations et auto-play |
| 3 | L'économie des cellules libres |
| 4 | Colonnes vides et supermove |
| 5 | Libérer les cartes basses |
| 6 | Planifier avant de jouer |
| 7 | Le placement des Rois |
| 8 | Reconnaître le point de non-retour |
| 9 | Jouer avec 3, 2 puis 1 cellule |

Au départ, seule la leçon 1 est **Disponible**. Les autres sont **Verrouillées** et s'ouvrent une à une.

### Suivre une leçon

1. Cliquez sur une leçon disponible.
2. Lisez le texte et regardez la petite position d'exemple.

![Une leçon : le texte, la position d'exemple et le début du quiz](images/18_lecon_detail.png)

3. Répondez au quiz **Vérifiez votre compréhension** en cliquant sur une réponse par question.
4. Cliquez sur **Valider mes réponses**. Chaque réponse est corrigée et expliquée.

![Quiz réussi : les réponses sont corrigées et la leçon suivante est débloquée](images/19_lecon_quiz_reussi.png)

5. Si toutes les réponses sont justes, la leçon est **Terminée** et la suivante se débloque. Sinon, relisez le texte et réessayez : vous pouvez recommencer autant de fois que nécessaire.
6. Cliquez sur **Jouer** (encadré de la donne d'application) pour mettre la leçon en pratique sur une vraie donne choisie pour elle.

Le bouton **Retour** ramène à la liste des leçons.

---

## 11. Fin de partie et bilan

### 11.1 Gagner

Quand les 52 cartes sont sur les fondations, la partie est gagnée et le **Bilan de la partie** apparaît dans la colonne de droite.

![Une partie gagnée : les quatre fondations sont complètes (52/52)](images/23_victoire.png)

![Le bilan de la partie](images/24_bilan.png)

Le bilan contient :

- le résultat et le niveau ;
- le nombre de **coups**, le **temps**, les **indices** et les **erreurs** ;
- jusqu'à trois **moments clés** : le **meilleur coup**, le **coup le plus coûteux** et le **point de bascule** (le moment où la partie a basculé). Seuls les moments qui existent dans votre partie sont affichés ;
- un **conseil** pour la prochaine partie ;
- le **niveau suggéré** pour la suite.

(La partie de l'image a été jouée en utilisant uniquement l'indice complet : d'où le nombre élevé d'indices, et zéro erreur, puisqu'un coup recommandé par le coach n'est jamais compté comme erreur.)

### 11.2 Abandonner

Si vous êtes bloqué et ne voulez pas continuer, cliquez sur **Abandonner**. La partie est enregistrée comme abandonnée et un bilan s'affiche quand même. Cliquez ensuite sur **Nouvelle donne**.

> 💡 **Conseil :** avant d'abandonner, essayez **Revenir au dernier coup sûr** ou **Recommencer** : rejouer la même donne avec ce que vous avez appris est un excellent exercice.

---

## 12. Statistiques et progression

Cliquez sur **Statistiques** en haut de l'écran.

![Le tableau de bord des statistiques](images/25_statistiques.png)

Vous y trouvez :

- **Parties** jouées et nombre de victoires ;
- **Réussite** : pourcentage de parties gagnées ;
- **Temps moyen** des parties gagnées ;
- **Niveau suggéré** : le niveau que le logiciel vous recommande ;
- **Par niveau** : votre taux de réussite à chaque niveau ;
- **Erreurs les plus fréquentes** : vos mauvaises habitudes, de la plus fréquente à la plus rare. Concentrez-vous sur la première de la liste ;
- **Dernières parties** : résultat, niveau, durée et indices.

### Comment le niveau suggéré évolue

- Il **monte d'un niveau** quand vous gagnez **5 des 6 dernières parties sans utiliser d'indice complet**.
- Il **descend d'un niveau** après **3 abandons de suite**.

Au lancement du logiciel, la donne proposée correspond à ce niveau suggéré (ou au même type de donne que la dernière fois). Vous restez toujours libre de choisir un autre niveau.

---

## 13. Réglages

Cliquez sur **Réglages** en haut de l'écran.

![La fenêtre Réglages](images/20_reglages.png)

| Réglage | Effet |
|---|---|
| **Thème** | **Clair** ou **Sombre**. |
| **Animations** | Désactivez-les si l'ordinateur est lent ou si vous préférez des déplacements instantanés. |
| **Vitesse de démonstration** | De 0,5× (lent) à 2,5× (rapide) pour la lecture automatique de la solution. |
| **Auto-play sécuritaire** | Valeur par défaut de l'option pour les nouvelles donnes. |
| **Mode sans filet par défaut** | Valeur par défaut de l'option pour les nouvelles donnes. |
| **Indice par défaut** | Niveau d'indice donné par le bouton **Indice** et la touche `H` : **Léger**, **Moyen** ou **Complet**. |

Cliquez sur **Enregistrer** pour appliquer, ou **Annuler** pour fermer sans rien changer.

Voici le même jeu en thème **sombre**, plus reposant le soir :

![FreeCell Coach en thème sombre](images/27_theme_sombre.png)

---

## 14. Copier et importer une position

Cette fonction permet de sauvegarder une position précise pour la rejouer plus tard, ou de l'envoyer à quelqu'un.

### 14.1 Copier la position actuelle

1. Cliquez sur l'onglet **Analyse** (panneau de droite).
2. Cliquez sur **Copier la position**.
3. Le message « Position copiée » confirme la copie. La position est maintenant dans le **presse-papiers** de Windows, sous forme d'un texte. (Si la copie automatique n'est pas possible, une fenêtre affiche le texte déjà sélectionné : faites `Ctrl` + `C` pour le copier.)
4. Ouvrez le **Bloc-notes** (tapez « Bloc-notes » dans la recherche de Windows), puis faites `Ctrl` + `V` pour coller le texte, et enregistrez le fichier (par exemple `position-difficile.txt`).

### 14.2 Rejouer une position copiée

![Onglet Importer de la fenêtre Nouvelle donne](images/16_nouvelle_donne_importer.png)

1. Ouvrez votre fichier dans le Bloc-notes, sélectionnez tout le texte (`Ctrl` + `A`) et copiez-le (`Ctrl` + `C`).
2. Dans FreeCell Coach, cliquez sur **Nouvelle donne**, puis sur l'onglet **Importer**.
3. Cliquez dans la case **Position à importer** et collez le texte (`Ctrl` + `V`).
4. Cliquez sur **Vérifier et jouer**.

Le logiciel vérifie la position avant de la lancer :

- la position doit contenir les **52 cartes** (sur le plateau et dans les fondations) ;
- une position **prouvée impossible à gagner** est refusée ;
- si le logiciel n'arrive pas à conclure à temps, il vous propose le bouton **« Jouer quand même (solvabilité incertaine) »**. Dans ce cas, l'alerte de point de non-retour reste éteinte tant que la position n'est pas tranchée.

---

## 15. Programme d'entraînement pour devenir expert

Voici une méthode progressive. Avancez à votre rythme : passez à l'étape suivante quand l'objectif est atteint.

| Étape | Quoi faire | Objectif pour passer à la suite |
|---|---|---|
| **1. Découverte** | Leçons 1 et 2. Donnes de niveau 1. Indices autorisés, même complets. | Gagner 3 parties de niveau 1. |
| **2. Autonomie** | Leçons 3 et 4. Niveau 1 puis 2. N'utilisez plus que les indices **léger** et **moyen**. | Gagner 5 parties sur 6 sans indice complet (le logiciel vous fera alors monter de niveau). |
| **3. Lecture de la donne** | Leçons 5 et 6. Niveau 2 puis 3. Avant chaque partie, lisez le plan de jeu et repérez les As et les 2 **avant** le premier coup. | Moins de 2 erreurs par partie en moyenne. |
| **4. Gestion des ressources** | Leçons 7 et 8. Niveau 3 puis 4. Relisez le **Journal** après chaque partie perdue. | Plus aucun point de non-retour sur 5 parties de suite. |
| **5. Jeu sans filet** | Leçon 9. Niveaux 4 et 5 en **mode sans filet**. | Gagner des donnes de niveau 5 sans aide. |
| **6. Expert** | Donnes à **3**, puis **2** cellules. Défi ultime : 1 cellule. | Gagner régulièrement avec 2 cellules. |

### Les cinq habitudes des bons joueurs

1. **Lire avant de jouer.** Repérez les As et les 2, et comptez les cartes qui les recouvrent.
2. **Une cellule est un prêt, pas un rangement.** Avant de mettre une carte en cellule, sachez comment elle en ressortira.
3. **Vider une colonne vaut de l'or.** Visez les colonnes courtes en début de partie.
4. **Méfiez-vous des Rois.** Un Roi ne peut aller que dans une cellule ou une colonne vide. Gardez une colonne vide pour lui.
5. **Ne vous précipitez pas vers les fondations.** Une carte montée trop tôt peut manquer comme support pour une autre. Laissez l'auto-play faire le travail sûr.

---

## 16. Dépannage (questions fréquentes)

**Le programme ne démarre pas du tout.**
- Vérifiez que vous lancez `FreeCellCoach.exe` depuis le dossier `FreeCellCoach` **complet** (voir 2.1).
- Si l'écran bleu « Windows a protégé votre ordinateur » apparaît, cliquez sur **Informations complémentaires** puis **Exécuter quand même**.
- Si votre antivirus bloque le programme, ajoutez le dossier `FreeCellCoach` à ses exceptions (ce message vient du fait que le programme n'est pas signé numériquement).

**Je double-clique sur le programme mais aucune nouvelle fenêtre ne s'ouvre.**
C'est normal s'il est déjà ouvert : la fenêtre existante revient au premier plan. Regardez dans la barre des tâches, en bas de l'écran.

**Un message parle de WebView2.**
Voir [section 2.4](#24-si-un-message-parle-de--webview2-).

**« Impossible de lancer la donne ».**
Le réservoir de donnes de ce niveau (ou de cette variante de cellules) est peut-être vide pour le moment. Attendez une minute, ou choisissez un autre niveau. Le logiciel continue de préparer des donnes en arrière-plan tant qu'il est ouvert.

**La vérification affiche souvent « Analyse incertaine ».**
Ce n'est pas une erreur : la position est complexe et le logiciel n'a pas eu le temps de conclure. Continuez, demandez un indice, ou revenez au dernier coup sûr.

**Une carte refuse de bouger.**
- Seule la carte du **bas** d'une colonne est libre.
- Sur une colonne, il faut une valeur **juste au-dessus** et une couleur **opposée**.
- Pour une suite de cartes, vérifiez la capacité de supermove dans l'onglet **Analyse** : vous n'avez peut-être pas assez de cellules ou de colonnes vides.

**Je veux repartir de zéro (effacer mes statistiques).**
1. Fermez FreeCell Coach.
2. Ouvrez le dossier de données (`Windows` + `R`, tapez `%APPDATA%\FreeCellCoach`, `Entrée`).
3. Renommez le fichier `freecell.db` en `freecell-ancien.db` (clic droit → **Renommer**). Ne le supprimez pas : vous pourrez le remettre en lui redonnant son nom.
4. Relancez FreeCell Coach : une base neuve est créée.

**À quoi servent les fichiers `freecell.db.bak-…` dans le dossier de données ?**
Ce sont des **sauvegardes automatiques**, créées avant chaque mise à jour du logiciel qui modifie la base. Les trois plus récentes sont conservées. En cas de problème après une mise à jour, renommez la sauvegarde la plus récente en `freecell.db` (après avoir fermé le jeu).

**Un message dit que la base a été « créée par une version plus récente ».**
Vous utilisez une version plus ancienne du logiciel que celle qui a créé vos données. Installez la dernière version de FreeCell Coach. Vos données n'ont pas été modifiées.

**Le jeu est lent sur mon ordinateur.**
Dans **Réglages**, désactivez les **Animations**.

**Mes données sont-elles envoyées sur Internet ?**
Non. Tout reste sur votre ordinateur. (Seule une option avancée et désactivée par défaut, la narration par intelligence artificielle, utilise Internet.)

---

## 17. Glossaire

| Terme | Définition |
|---|---|
| **As** | La carte de valeur 1, la première à monter sur une fondation. |
| **Auto-play** | Montée automatique des cartes sur les fondations quand c'est sans risque. |
| **Carte basse** | As, 2 ou 3 : cartes à libérer en priorité. |
| **Carte bloquante** | Carte haute posée sur une carte basse, qu'il faut déplacer pour dégager celle-ci. |
| **Cellule libre** | Case de rangement temporaire pour une seule carte (4 cases en jeu standard). |
| **Coach** | La partie du logiciel qui analyse, conseille et explique. |
| **Colonne** | Une des huit piles de cartes du plateau. |
| **Colonne vide** | Colonne sans aucune carte ; elle accepte n'importe quelle carte. |
| **Couleur** | Rouge (♥ ♦) ou noire (♠ ♣). Désigne aussi la famille : cœur, carreau, pique, trèfle. |
| **Démonstration** | Lecture coup par coup d'une solution, sans toucher à votre partie. |
| **Donne** | Une distribution des 52 cartes, c'est-à-dire une partie. |
| **Donne Microsoft** | Donne numérotée identique à celle du FreeCell de Windows. |
| **Fondation** | Pile d'arrivée d'une couleur, de l'As au Roi. |
| **Graine** | Numéro qui permet de recréer exactement une donne aléatoire. |
| **Indice** | Aide du coach : léger (où regarder), moyen (le principe) ou complet (le coup exact). |
| **Mode sans filet** | Partie sans alerte ni vérification ; le bilan arrive à la fin. |
| **Point de non-retour** | Moment où la partie est devenue impossible à gagner, prouvé par le logiciel. |
| **Dernier coup sûr** | Dernière position dont on sait qu'elle était encore gagnable. |
| **Réservoir** | Stock de donnes déjà vérifiées, prêtes à jouer. |
| **Séquence** | Suite de cartes de valeurs descendantes et de couleurs alternées (ex. 9♠ 8♥ 7♣). |
| **Solveur** | Programme qui cherche une solution ; il vérifie toutes les donnes avant de vous les proposer. |
| **Supermove** | Déplacement d'une séquence de plusieurs cartes en un seul geste. |

---

## 18. Aide-mémoire

### Raccourcis clavier

| Touche(s) | Action |
|---|---|
| `Ctrl` + `Z` | Annuler le dernier coup |
| `Ctrl` + `Y` (ou `Ctrl` + `Maj` + `Z`) | Rétablir le coup annulé |
| `H` | Demander un indice (niveau choisi dans les Réglages) |
| `N` | Ouvrir la fenêtre Nouvelle donne |
| `Échap` | Fermer une fenêtre, quitter la démonstration ou annuler une sélection |
| `←` / `→` | Coup précédent / suivant pendant la démonstration |

### Souris

| Geste | Action |
|---|---|
| Clic sur une carte, puis clic sur une destination | Déplacer la carte |
| Glisser-déposer | Déplacer la carte ou la séquence |
| Double-clic sur une carte | Jouer automatiquement le meilleur déplacement de cette carte |
| Molette | Faire défiler l'écran |

### Où poser une carte ?

| Destination | Condition |
|---|---|
| Sur une colonne | Valeur juste au-dessus **et** couleur opposée |
| Colonne vide | Toujours permis |
| Cellule libre vide | Toujours permis (une carte par cellule) |
| Fondation | Carte suivante de la même famille (As, puis 2, puis 3…) |

---

## 19. Annexe : lancement pour développeur

Cette annexe ne concerne que les personnes qui lancent le logiciel à partir de son code source Python (dossier du projet), et non la version `FreeCellCoach.exe`.

Dans **PowerShell**, depuis le dossier du projet :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python desktop.py
```

- `python desktop.py` ouvre la fenêtre du jeu (même affichage que l'exécutable). Les données vont dans `%APPDATA%\FreeCellCoach`.
- `python app.py` lance le mode navigateur : ouvrez ensuite <http://127.0.0.1:5000>. Les données restent alors dans le dossier `data\` du projet. Arrêtez le serveur avec `Ctrl` + `C` dans PowerShell.
- Si le port 5000 est occupé : `$env:FREECELL_PORT=5050` puis `python app.py`, et ouvrez <http://127.0.0.1:5050>.
- Pour fabriquer l'exécutable : `.\build.ps1`. Le résultat se trouve dans `dist\FreeCellCoach\`.

Les détails techniques (architecture, solveur, calcul de la difficulté, migrations de la base) sont dans le fichier `README.md` du projet.
