# inquisitor_collectors_registered

| | |
|---|---|
| Origine | [runner](README.md) (meta), écrite dans `inquisitor_meta.prom` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le nombre de collecteurs intégrés à l'agent, lu dans le registre du code. Elle ne dépend pas de la configuration de l'hôte : elle est la même sur tous les hôtes qui exécutent la même version. Sa seule utilité pratique est d'être comparée à `inquisitor_collectors_enabled` : l'écart entre les deux est le nombre de collecteurs désactivés localement. Combinée à `inquisitor_build_info`, elle dit aussi si un hôte en retard de version ne dispose pas encore d'un collecteur ajouté depuis.

## Alerte associée

Aucune. Un nombre de collecteurs intégrés n'est ni bon ni mauvais, il est une propriété de la version installée.

## Trouver la source

```bash
inquisitor list
inquisitor --version
grep inquisitor_collectors_registered /var/lib/prometheus/node-exporter/inquisitor_meta.prom
```

`inquisitor list` énumère les collecteurs intégrés et leur tier : le compte de ses lignes est exactement la valeur de la métrique. La version explique un compte différent d'un hôte à l'autre. Le `grep` donne la valeur publiée lors de la dernière invocation.

## Faux positif

Aucun faux positif connu.
