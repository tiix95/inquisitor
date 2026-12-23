# inquisitor_persistence_containers_running

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `container_runtime` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre de conteneurs en cours d'exécution, lu par
`<container_runtime> ps --format {{.ID}}`, soit `podman` par défaut. C'est un
inventaire et le dénominateur des deux constats de conteneurs : un
`containers_privileged` à 1 ne se lit pas pareil sur un hôte qui fait tourner
un conteneur ou trente. La série n'est pas émise quand `container_runtime`
est vide ou que le binaire n'est pas installé : dans ce dernier cas, le fait
est seulement journalisé en `info`.

## Alerte associée

Aucune règle ne cible cette série, et elle ne porte pas le drapeau
d'anomalie : elle est purement contextuelle.

## Trouver la source

```bash
podman ps --format '{{.ID}}'
grep inquisitor_persistence_containers_running \
    /var/lib/prometheus/node-exporter/inquisitor_persistence.prom
journalctl -u inquisitor@slow.service --since -1h | grep podman
```

La première commande est exactement la lecture de l'agent ; remplacez
`podman` par la valeur de `container_runtime` si elle a été changée. Le
`.prom` donne la valeur publiée. Le journal dit si le runtime est absent ou
s'il a refusé de répondre.

## Faux positif

Aucun faux positif connu. Sur un hôte sans runtime de conteneurs, la série
est simplement absente : mettez `container_runtime` à vide pour expliciter
l'intention, ou au nom du runtime réellement installé (`docker`).
