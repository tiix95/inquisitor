# inquisitor_process_processes_root

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le champ `Uid` de `/proc/PID/status`, dont la deuxième valeur est l'UID effectif. La valeur compte les processus dont l'UID effectif vaut 0. Aucun seuil n'est anormal en soi : un hôte a toujours des processus root. L'intérêt est la variation, une hausse durable signalant des privilèges accordés à quelque chose de nouveau.

## Alerte associée

Aucune. La métrique n'a pas de règle dédiée et ne porte pas le drapeau d'anomalie, donc elle n'alimente pas `InquisitorAnomalyReported` : elle est purement contextuelle.

```promql
inquisitor_process_processes_root
```

## Trouver la source

```bash
grep inquisitor_process_processes_root \
    /var/lib/prometheus/node-exporter/inquisitor_process.prom
inquisitor --verbose show --collector process
```

Le fichier `.prom` donne la valeur du dernier run du tier `fast`. Le rejeu du collecteur recompte maintenant, sans écrire de fichier `.prom`.

## Faux positif

Aucun faux positif connu : la métrique est un inventaire, sans drapeau d'anomalie.
