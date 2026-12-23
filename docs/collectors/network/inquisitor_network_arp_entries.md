# inquisitor_network_arp_entries

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre d'entrées de la table ARP du noyau, lues dans `/proc/net/arp`. La
métrique est exposée sans jugement : elle dit combien de voisins IPv4 l'hôte a
vus récemment sur son segment. Une montée inhabituelle accompagne un balayage
du réseau local, une chute un segment coupé.

## Alerte associée

Aucune règle dédiée, aucun drapeau d'anomalie : la métrique est purement
contextuelle, à suivre par variation. La même table sert à calculer
[`inquisitor_network_gateway_mac_changed`](inquisitor_network_gateway_mac_changed.md),
qui est, elle, une anomalie.

## Trouver la source

```bash
grep inquisitor_network_arp_entries \
    /var/lib/prometheus/node-exporter/inquisitor_network.prom
cat /proc/net/arp
```

Le fichier `.prom` donne le compte du dernier run. `/proc/net/arp` donne les
couples adresse IP et MAC, que la métrique n'expose pas.

## Faux positif

Aucun faux positif connu : la métrique ne porte aucun jugement.
