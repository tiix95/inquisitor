# inquisitor_network_default_route_changed

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorAnomalyReported` (info, for 30m) |
| Option | aucune |

## Ce qu'elle mesure

Vaut 1 quand la route par défaut diffère de celle de la baseline. La référence
est stockée sous la forme `interface via passerelle` : un changement
d'interface de sortie comme un changement d'adresse de passerelle font passer
la métrique à 1. Rediriger la route par défaut fait transiter tout le trafic
sortant par une machine choisie par l'attaquant.

## Alerte associée

Aucune règle dédiée. La métrique porte le drapeau d'anomalie : elle est comptée
dans `inquisitor_collector_anomalies`, donc attrapée par le filet
`InquisitorAnomalyReported` (`inquisitor_collector_anomalies > 0`, sévérité
`info`, `for: 30m`). Ce délai absorbe une bascule de lien qui se rétablit
seule.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep 'default route is now'
cat /proc/net/route
python3 -m json.tool /var/lib/inquisitor/baseline/network.json
```

Le journal donne la nouvelle route, interface et passerelle comprises.
`/proc/net/route` confirme l'état courant. La clé `default_route` de la
baseline donne la valeur de référence.

## Faux positif

Un changement de routage légitime, bascule d'uplink ou renumérotation du
segment, met la métrique à 1 jusqu'à la recapture de la référence :
`inquisitor baseline --collector network`.
