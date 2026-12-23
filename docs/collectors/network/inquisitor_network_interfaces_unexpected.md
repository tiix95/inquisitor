# inquisitor_network_interfaces_unexpected

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorAnomalyReported` (info, for 30m) |
| Option | aucune |

## Ce qu'elle mesure

Nombre d'interfaces réseau présentes dans `/sys/class/net` mais absentes de la
baseline. Toute valeur supérieure à 0 est anormale : une interface nouvelle est
typiquement un tunnel (WireGuard, GRE, TUN) monté pour sortir du périmètre. La
métrique n'est émise qu'une fois la baseline capturée, sinon tout paraîtrait
nouveau au premier run.

## Alerte associée

Aucune règle dédiée. La métrique porte le drapeau d'anomalie : elle est comptée
dans `inquisitor_collector_anomalies`, donc attrapée par le filet
`InquisitorAnomalyReported` (`inquisitor_collector_anomalies > 0`, sévérité
`info`, `for: 30m`). Ce délai laisse passer une interface qui n'existe que le
temps d'un run.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep 'interfaces not in baseline'
ls -l /sys/class/net
python3 -m json.tool /var/lib/inquisitor/baseline/network.json
```

Le journal nomme les interfaces apparues. `/sys/class/net` confirme qu'elles
sont encore là. La clé `interfaces` de la baseline donne la liste de référence.

## Faux positif

Les interfaces de conteneurs et de VM (`veth*`, `docker0`, `cni*`, `tap*`) vont
et viennent au gré des démarrages. Aucune option ne les filtre : recapturez la
baseline une fois l'hôte dans son état de service nominal, avec
`inquisitor baseline --collector network`.
