# inquisitor_network_listen_unexpected

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorUnexpectedListener` (warning, for 5m) |
| Option | `allowed_listen_ports` dans `[network]` |

## Ce qu'elle mesure

Nombre d'endpoints en écoute ni autorisés ni présents dans la baseline.
L'identité d'un endpoint est `proto/port`, l'adresse n'en fait pas partie ; la
référence est `allowed_listen_ports` si l'option est renseignée. Au-dessus de
0, un port s'est ouvert sans changement de configuration : porte dérobée.

## Alerte associée

`InquisitorUnexpectedListener`, sévérité `warning`, `for: 5m` :

```promql
inquisitor_network_listen_unexpected > 0
```

Le délai laisse passer un port qui n'apparaît que le temps d'un run.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep 'listening endpoints'
ss -H -lntup
python3 -m json.tool /var/lib/inquisitor/baseline/network.json
```

Le journal nomme les endpoints : `unexpected listening endpoints` avec
`allowed_listen_ports`, `listening endpoints not in baseline` sinon. `ss`
confirme qu'ils écoutent, la clé `listen` de la baseline donne la référence.

## Faux positif

Un port éphémère revient à chaque changement : listez les endpoints attendus
dans `allowed_listen_ports`. Si le nouveau port est légitime et stable,
recapturez la référence avec `inquisitor baseline --collector network`.
