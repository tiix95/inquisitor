# inquisitor_logs_journal_files

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `journal_dir` |

## Ce qu'elle mesure

Nombre de fichiers `*.journal*` trouvés récursivement sous `journal_dir`, `/var/log/journal` par défaut. C'est un simple comptage de fichiers : la métrique est produite même quand `journalctl` est absent de l'hôte.

Une valeur à 0 signifie qu'aucun journal persistant n'est stocké, donc que journald tourne en mémoire volatile ou que le répertoire a été vidé. Une chute brutale du nombre de fichiers accompagne un vacuum. Croisée avec `inquisitor_logs_journal_disk_usage_bytes`, elle dit si le journal a maigri par suppression de fichiers entiers.

## Alerte associée

Aucune règle dédiée et aucun drapeau d'anomalie : la métrique est contextuelle. Elle sert à interpréter une variation de l'occupation disque ou un `inquisitor_logs_journal_vacuum_recent` non nul.

## Trouver la source

```bash
ls -l /var/log/journal/*/
journalctl --disk-usage
journalctl -u inquisitor@slow.service --since -1h
```

Le listing montre les fichiers réellement présents et leur date, donc ce qui a été supprimé récemment. `journalctl --disk-usage` donne l'occupation correspondante. Le journal du tier `slow` confirme que le collecteur a bien tourné depuis la variation.

## Faux positif

Aucun faux positif connu. Sur un hôte configuré en `Storage=volatile`, la valeur reste légitimement à 0 : pointez `journal_dir` ailleurs ou ignorez la série.
