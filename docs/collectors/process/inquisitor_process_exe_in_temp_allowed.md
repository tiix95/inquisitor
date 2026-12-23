# inquisitor_process_exe_in_temp_allowed

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | `dir` |
| Anomalie | non |
| Alerte | aucune |
| Option | `temp_dirs`, `temp_exec_allowed` |

## Ce qu'elle mesure

Les processus dont l'exécutable vit dans un répertoire de `temp_dirs` et dont le chemin correspond à l'un des motifs glob de `temp_exec_allowed`. Une série par entrée de `temp_dirs`, émise même à zéro : l'exécution exemptée reste observable au lieu de disparaître, et une variation anormale de la série tolérée se voit encore par taux de variation. Ces processus ne sont ni comptés dans `inquisitor_process_exe_in_temp`, ni journalisés en `warning`.

## Alerte associée

Aucune. La métrique n'a pas de règle dédiée et ne porte pas le drapeau d'anomalie, donc elle n'alimente pas `InquisitorAnomalyReported` : elle est purement contextuelle. Surveillez-la à la main quand une exemption vous inquiète :

```promql
rate(inquisitor_process_exe_in_temp_allowed[1h])
```

## Trouver la source

```bash
grep inquisitor_process_exe_in_temp_allowed \
    /var/lib/prometheus/node-exporter/inquisitor_process.prom
inquisitor --verbose show --collector process
```

Le fichier `.prom` donne la valeur par répertoire au dernier run. Le rejeu du collecteur recompte immédiatement sans écrire de fichier. Les processus exemptés n'étant pas journalisés, le journal du tier `fast` ne les montre pas.

## Faux positif

Aucun faux positif connu : la série ne lève aucune anomalie. Si elle monte sans raison, c'est que `temp_exec_allowed` est trop large. Un `*` de `fnmatch` traverse aussi les séparateurs de répertoire, donc gardez les motifs spécifiques.
