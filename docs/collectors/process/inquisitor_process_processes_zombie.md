# inquisitor_process_processes_zombie

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le champ `State` de `/proc/PID/status`. La valeur compte les processus à l'état `Z`, donc terminés mais dont le parent n'a pas récupéré le code de sortie. Rien n'est anormal en soi ; une accumulation durable indique un parent qui ne fait plus son travail, ce qui est un symptôme de panne avant d'être un symptôme de sécurité.

## Alerte associée

Aucune. La métrique n'a pas de règle dédiée et ne porte pas le drapeau d'anomalie, donc elle n'alimente pas `InquisitorAnomalyReported` : elle est purement contextuelle.

```promql
inquisitor_process_processes_zombie
```

## Trouver la source

```bash
grep inquisitor_process_processes_zombie \
    /var/lib/prometheus/node-exporter/inquisitor_process.prom
grep State /proc/<pid>/status
```

Le fichier `.prom` donne la valeur du dernier run du tier `fast`. La lecture de `State` confirme l'état d'un processus donné ; le `PPid` du même fichier désigne le parent à redémarrer.

## Faux positif

Aucun faux positif connu : la métrique est un inventaire, sans drapeau d'anomalie.
