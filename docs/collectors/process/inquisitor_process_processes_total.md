# inquisitor_process_processes_total

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | `InquisitorProcessVisibilityDegraded` (warning, for 15m), comme dénominateur |
| Option | aucune |

## Ce qu'elle mesure

Le nombre d'entrées de `/proc` lues avec succès pendant le run, c'est-à-dire les processus en cours d'exécution. Un processus mort entre deux lectures n'est pas compté : une entrée `/proc` disparue est attendue et ignorée. La métrique ne juge rien ; elle sert de dénominateur aux ratios et de repère de charge de l'hôte.

## Alerte associée

Aucune règle ne la surveille pour elle-même. Elle entre dans `InquisitorProcessVisibilityDegraded`, severity `warning`, comme dénominateur :

```promql
inquisitor_process_exe_unreadable
  / clamp_min(inquisitor_process_processes_total, 1) > 0.5
```

Le `clamp_min` à 1 évite une division par zéro quand aucun processus n'a pu être lu.

## Trouver la source

```bash
grep inquisitor_process_processes_total \
    /var/lib/prometheus/node-exporter/inquisitor_process.prom
inquisitor --verbose show --collector process
```

Le fichier `.prom` donne la valeur du dernier run du tier `fast`. Le rejeu du collecteur recompte maintenant, sans écrire de fichier `.prom` : l'écart entre les deux est la variation normale de l'hôte.

## Faux positif

Aucun faux positif connu : la métrique est un inventaire, sans drapeau d'anomalie.
