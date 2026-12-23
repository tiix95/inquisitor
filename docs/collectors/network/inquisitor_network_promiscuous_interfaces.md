# inquisitor_network_promiscuous_interfaces

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorAnomalyReported` (info, for 30m) |
| Option | `dynamic_interfaces` |

## Ce qu'elle mesure

Nombre d'interfaces réseau en mode promiscuous, lu dans
`/sys/class/net/<iface>/flags` via le bit `IFF_PROMISC` (`0x100`). Toute
interface concernée est anormale : c'est ce que pose un sniffer pour capturer
le trafic qui ne lui est pas destiné. Un pont ou une capture en cours
produisent le même constat, ce qui n'en fait pas un constat faux.

Les interfaces dont le nom correspond à un motif de `dynamic_interfaces`, dans
la section `[network]`, sont comptées dans
[`inquisitor_network_promiscuous_dynamic`](inquisitor_network_promiscuous_dynamic.md)
et pas ici. Les deux séries sont disjointes.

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

L'hyperviseur est le cas type. Une tap branchée sur un pont porte toujours le
bit `IFF_PROMISC`, et libvirt en crée puis en détruit au fil des démarrages de
machines. Un hyperviseur courant en expose une dizaine en même temps, ce qui
maintient la série non nulle en permanence et produit un `warning` à chaque run
du tier `fast`. L'option `dynamic_interfaces` règle ce cas : renseignez
`dynamic_interfaces = vnet*` dans la section `[network]` et ces interfaces sont
comptées dans
[`inquisitor_network_promiscuous_dynamic`](inquisitor_network_promiscuous_dynamic.md),
sans anomalie ni alerte. Les équivalents sont `vif*` sous Xen et `veth*` pour
des conteneurs. Gardez le motif aussi étroit que l'hôte le permet : un nom
exempté est aussi un nom qu'un attaquant peut choisir.

Hors de ce cas, le constat reste vrai. Un `tcpdump` laissé en place ou un pont
non documenté expliquent la valeur sans l'excuser : identifiez l'interface dans
le journal, puis arrêtez la capture ou documentez l'usage.
