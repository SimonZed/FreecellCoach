"""Tous les textes affichés par l'application, en français.

Ce module est le point unique de traduction : l'interface, le coach et les
messages d'erreur y puisent leurs chaînes. Les clés sont sémantiques et
stables ; seul le dictionnaire ``TEXTS`` devra être dupliqué pour une autre
langue.
"""

from __future__ import annotations

TEXTS: dict[str, str] = {
    # --- Interface générale ------------------------------------------
    "app.name": "FreeCell Coach",
    "app.tagline": "Apprenez, jouez, progressez.",
    "ui.new_deal": "Nouvelle donne",
    "ui.deal_number": "N° Microsoft",
    "ui.random_seed": "Graine aléatoire",
    "ui.level": "Niveau",
    "ui.play": "Jouer",
    "ui.cancel": "Annuler",
    "ui.close": "Fermer",
    "ui.undo": "Annuler",
    "ui.redo": "Rétablir",
    "ui.hint": "Indice",
    "ui.restart": "Recommencer",
    "ui.solution": "Solution",
    "ui.stats": "Statistiques",
    "ui.lessons": "Leçons",
    "ui.settings": "Réglages",
    "ui.plan": "Plan de jeu",
    "ui.analysis": "Analyse",
    "ui.coach": "Coach",
    "ui.freecells": "Cellules libres",
    "ui.foundations": "Fondations",
    "ui.columns": "Colonnes",
    "ui.deal": "Donne",
    "ui.moves": "Coups",
    "ui.time": "Temps",
    "ui.hints_used": "Indices",
    "ui.errors": "Erreurs",
    "ui.level_short": "Niv.",
    "ui.new_game": "Nouvelle partie",
    "ui.demonstration": "Démonstration",
    "ui.next": "Suivant",
    "ui.previous": "Précédent",
    "ui.stop": "Arrêter",
    "ui.play_solution": "Rejouer la solution",
    "ui.import_export": "Importer / exporter",
    "ui.copy": "Copier",
    "ui.import": "Importer",
    "ui.export": "Exporter",
    "ui.no_net": "Mode sans filet",
    "ui.animations": "Animations",
    "ui.speed": "Vitesse",
    "ui.theme": "Thème",
    "ui.language": "Langue",
    "ui.back": "Retour",
    "ui.continue": "Continuer",
    "ui.choose": "Choisir",
    "ui.loading": "Chargement…",
    "ui.error": "Erreur",
    "ui.win": "Partie gagnée !",
    "ui.lose": "Partie perdue",
    "ui.deal_won": "Félicitations, cette donne est résolue.",
    "ui.auto_play_on": "Auto-play sécuritaire",
    "ui.hint_light": "Indice léger",
    "ui.hint_medium": "Indice moyen",
    "ui.hint_full": "Indice complet",
    "ui.ask_hint": "Demander un indice",
    "ui.why": "Pourquoi ?",
    "ui.last_safe": "Revenir au dernier coup sûr",
    "ui.new_deal_level": "Donne de niveau {level}",
    "ui.ms_deal": "Donne Microsoft n° {number}",
    "ui.random_deal": "Donne aléatoire (graine {seed})",
    "ui.solution_step": "Coup {current} sur {total}",
    "ui.analysis_pending": "Analyse en cours…",
    "ui.position_safe": "Position encore gagnable.",
    "ui.position_unknown": "Analyse non concluante (délai dépassé).",
    "ui.position_lost": "Position insoluble : aucun retour possible.",
    "ui.saved": "Enregistré.",
    "ui.deal_rejected": "Donne insoluble ou non résolue dans le délai : elle a été remplacée.",
    "level.1": "Débutant",
    "level.2": "Intermédiaire",
    "level.3": "Confirmé",
    "level.4": "Avancé",
    "level.5": "Expert",
    "level.desc.1": "Cartes basses accessibles, rythme tranquille.",
    "level.desc.2": "Quelques manœuvres pour débloquer la donne.",
    "level.desc.3": "Planification et économie des cellules.",
    "level.desc.4": "Cartes basses profondes, ressources comptées.",
    "level.desc.5": "Ressources rares et effort de recherche élevé.",

    # --- Étiquettes pédagogiques -------------------------------------
    "label.LIBERE_CARTE_BASSE": "Libérer une carte basse",
    "label.VIDE_COLONNE": "Vider une colonne",
    "label.CONSTRUIT_SEQUENCE": "Construire une séquence",
    "label.LIBERE_CELLULE": "Libérer une cellule",
    "label.PLACE_ROI": "Placer un roi",
    "label.FONDATION": "Monter en fondation",
    "label.PREPARATION": "Préparation",
    "label.SUPERMOVE": "Supermove",
    "label.AUTOPLAY": "Auto-play",
    "label.EVITE_CELLULE": "Économiser une cellule",
    "label.FONDATION_RISQUE": "Fondation manuelle",

    # --- Explications de coups ---------------------------------------
    "explain.FONDATION": "Le {card} monte en fondation sans risque.",
    "explain.FONDATION_RISQUE": "Le {card} monte en fondation : montée manuelle, vérifiez qu'il n'était pas utile en jeu.",
    "explain.LIBERE_CARTE_BASSE": "Libère le {low_card} qui était enterré{above_phrase}.",
    "explain.LIBERE_CARTE_BASSE_GENERIC": "Libère une carte basse qui était enterrée.",
    "explain.LIBERE_CARTE_BASSE_SAFE": "Met {card} à l'abri en attendant l'{ace}.",
    "explain.LIBERE_CARTE_BASSE_SAFE_ACE": "Met l'{card} à l'abri.",
    "explain.VIDE_COLONNE": "Vide la colonne {column} : une colonne libre double la capacité de déplacement.",
    "explain.CONSTRUIT_SEQUENCE": "Prolonge la séquence {sequence}.",
    "explain.LIBERE_CELLULE": "Récupère une cellule libre en replaçant le {card} sur le plateau.",
    "explain.PLACE_ROI": "Un roi dans une colonne vide démarre une séquence durable.",
    "explain.PREPARATION": "Prépare une manœuvre en plusieurs coups.",
    "explain.SUPERMOVE": "{count} cartes déplacées d'un seul coup (capacité actuelle : {capacity}).",
    "explain.EVITE_CELLULE": "Déplace la carte directement sur une colonne, sans consommer de cellule libre.",
    "explain.AUTOPLAY": "Montée automatique sûre : aucun risque de blocage.",
    "explain.DEFAULT": "Coup utile pour débloquer la position.",
    "explain.above": " ({count} cartes au-dessus)",
    "explain.above_one": " (1 carte au-dessus)",

    # --- Plan global --------------------------------------------------
    "plan.title": "Plan de jeu",
    "plan.priority_low": "Priorité : libérer le {card} ({where}, {above} cartes au-dessus).",
    "plan.priority_low_one": "Priorité : libérer le {card} ({where}, 1 carte au-dessus).",
    "plan.priority_low_short": "Priorité : libérer le {card} ({where}).",
    "plan.column_empty": "La colonne {column} peut être vidée en {moves} coups : une colonne vide vaut plus que deux cellules.",
    "plan.column_empty_one": "La colonne {column} peut être vidée en 1 coup : une colonne vide vaut plus que deux cellules.",
    "plan.blocked_low": "Attention : le {card} est sous le {blocker} en colonne {column}.",
    "plan.king": "Le {card} n'est pas au fond de la colonne {column} : gardez une colonne vide pour lui.",
    "plan.king_cell": "Le {card} occupe une cellule libre : il lui faut une colonne vide.",
    "plan.supermove": "Capacité actuelle : {capacity} cartes par supermove (1 + cellules vides) × 2^colonnes vides.",
    "plan.supermove_one": "Capacité actuelle : 1 carte par déplacement (1 + cellules vides) × 2^colonnes vides.",
    "plan.freecell_economy": "Économisez les cellules libres : chaque carte en cellule doit ressortir tôt ou tard.",
    "plan.foundation": "Les As et les 2 montent automatiquement ; ne les bloquez pas sous des cartes hautes.",
    "plan.no_ace": "Les As restants sont enterrés : dégagez les cartes qui les recouvrent.",
    "plan.sequence": "La séquence {sequence} en colonne {column} est déjà prête à être déplacée.",
    "plan.more": "… et {count} autre(s) point(s) d'attention.",
    "plan.summary": "Cartes basses : {aces} As, {twos} 2 · {empty_columns} colonne(s) vide(s) · {empty_cells} cellule(s) libre(s).",

    # --- Analyse / erreurs -------------------------------------------
    "mistake.WASTED_REVERSE": "Ce coup annule le précédent : vous venez de perdre un coup.",
    "mistake.WASTED_REVERSE.title": "Coup gaspillé",
    "mistake.WASTED_FREECELL": "Cette carte pouvait se poser sur une colonne : la cellule libre est utilisée inutilement.",
    "mistake.WASTED_FREECELL.title": "Cellule gaspillée",
    "mistake.CELL_COST": "La position consomme une ressource (cellule ou colonne) sans progresser vers les fondations.",
    "mistake.CELL_COST.title": "Coût en ressources",
    "mistake.UNSAFE_FOUNDATION": "Montée en fondation non automatique : elle peut retirer une carte utile au jeu.",
    "mistake.UNSAFE_FOUNDATION.title": "Fondation risquée",
    "mistake.POINT_OF_NO_RETURN": "Position insoluble : aucun enchaînement ne permet plus de gagner. Revenez au dernier coup sûr.",
    "mistake.POINT_OF_NO_RETURN.title": "Point de non-retour",
    "mistake.IMPROBABLE": "Le solveur n'a pas trouvé de solution dans le délai imparti : la position est peut-être perdue, mais ce n'est pas prouvé.",
    "mistake.IMPROBABLE.title": "Position douteuse",
    "mistake.UNKNOWN": "Le solveur n'a pas conclu dans le délai. Ce n'est pas une preuve d'insolubilité ; vous pouvez continuer ou demander un indice.",
    "mistake.UNKNOWN.title": "Analyse incertaine",
    "mistake.SAFE.title": "Coup sûr",
    "mistake.SAFE": "Aucun problème détecté sur ce coup.",
    "mistake.NO_NET": "Mode sans filet : aucune alerte pendant la partie, bilan à la fin.",

    # --- Fin de partie ------------------------------------------------
    "summary.title": "Bilan de la partie",
    "summary.moves": "Coups joués : {moves}",
    "summary.solution": "Solution de référence : {solution} coups",
    "summary.time": "Temps : {time}",
    "summary.hints": "Indices utilisés : {hints}",
    "summary.errors": "Erreurs signalées : {errors}",
    "summary.best": "Meilleur coup : {move}",
    "summary.worst": "Coup le plus coûteux : {move}",
    "summary.turning": "Point de bascule : coup {move}",
    "summary.lesson": "À retravailler : {lesson}",

    # --- Leçons -------------------------------------------------------
    "lessons.title": "Parcours d'apprentissage",
    "lessons.locked": "Terminez la leçon précédente pour débloquer celle-ci.",
    "lessons.unlocked": "Disponible",
    "lessons.completed": "Terminée",
    "lessons.start": "Commencer",
    "lessons.review": "Revoir",
    "lessons.exercise": "Exercice",
    "lessons.application": "Donne d'application",
    "lessons.quiz": "Question",
    "lessons.correct": "Bonne réponse !",
    "lessons.incorrect": "Pas tout à fait. Réessayez.",

    # --- Statistiques -------------------------------------------------
    "stats.title": "Tableau de bord",
    "stats.games": "Parties jouées",
    "stats.win_rate": "Taux de victoire",
    "stats.avg_time": "Temps moyen",
    "stats.hints_per_game": "Indices par partie",
    "stats.common_errors": "Erreurs les plus fréquentes",
    "stats.suggested_level": "Niveau suggéré",
    "stats.by_level": "Par niveau",
    "stats.no_data": "Aucune partie enregistrée pour le moment.",
    "stats.suggestion_up": "Vous progressez : niveau {level} suggéré.",
    "stats.suggestion_down": "Reprenez confiance : niveau {level} suggéré.",

    # --- Divers -------------------------------------------------------
    "error.invalid_move": "Coup illégal.",
    "error.invalid_state": "Position invalide.",
    "error.deal_not_found": "Donne introuvable.",
    "error.solver_unavailable": "Le solveur n'est pas disponible.",
    "error.network": "Impossible de joindre le serveur local.",
}


def t(key: str, **kwargs: object) -> str:
    """Renvoie un texte français formaté.

    Une clé absente renvoie la clé elle-même afin de ne jamais casser
    l'interface, tout en rendant le manque visible.
    """
    template = TEXTS.get(key, key)
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError, ValueError):
        return template


def label_text(label: str) -> str:
    """Libellé français d'une étiquette du coach."""
    return t(f"label.{label}")


__all__ = ["TEXTS", "label_text", "t"]
