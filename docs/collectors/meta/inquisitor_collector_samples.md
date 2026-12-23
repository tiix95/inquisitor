# inquisitor_collector_samples

| | |
|---|---|
| Origine | [runner](README.md) (meta), écrite dans le `.prom` du collecteur |
| Type | gauge |
| Labels | `collector`, `tier` |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le nombre d'échantillons produits par le collecteur lors de son dernier run. Les métriques de santé du runner n'y sont pas comptées : seules celles du collecteur lui-même le sont. La valeur sert à deux choses. Une chute brutale signale que des séries ont cessé d'être émises, typiquement parce qu'une baseline manque ou qu'un outil est devenu indisponible. Une hausse continue signale une cardinalité qui grossit, par exemple une option de surveillance par compte ou par fichier élargie sans y penser.

## Alerte associée

Aucune. Aucune règle livrée ne porte sur cette série : le nombre d'échantillons attendu dépend de la configuration de chaque hôte, donc un seuil générique n'aurait pas de sens.

## Trouver la source

```bash
inquisitor list
inquisitor --verbose show --collector network
grep inquisitor_collector_samples /var/lib/prometheus/node-exporter/inquisitor_network.prom
```

`inquisitor list` rappelle les collecteurs disponibles et leur tier. `show` imprime les échantillons sur la sortie standard sans écrire de fichier : le compte y est directement vérifiable. La lecture du `.prom` donne la valeur publiée lors du dernier run réel, celle que Prometheus a scrapée.

## Faux positif

Une variation est le fonctionnement normal de la métrique, pas un défaut : un collecteur dont les métriques de comparaison restent muettes faute de baseline en produit moins, et une option activée en produit plus. Comparer deux hôtes aux configurations différentes n'a aucun sens.
