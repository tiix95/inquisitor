# inquisitor_network_established_public

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre de connexions TCP établies dont le pair est une adresse publique, lues
dans `/proc/net/tcp` et `/proc/net/tcp6` à l'état `01` (`ESTABLISHED`). Ne sont
comptés que les pairs routables hors du site : ni privé, ni loopback, ni
link-local, ni multicast, ni réservé. Le signal recherché est un canal de
commande sortant depuis un hôte qui n'est pas censé parler à Internet ; sur un
serveur qui télécharge ses mises à jour, la valeur est normalement non nulle.

## Alerte associée

Aucune règle dédiée, aucun drapeau d'anomalie : la métrique est de la matière à
corrélation, à suivre par variation sur un hôte dont vous connaissez le
comportement habituel.

## Trouver la source

```bash
inquisitor --verbose show --collector network
journalctl -u inquisitor@fast.service --since -1h | grep 'public peer'
grep inquisitor_network_established_public \
    /var/lib/prometheus/node-exporter/inquisitor_network.prom
```

La ligne de journal `established connections with a public peer` est
informationnelle : elle n'apparaît qu'avec `--verbose`, que le wrapper
`/usr/libexec/inquisitor/inquisitor-run` ne passe pas. Rejouez donc le
collecteur à la main pour l'obtenir. Le fichier `.prom` donne la valeur du
dernier run automatique.

## Faux positif

Aucun faux positif connu : la métrique ne porte aucun jugement.
