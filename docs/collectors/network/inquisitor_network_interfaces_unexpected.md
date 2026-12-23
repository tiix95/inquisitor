# inquisitor_network_interfaces_unexpected

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorAnomalyReported` (info, for 30m) |
| Option | `dynamic_interfaces` |

## Ce qu'elle mesure

Nombre d'interfaces réseau présentes dans `/sys/class/net` mais absentes de la
baseline. Toute valeur supérieure à 0 est anormale : une interface nouvelle est
typiquement un tunnel (WireGuard, GRE, TUN) monté pour sortir du périmètre. La
métrique n'est émise qu'une fois la baseline capturée, sinon tout paraîtrait
nouveau au premier run.

Les noms correspondant à un motif de `dynamic_interfaces`, dans la section
`[network]`, sont retirés de la liste avant la comparaison : ils ne peuvent
donc jamais alimenter cette série. Leur nombre reste visible dans
[`inquisitor_network_interfaces_dynamic`](inquisitor_network_interfaces_dynamic.md).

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

Les interfaces de conteneurs et de VM vont et viennent au gré des démarrages.
Sur un hyperviseur libvirt, chaque machine allumée ajoute une tap `vnet<N>` au
nom tiré au hasard, qui compte ici jusqu'à son extinction : la série ne se
stabilise jamais. Listez ces noms dans `dynamic_interfaces`, section
`[network]`, par exemple `dynamic_interfaces = vnet*` pour libvirt, `vif*` sous
Xen ou `veth*` pour des conteneurs. Les noms correspondants sortent de la
comparaison. Gardez chaque motif aussi étroit que l'hôte le permet : un nom
exempté est aussi un nom qu'un attaquant peut choisir pour un tunnel.

Pour une interface qui n'entre dans aucun motif, `docker0` ou `cni0` par
exemple, la référence est simplement périmée : recapturez la baseline une fois
l'hôte dans son état de service nominal, avec
`inquisitor baseline --collector network`.
