# inquisitor_persistence_timers_active

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | aucune |

## Ce qu'elle mesure

Le nombre de timers systemd actuellement chargés, lu par
`systemctl list-timers --all`, lignes de récapitulatif exclues. Un timer est
l'équivalent systemd d'une tâche cron : il relance une unité à intervalle
régulier, donc il fait repartir du code sans aucun processus résident. La
série est un inventaire brut, sans comparaison à la baseline : une variation
est à rapprocher de `units_unexpected` et de `unit_files_changed`, qui eux
portent le constat. Elle n'est pas émise si `systemctl list-timers` échoue.

## Alerte associée

Aucune règle ne cible cette série, et elle ne porte pas le drapeau
d'anomalie : elle est purement contextuelle.

## Trouver la source

```bash
systemctl list-timers --all --no-legend --no-pager
systemctl list-timers 'inquisitor-*'
grep inquisitor_persistence_timers_active \
    /var/lib/prometheus/node-exporter/inquisitor_persistence.prom
```

La première commande est la lecture de l'agent : le nombre de lignes utiles
est la valeur attendue, et la colonne `UNIT` nomme chaque timer. La deuxième
isole les timers de l'agent lui-même. Le `.prom` donne la valeur publiée.

## Faux positif

Aucun faux positif connu : la série n'expose qu'un inventaire brut.
