# inquisitor_kernel_modules_loaded

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le nombre de modules noyau actuellement chargés. L'agent lit le premier champ de chaque ligne de `/proc/modules` et compte les noms distincts. Aucune valeur n'est anormale en soi : cette série est le total brut, le contexte des comptes de `modules_unexpected` et `modules_missing`. Une hausse soudaine sur un hôte stable mérite d'être rapprochée de ces deux séries.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est donc pas non plus couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle.

## Trouver la source

```bash
cat /proc/modules
grep inquisitor_kernel_modules /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

La première commande donne la liste réellement chargée, un module par ligne. La seconde montre les trois comptes de modules tels que l'agent les a écrits lors de son dernier run.

## Faux positif

Aucun faux positif connu : la métrique ne juge rien.
