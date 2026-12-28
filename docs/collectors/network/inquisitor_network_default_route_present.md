# inquisitor_network_default_route_present

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Vaut 1 quand l'hôte a une route par défaut, 0 sinon. La lecture se fait dans
`/proc/net/route` : la ligne dont la destination est `00000000`, avec ou sans
next hop. Une route par défaut qui sort par un lien point à point n'a aucune
passerelle, et elle compte autant qu'une route via un routeur. À 0, l'hôte n'a
plus de sortie routée, et les deux métriques de comparaison
[`default_route_changed`](inquisitor_network_default_route_changed.md) et
[`gateway_mac_changed`](inquisitor_network_gateway_mac_changed.md) ne sont plus
émises du tout : la détection d'un détournement de route est aveugle.

## Alerte associée

Aucune règle dédiée, aucun drapeau d'anomalie : la métrique est contextuelle.
Sur un hôte censé avoir une route par défaut, une alerte sur `== 0` se justifie
localement, mais elle n'existe pas dans le fichier de règles livré.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep 'no default route'
cat /proc/net/route
```

Le journal porte `no default route found in /proc/net/route` quand la valeur
tombe à 0. La lecture du fichier confirme : cherchez la ligne dont le champ
`Destination` est `00000000`.

## Faux positif

Aucun faux positif connu. Un hôte volontairement sans passerelle, isolé sur un
segment d'administration, rapporte 0 à juste titre.

Un hôte derrière un lien point à point (PPP, PPPoE, un tunnel WireGuard ou
OpenVPN sans passerelle, un lien 4G) n'en est pas un : il rapporte 1, comme
tout hôte qui a une sortie routée. Sa route par défaut est
on-link, ce que `ip r` affiche comme `default dev ppp0 scope link` : le champ
`Gateway` de `/proc/net/route` y vaut `00000000`, et la ligne est retenue
quand même.
