# inquisitor_persistence_tool_unavailable

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | `tool` (`systemctl`, nom du runtime de conteneurs) |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `container_runtime` dans `[persistence]` |

## Ce qu'elle mesure

La série vaut 1 quand un outil dont le collecteur a besoin est installé mais
refuse de répondre. Deux cas la produisent : `systemctl list-unit-files` en
échec, et alors tout l'inventaire des unités est sauté, ou
`<container_runtime> ps` en échec, et alors les trois métriques de conteneurs
sont sautées. Ce n'est pas un constat de sécurité, c'est une perte de
visibilité : les métriques correspondantes disparaissent au lieu de passer à
zéro. Un outil simplement absent ne produit pas cette série, seulement une
ligne de journal.

## Alerte associée

Aucune règle ne cible cette série, et elle ne porte pas le drapeau
d'anomalie : elle n'alimente donc pas non plus le filet
`InquisitorAnomalyReported`. Sa disparition se voit indirectement, par
l'absence des séries de la famille concernée. La requête d'inventaire des
`*_tool_unavailable` est dans [le guide d'alerting](../../ALERTING.md).

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep unusable
inquisitor --verbose show --collector persistence
systemctl list-unit-files --state=enabled --no-legend --no-pager --plain
podman ps --format '{{.ID}}'
```

Le journal nomme l'outil et la raison du refus. `show` rejoue le collecteur
sans écrire de `.prom`. Les deux dernières commandes sont exactement les
lectures que l'agent a tentées : rejouez celle qui correspond au label `tool`.

## Faux positif

Aucun faux positif connu. Un hôte sans runtime de conteneurs n'émet rien
ici : mettez `container_runtime` à vide, ou au nom du runtime réellement
installé.
