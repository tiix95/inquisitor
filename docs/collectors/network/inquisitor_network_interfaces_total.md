# inquisitor_network_interfaces_total

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre d'interfaces réseau présentes sur l'hôte, compté à partir des entrées de
`/sys/class/net`. Les interfaces virtuelles comptent comme les autres :
`lo`, les ponts, les `veth*` de conteneurs. Aucune valeur n'est anormale en
soi, mais une marche d'escalier soudaine signale un tunnel monté (WireGuard,
GRE, TUN) ou une pile de conteneurs qui démarre.

## Alerte associée

Aucune règle dédiée, aucun drapeau d'anomalie : la métrique est purement
contextuelle. Le jugement est porté par
[`inquisitor_network_interfaces_unexpected`](inquisitor_network_interfaces_unexpected.md).

## Trouver la source

```bash
grep inquisitor_network_interfaces_total \
    /var/lib/prometheus/node-exporter/inquisitor_network.prom
ls -l /sys/class/net
```

Le fichier `.prom` donne le compte du dernier run. `/sys/class/net` donne les
noms, qui n'existent dans aucune métrique.

## Faux positif

Aucun faux positif connu : la métrique ne porte aucun jugement.
