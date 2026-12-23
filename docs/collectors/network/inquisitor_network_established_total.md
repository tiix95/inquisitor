# inquisitor_network_established_total

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre de connexions TCP établies, lues dans `/proc/net/tcp` et
`/proc/net/tcp6` à l'état `01` (`ESTABLISHED`). La valeur normale dépend
entièrement du rôle de l'hôte : c'est une base de comparaison, pas un seuil.
Elle sert de dénominateur à
[`inquisitor_network_established_public`](inquisitor_network_established_public.md)
et donne le contexte lors du triage d'un autre constat.

## Alerte associée

Aucune règle dédiée, aucun drapeau d'anomalie : la métrique est purement
contextuelle, à suivre par variation.

## Trouver la source

```bash
grep inquisitor_network_established_total \
    /var/lib/prometheus/node-exporter/inquisitor_network.prom
inquisitor --verbose show --collector network
```

Le fichier `.prom` donne le compte du dernier run. Le `show` rejoue la lecture
de `/proc/net/tcp` et `/proc/net/tcp6` immédiatement, sans écrire de fichier.

## Faux positif

Aucun faux positif connu : la métrique ne porte aucun jugement.
