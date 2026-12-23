# inquisitor_network_listen_missing

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `allowed_listen_ports` dans `[network]` |

## Ce qu'elle mesure

Nombre d'endpoints attendus qui n'écoutent plus. La référence est
`allowed_listen_ports` quand l'option est renseignée, la baseline capturée
sinon. Une valeur supérieure à 0 signale d'abord un service arrêté ou en échec,
pas une intrusion : c'est le pendant de
[`inquisitor_network_listen_unexpected`](inquisitor_network_listen_unexpected.md),
utile pour voir qu'un démon a été coupé.

## Alerte associée

Aucune règle dédiée. La métrique ne porte pas le drapeau d'anomalie, le filet
`InquisitorAnomalyReported` ne la couvre donc pas : elle est purement
contextuelle. La disponibilité d'un service se surveille avec les sondes
prévues pour cela, pas avec ce collecteur.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep 'endpoints'
ss -H -lntup
python3 -m json.tool /var/lib/inquisitor/baseline/network.json
```

Le journal nomme les endpoints manquants : `expected endpoints not listening`
avec `allowed_listen_ports`, `baseline endpoints gone` avec la baseline. `ss`
confirme l'absence. La clé `listen` de la baseline donne la liste de référence.

## Faux positif

Un endpoint retiré volontairement reste compté tant que la référence n'est pas
à jour : enlevez-le d'`allowed_listen_ports`, ou recapturez la baseline avec
`inquisitor baseline --collector network`.
