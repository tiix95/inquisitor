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

Vaut 1 quand la route par défaut diffère de celle de la baseline. Rediriger la
route par défaut fait transiter tout le trafic sortant par une machine choisie
par l'attaquant.

La référence prend deux formes, selon que la route a un next hop ou non :

- `interface via passerelle`, par exemple `eth0 via 192.168.1.1`, quand la
  sortie passe par un routeur. La comparaison porte alors sur l'interface de
  sortie et sur l'adresse de la passerelle : changer l'une ou l'autre met la
  métrique à 1.
- `interface on-link`, par exemple `ppp0 on-link`, quand la route n'a aucune
  passerelle. La comparaison porte sur la seule interface de sortie, qui est
  tout ce que le noyau donne sur un lien point à point.

Passer d'une forme à l'autre met aussi la métrique à 1, puisque la chaîne
comparée change.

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

Le journal donne la nouvelle route sous l'une des deux formes :
`default route is now eth0 via 192.168.1.1` ou
`default route is now ppp0 on-link`. `/proc/net/route` confirme l'état
courant. La clé `default_route` de la baseline donne la valeur de référence,
écrite dans la même forme.

## Faux positif

Un changement de routage légitime, bascule d'uplink ou renumérotation du
segment, met la métrique à 1 jusqu'à la recapture de la référence :
`inquisitor baseline --collector network`.
