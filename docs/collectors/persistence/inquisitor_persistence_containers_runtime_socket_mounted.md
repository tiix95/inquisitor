# inquisitor_persistence_containers_runtime_socket_mounted

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorAnomalyReported` (info) |
| Option | `container_runtime` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre de conteneurs en cours qui montent une socket de runtime de
conteneurs. Les montages de chaque conteneur sont inspectés, puis cherchés
pour `podman.sock`, `docker.sock`, `containerd.sock` ou `crio.sock`. Toute
valeur supérieure à zéro est anormale : un conteneur qui peut piloter son
propre runtime peut en démarrer un autre, privilégié, et sortir de son
isolation. La série n'est pas émise quand `container_runtime` est vide, que
le binaire n'est pas installé, ou que l'inspection a été refusée.

## Alerte associée

Aucune règle dédiée ne couvre cette série. Elle porte le drapeau d'anomalie,
donc elle est reprise par le filet générique `InquisitorAnomalyReported`,
sévérité `info`, `for: 30m`. Ce délai est celui du filet, pas une tolérance
propre à ce constat : traitez-le comme un `warning`.

```promql
inquisitor_collector_anomalies > 0
```

Le label `collector` vaut alors `persistence` : interrogez cette série pour
confirmer que c'est elle qui a compté.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep 'runtime socket'
podman ps --format '{{.ID}}'
podman inspect --format '{{range .Mounts}}{{.Source}}:{{.Destination}},{{end}}' <id>
```

Le journal donne le compte constaté au moment du run. Les deux commandes
suivantes rejouent les lectures de l'agent : la dernière affiche les montages
du conteneur, et c'est une des quatre sockets dans la source d'un montage qui
déclenche le constat. Remplacez `podman` par la valeur de
`container_runtime`.

## Faux positif

Aucun faux positif connu. Un outil de supervision qui a réellement besoin de
la socket reste compté : la série n'a pas d'option d'exclusion et aucune
baseline ne la neutralise.
