# inquisitor_process_threads_total

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

La somme du champ `Threads` de `/proc/PID/status` sur tous les processus lus. La valeur donne le nombre total de threads de l'hôte. Aucun seuil n'est anormal en soi : c'est un repère de charge, utile pour juger d'une explosion de threads qu'un simple comptage de processus ne montrerait pas.

## Alerte associée

Aucune. La métrique n'a pas de règle dédiée et ne porte pas le drapeau d'anomalie, donc elle n'alimente pas `InquisitorAnomalyReported` : elle est purement contextuelle.

```promql
inquisitor_process_threads_total
```

## Trouver la source

```bash
grep inquisitor_process_threads_total \
    /var/lib/prometheus/node-exporter/inquisitor_process.prom
grep Threads /proc/<pid>/status
```

Le fichier `.prom` donne la valeur du dernier run du tier `fast`. La lecture de `Threads` donne la part d'un processus suspecté d'en créer trop.

## Faux positif

Aucun faux positif connu : la métrique est un inventaire, sans drapeau d'anomalie.
