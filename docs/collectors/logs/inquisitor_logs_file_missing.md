# inquisitor_logs_file_missing

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorAnomalyReported` (info) |
| Option | `watch_logs` |

## Ce qu'elle mesure

Nombre de chemins de `watch_logs` dont le `lstat` a échoué : fichier absent, ou présent mais illisible par l'agent. La valeur est à 0 sur un hôte sain, puisque les fichiers surveillés par défaut (`/var/log/wtmp`, `/var/log/btmp`) existent sur tout hôte Debian.

Toute valeur non nulle est anormale. Un fichier de comptabilité de connexions qui disparaît est la forme la plus brutale de l'effacement de traces : plus besoin de tronquer si l'on supprime. Le nom du fichier concerné n'est pas dans la métrique, il est journalisé.

## Alerte associée

Aucune règle dédiée ne couvre cette métrique. Elle porte le drapeau d'anomalie, elle est donc comptée dans `inquisitor_collector_anomalies{collector="logs"}` et reprise par le filet `InquisitorAnomalyReported`, sévérité `info`, `for: 30m`. Ce délai évite d'alerter sur une anomalie qui disparaît au run suivant.

```promql
inquisitor_collector_anomalies > 0
```

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep 'watched log file'
grep inquisitor_logs_file_missing \
    /var/lib/prometheus/node-exporter/inquisitor_logs.prom
ls -l /var/log/wtmp /var/log/btmp
```

Le journal nomme chaque fichier manquant ou illisible, en `warning` : c'est la seule source du nom. Le `.prom` confirme le compte au dernier run. Le listing dit si le fichier est absent ou seulement inaccessible à l'agent.

## Faux positif

Sur un hôte journald seul, ajouter `auth.log`, `syslog`, `kern.log` ou `daemon.log` à `watch_logs` laisse la métrique en permanence non nulle : ces fichiers n'existent jamais sans rsyslog. Ne les mettez dans `watch_logs` que sur les hôtes qui font tourner rsyslog. Le collecteur ne tient aucune baseline, il ne peut pas distinguer « n'a jamais existé » de « supprimé ».
