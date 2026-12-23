# inquisitor_persistence_unit_files_total

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `unit_dirs` et `max_hash_bytes` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre de fichiers d'unité système suivis : tous les fichiers réguliers
trouvés récursivement sous chaque répertoire de `unit_dirs`, soit par défaut
`/etc/systemd/system` et `/run/systemd/system`. Chaque fichier est haché et
suivi sous la forme `chemin:empreinte`, donc l'édition d'un fichier ne change
pas ce total mais fait monter `unit_files_changed`. Au-delà de
`max_hash_bytes`, une entrée est suivie par `chemin:taille:mtime`. C'est un
inventaire, aucune valeur n'est anormale en soi.

## Alerte associée

Aucune règle ne cible cette série, et elle ne porte pas le drapeau
d'anomalie : elle est purement contextuelle. Le constat est porté par
[`inquisitor_persistence_unit_files_changed`](inquisitor_persistence_unit_files_changed.md).

## Trouver la source

```bash
find /etc/systemd/system /run/systemd/system -type f | wc -l
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
inquisitor --verbose show --collector persistence
```

Le `find` reproduit le parcours de l'agent ; adaptez-le si `unit_dirs` a été
modifié. La baseline, clé `unit_files`, liste les entrées
`chemin:empreinte` de référence. `show` rejoue le collecteur sans écrire de
`.prom` ni toucher à la baseline.

## Faux positif

Aucun faux positif connu : la série n'expose qu'un inventaire brut.
