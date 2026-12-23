# inquisitor_network_interfaces_missing

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre d'interfaces réseau présentes dans la baseline mais absentes de
`/sys/class/net`. Une valeur supérieure à 0 dit qu'un lien a disparu : carte
débranchée, pont démonté, pile de conteneurs arrêtée. C'est le pendant de
[`inquisitor_network_interfaces_unexpected`](inquisitor_network_interfaces_unexpected.md).
La métrique n'est émise qu'une fois la baseline capturée.

## Alerte associée

Aucune règle dédiée. La métrique ne porte pas le drapeau d'anomalie, le filet
`InquisitorAnomalyReported` ne la couvre donc pas : elle est purement
contextuelle.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep 'baseline interfaces gone'
ls -l /sys/class/net
python3 -m json.tool /var/lib/inquisitor/baseline/network.json
```

Le journal nomme les interfaces disparues. `/sys/class/net` confirme leur
absence. La clé `interfaces` de la baseline donne la liste de référence.

## Faux positif

Une interface retirée volontairement reste comptée tant que la référence n'est
pas à jour : recapturez-la avec `inquisitor baseline --collector network`.
