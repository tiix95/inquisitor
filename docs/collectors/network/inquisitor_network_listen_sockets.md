# inquisitor_network_listen_sockets

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | `proto` (`tcp`, `udp`) |
| Anomalie | non |
| Alerte | aucune |
| Option | `command_timeout` dans `[network]` |

## Ce qu'elle mesure

Nombre d'endpoints distincts en écoute, par protocole, lus dans le cinquième
champ de `ss -H -lntup`. Les sockets TCP comptées sont celles en état
`TCP_LISTEN`, les sockets UDP celles qui ne sont pas connectées, faute d'état
d'écoute pour les datagrammes. C'est l'inventaire de ce à quoi un attaquant
peut se connecter : aucune valeur n'est anormale en soi, c'est la variation qui
parle.

## Alerte associée

Aucune règle dédiée, aucun drapeau d'anomalie : la métrique est purement
contextuelle. Le jugement sur les ports est porté par
[`inquisitor_network_listen_unexpected`](inquisitor_network_listen_unexpected.md).

## Trouver la source

```bash
grep inquisitor_network_listen_sockets \
    /var/lib/prometheus/node-exporter/inquisitor_network.prom
ss -H -lntup
inquisitor --verbose show --collector network
```

Le fichier `.prom` donne le compte par protocole au dernier run. `ss` donne la
liste nominative, qui n'existe dans aucune métrique. Le `show` rejoue le
collecteur sans écrire de fichier ni toucher à la baseline.

## Faux positif

Aucun faux positif connu : la métrique ne porte aucun jugement.
