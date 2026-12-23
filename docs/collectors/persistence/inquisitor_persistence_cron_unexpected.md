# inquisitor_persistence_cron_unexpected

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorPersistenceChanged` (warning) |
| Option | `cron_paths` et `max_hash_bytes` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre d'entrées cron apparues depuis la capture de la baseline. Le suivi
se faisant par `chemin:empreinte`, un fichier ajouté et un fichier modifié
comptent tous les deux. La série n'est émise qu'une fois la baseline
capturée. Toute valeur supérieure à zéro est anormale : la crontab reste la
persistance la plus utilisée, et `/etc/cron.d` est rarement relu.

## Alerte associée

`InquisitorPersistenceChanged`, sévérité `warning`, sans `for` : un point
d'entrée d'exécution ajouté ne redevient pas normal avec le temps.

```promql
inquisitor_persistence_units_unexpected > 0
  or inquisitor_persistence_cron_unexpected > 0
  or inquisitor_persistence_shell_init_changed > 0
  or inquisitor_persistence_boot_hooks_changed > 0
  or inquisitor_persistence_user_units_unexpected > 0
```

Elle couvre cinq séries : interrogez chacune pour savoir laquelle a
déclenché.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep cron_jobs
ls -l /etc/crontab /etc/cron.d/ /var/spool/cron/crontabs/
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
```

Le journal nomme les entrées absentes de la baseline, au plus 20 par run : il
donne le chemin du fichier cron à ouvrir. Le `ls` confirme sa date de
modification. La baseline, clé `cron_jobs`, donne les empreintes de référence.

## Faux positif

Ajouter une tâche cron, ou installer un paquet qui en dépose une dans
`/etc/cron.d`, fait monter ce compteur. Une fois l'entrée jugée légitime,
recapturez la baseline : `inquisitor baseline --collector persistence`.
