# inquisitor_network_gateway_mac_changed

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorAnomalyReported` (info, for 30m) |
| Option | aucune |

## Ce qu'elle mesure

Vaut 1 quand la MAC de la passerelle par défaut diffère de celle de la
baseline. L'agent prend l'adresse de la passerelle dans `/proc/net/route`, puis
lit la MAC correspondante dans la table ARP. C'est la signature d'une
usurpation ARP : la passerelle légitime est remplacée sans que la route change.
Rien n'est émis sans route par défaut ni entrée ARP pour la passerelle.

## Alerte associée

Aucune règle dédiée. La métrique porte le drapeau d'anomalie : elle est comptée
dans `inquisitor_collector_anomalies`, donc attrapée par le filet
`InquisitorAnomalyReported` (`inquisitor_collector_anomalies > 0`, sévérité
`info`, `for: 30m`). Ce délai absorbe les bascules de courte durée ; une
usurpation durable, elle, reste signalée.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep 'now answers from MAC'
cat /proc/net/arp
python3 -m json.tool /var/lib/inquisitor/baseline/network.json
```

Le journal donne l'adresse de la passerelle et la nouvelle MAC.
`/proc/net/arp` confirme l'association courante, et la clé `gateway_mac` de la
baseline donne la MAC de référence.

## Les hôtes qu'elle ne couvre pas

Un hôte dont la route par défaut est on-link n'émet pas cette métrique : c'est
le cas d'un lien point à point (PPP, PPPoE, un tunnel WireGuard ou OpenVPN sans
passerelle, un lien 4G). Un tel lien n'a pas de pair à résoudre en ARP, donc
pas d'adresse de passerelle, donc aucune MAC à comparer. La limite tient au
lien, pas au collecteur : publier un 0 constant ferait croire à un contrôle qui
n'existe pas.

Sur ces hôtes,
[`default_route_changed`](inquisitor_network_default_route_changed.md) reste
émise et compare l'interface de sortie, qui est le détournement de routage
qu'ils peuvent encore subir.

## Faux positif

Un changement de passerelle côté réseau, bascule VRRP ou remplacement d'un
routeur, produit le même constat qu'une usurpation : seule la corrélation avec
la fenêtre de changement tranche. Une fois le changement validé, recapturez la
référence avec `inquisitor baseline --collector network`.
