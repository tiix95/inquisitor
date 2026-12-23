# inquisitor_process_traced_processes

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | aucune règle dédiée, filet `InquisitorAnomalyReported` (info, for 30m) |
| Option | `ignore_tracers` |

## Ce qu'elle mesure

Le champ `TracerPid` de `/proc/PID/status`, puis le `comm` du traceur. La valeur compte les processus tracés par un traceur dont le `comm` n'est pas dans `ignore_tracers`. `ptrace` sur un démon permet d'en lire la mémoire, d'y injecter du code et d'en extraire les clés : un traceur inconnu attaché à un service est à traiter comme un vol de secrets en cours.

## Alerte associée

Aucune règle ne cible cette métrique. Elle porte le drapeau d'anomalie, donc elle alimente `inquisitor_collector_anomalies{collector="process"}` et déclenche le filet `InquisitorAnomalyReported`, severity `info` :

```promql
inquisitor_collector_anomalies > 0
```

Le `for: 30m` est celui du filet générique : une session de débogage courte ne notifie pas.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "traced by pid"
grep TracerPid /proc/<pid>/status
```

Le journal du tier `fast` nomme le processus tracé, le PID du traceur et son `comm`. La lecture de `status` confirme que l'attachement tient encore.

## Faux positif

Un débogueur ou un superviseur légitime absent de la liste alimente la série. Ajoutez son `comm` à `ignore_tracers` ; `gdb`, `strace`, `ltrace`, `lldb`, `perf` et `systemd-coredump` y sont déjà par défaut.
