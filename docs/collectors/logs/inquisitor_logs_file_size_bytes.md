# inquisitor_logs_file_size_bytes

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | `file` |
| Anomalie | non |
| Alerte | `InquisitorLogTruncated` (critical) |
| Option | `watch_logs` |

## Ce qu'elle mesure

Le collecteur fait un `lstat` sur chaque chemin de `watch_logs`, globs compris, et expose la taille brute en octets du fichier. Par défaut il s'agit de `/var/log/wtmp` et `/var/log/btmp`, les fichiers de comptabilité des connexions, la première chose qu'un intrus taille. Les valeurs du label `file` sont bornées par `watch_logs` : il y a une série par fichier surveillé, pas une par fichier de `/var/log`.

Cette valeur n'est pas anormale en soi : elle monte à chaque écriture. C'est sa variation dans le temps qui compte, et c'est la règle d'alerting qui la calcule, le collecteur ne gardant aucun état entre deux runs.

## Alerte associée

`InquisitorLogTruncated`, sévérité `critical`, sans `for` : une troncature est instantanée et ne se répare pas en attendant.

```promql
delta(inquisitor_logs_file_size_bytes[15m]) < 0
  and changes(inquisitor_logs_file_inode[15m]) == 0
```

La règle croise deux séries. Une taille qui baisse pendant que l'inode ne bouge pas, c'est un fichier tronqué sur place. Une taille remise à zéro avec un inode neuf, c'est une rotation ordinaire, et la règle ne se déclenche pas.

## Trouver la source

```bash
grep inquisitor_logs_file_size_bytes \
    /var/lib/prometheus/node-exporter/inquisitor_logs.prom
stat /var/log/wtmp /var/log/btmp
journalctl -u inquisitor@slow.service --since -1h
```

Le `.prom` donne la taille telle que l'agent l'a écrite, et le nom exact du fichier concerné. `stat` donne la taille et l'inode courants, à comparer avec la série. Le journal du tier `slow` indique si le fichier est devenu illisible entre-temps.

## Faux positif

Une rotation logrotate remet la taille à zéro. Ce n'est pas un faux positif de la métrique, qui n'expose qu'une valeur brute, mais c'en est un pour toute requête qui regarde la taille sans vérifier `inquisitor_logs_file_inode` en même temps.
