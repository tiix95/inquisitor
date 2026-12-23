# inquisitor_network_promiscuous_interfaces

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorAnomalyReported` (info, for 30m) |
| Option | aucune |

## Ce qu'elle mesure

Nombre d'interfaces réseau en mode promiscuous, lu dans
`/sys/class/net/<iface>/flags` via le bit `IFF_PROMISC` (`0x100`). Toute
interface concernée est anormale : c'est ce que pose un sniffer pour capturer
le trafic qui ne lui est pas destiné. Un pont ou une capture en cours
produisent le même constat, ce qui n'en fait pas un constat faux.

## Alerte associée

Aucune règle dédiée. La métrique porte le drapeau d'anomalie : elle est comptée
dans `inquisitor_collector_anomalies`, donc attrapée par le filet
`InquisitorAnomalyReported` (`inquisitor_collector_anomalies > 0`, sévérité
`info`, `for: 30m`). Ce délai évite qu'un constat transitoire ne réveille
personne ; la contrepartie est qu'une capture courte passe sous le radar.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep 'promiscuous'
cat /sys/class/net/<iface>/flags
ls -l /sys/class/net
```

Le journal nomme les interfaces concernées, avec la ligne
`interfaces in promiscuous mode`. Le fichier `flags` de l'interface nommée
confirme le bit `0x100`, et `/sys/class/net` donne la liste des noms.

## Faux positif

Aucune option ne filtre. Un pont, un hyperviseur ou un `tcpdump` laissé en
place expliquent le constat : identifiez l'interface dans le journal, puis
arrêtez la capture ou documentez l'usage.
