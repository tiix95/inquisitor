# inquisitor_persistence_at_jobs

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `at_dir` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre de fichiers en attente dans le spool `at`,
`/var/spool/cron/atjobs` par défaut : un fichier par travail programmé. La
série est émise à chaque run, baseline ou pas, et sans comparaison. Elle
n'est pas marquée comme anomalie, mais une valeur non nulle sur un hôte qui
n'utilise pas `at` mérite un examen : un travail `at` exécute du code
une fois, à une date choisie, sans laisser la moindre ligne dans une crontab.

## Alerte associée

Aucune règle ne cible cette série, et elle ne porte pas le drapeau
d'anomalie : elle est purement contextuelle. Surveillez-la en PromQL si `at`
n'est pas censé être utilisé sur le parc.

## Trouver la source

```bash
ls -l /var/spool/cron/atjobs/
grep inquisitor_persistence_at_jobs \
    /var/lib/prometheus/node-exporter/inquisitor_persistence.prom
journalctl -u inquisitor@slow.service --since -1h
```

Le `ls` donne les fichiers exactement comptés par la métrique : un fichier
par travail en attente, dont le contenu est le script programmé. Le `.prom`
donne la valeur publiée et sa date d'écriture. Le journal du tier confirme
que le run a bien eu lieu.

## Faux positif

Aucun faux positif connu : la série n'expose qu'un inventaire brut.
