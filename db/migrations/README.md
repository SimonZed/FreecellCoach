# Migrations SQLite

Le schéma de base est `db/schema.sql` et correspond à **`PRAGMA user_version = 1`**.
Les évolutions suivantes se placent dans ce dossier.

## Nommer une migration

```text
002_ajout_colonne_exemple.sql
003_creation_index_exemple.sql
004_...
```

- Les trois premiers chiffres sont la version cible, dans l'ordre croissant.
- Le préfixe `001_` n'est pas utilisé : la version 1 est le schéma de base.
- Un fichier ne doit pas contenir `BEGIN` ni `COMMIT` : le migrateur ouvre et
  ferme lui-même la transaction et met à jour `PRAGMA user_version` dans la
  même transaction.
- Les instructions doivent être idempotentes autant que possible
  (`CREATE INDEX IF NOT EXISTS`, etc.) même si un fichier n'est normalement
  appliqué qu'une fois.

## Exemple

```sql
-- db/migrations/002_ajout_colonne_exemple.sql
ALTER TABLE deals ADD COLUMN exemple TEXT;
```

## Déroulement au démarrage

`Database.init_schema()` appelle `db/migrator.py` :

1. lit `PRAGMA user_version` ;
2. refuse la base sans aucune écriture si sa version est supérieure à celle
   connue par l'application ;
3. sauvegarde la base dans `%APPDATA%\FreeCellCoach` avant toute migration
   (`freecell.db.bak-AAAAMMJJ-HHMMSS`), en conservant les 3 dernières ;
4. applique le schéma de base puis chaque migration manquante, une par
   transaction ;
5. ne valide la version d'une migration que si tout son SQL a réussi.

Une erreur dans une migration annule son contenu et laisse la version
précédente intacte. La sauvegarde reste disponible.

## Tester une migration

Créer une base de test en version 1, puis appeler :

```python
from pathlib import Path
from db.migrator import migrate

result = migrate(
    Path("ma-base-test.db"),
    backup_dir=Path("sauvegardes-test"),
    migrations_dir=Path("db/migrations"),
)
```

Les tests automatisés couvrent aussi une migration volontairement en échec
pour vérifier le rollback et l'intégrité de la sauvegarde.
