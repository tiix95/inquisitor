# inquisitor_logs_world_writable_logs

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorAnomalyReported` (info) |
| Option | `log_dir`, `max_scan_entries` |

## Ce qu'elle mesure

Nombre de fichiers sous `log_dir` (`/var/log` par défaut) dont le bit `o+w` est positionné. Le collecteur parcourt le répertoire, avec un `lstat` sur chaque entrée, et s'arrête après `max_scan_entries` fichiers visités, 20000 par défaut. Les liens symboliques sont exclus du compte.

Toute valeur non nulle est anormale. Un journal inscriptible par tous peut être réécrit depuis n'importe quel compte de la machine, sans passer par root : l'attaquant n'a plus besoin de privilèges pour effacer ses traces. Le nom du fichier n'est pas dans la métrique, il faut aller le chercher sur l'hôte.

## Alerte associée

Aucune règle dédiée ne couvre cette métrique. Elle porte le drapeau d'anomalie, elle est donc comptée dans `inquisitor_collector_anomalies{collector="logs"}` et reprise par le filet `InquisitorAnomalyReported`, sévérité `info`, `for: 30m`.

```promql
inquisitor_collector_anomalies > 0
```

## Trouver la source

```bash
find /var/log -type f -perm -o+w
journalctl -u inquisitor@slow.service --since -1h | grep 'log directory'
```

La première commande refait la lecture de l'agent et nomme les fichiers en cause : c'est la seule façon d'obtenir la liste. Le journal du tier `slow` signale en `warning` si le parcours a été arrêté par le plafond, ou si `log_dir` est absent. Remplacez `/var/log` par la valeur de `log_dir` si vous l'avez changée.

## Faux positif

Un parcours tronqué, quand le plafond `max_scan_entries` est atteint, rend le compte partiel : il est alors sous-estimé, jamais surestimé. Le fait est journalisé en `warning` mais aucune métrique ne le signale. Relevez `max_scan_entries` sur un hôte qui stocke beaucoup de fichiers sous `/var/log`.
