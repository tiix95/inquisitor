# inquisitor_logs_file_inode

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | `file` |
| Anomalie | non |
| Alerte | `InquisitorLogTruncated` (critical) |
| Option | `watch_logs` |

## Ce qu'elle mesure

Le collecteur fait un `lstat` sur chaque chemin de `watch_logs` et expose le numéro d'inode du fichier. Les valeurs du label `file` sont bornées par `watch_logs` : une série par fichier surveillé.

L'inode change quand le fichier est remplacé, donc à chaque rotation. Il reste identique quand le fichier est réécrit ou vidé sur place. Seul, cet inode ne dit rien ; c'est le témoin qui permet de distinguer une rotation légitime d'une troncature, et c'est pour cela qu'il est exposé.

## Alerte associée

`InquisitorLogTruncated`, sévérité `critical`, sans `for` : une troncature est instantanée et ne se répare pas en attendant.

```promql
delta(inquisitor_logs_file_size_bytes[15m]) < 0
  and changes(inquisitor_logs_file_inode[15m]) == 0
```

C'est le second membre de la règle. `changes(...) == 0` dit que le fichier n'a pas été remplacé pendant que sa taille baissait : le contenu a bien été effacé, pas archivé.

## Trouver la source

```bash
grep inquisitor_logs_file_inode \
    /var/lib/prometheus/node-exporter/inquisitor_logs.prom
stat -c '%n %i %s' /var/log/wtmp /var/log/btmp
ls -l /var/log/wtmp*
```

Le `.prom` donne l'inode tel que l'agent l'a mesuré au dernier run. `stat` donne l'inode et la taille courants, à comparer. Le listing montre si une archive de rotation est apparue à côté du fichier, ce qui expliquerait un inode neuf.

## Faux positif

Une rotation logrotate change l'inode à chaque passage, c'est le fonctionnement attendu. La métrique ne porte pas le drapeau d'anomalie et un changement d'inode seul ne déclenche rien.
