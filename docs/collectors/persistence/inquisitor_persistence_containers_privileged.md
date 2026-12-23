# inquisitor_persistence_containers_privileged

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorPrivilegedContainer` (warning) |
| Option | `container_runtime` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre de conteneurs en cours d'exécution démarrés en mode privilégié. La
valeur vient de
`<runtime> inspect --format {{.HostConfig.Privileged}} <ids>`, une ligne
scalaire par conteneur, et compte les réponses `true`. Toute valeur
supérieure à zéro est anormale : un conteneur privilégié n'est pas isolé de
l'hôte, c'est un root déguisé. La série n'est pas émise quand
`container_runtime` est vide, que le binaire n'est pas installé, ou que
l'inspection a été refusée.

## Alerte associée

`InquisitorPrivilegedContainer`, sévérité `warning`, sans `for` : un
conteneur privilégié l'est dès son démarrage et le reste, donc attendre
n'apporte rien.

```promql
inquisitor_persistence_containers_privileged > 0
```

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep privileged
podman ps --format '{{.ID}}'
podman inspect --format '{{.HostConfig.Privileged}}' <id>
```

Le journal donne le compte constaté au moment du run. Les deux commandes
suivantes rejouent exactement les lectures de l'agent : la première liste les
identifiants, la seconde dit lequel est privilégié. Remplacez `podman` par la
valeur de `container_runtime` si elle a été changée.

## Faux positif

Aucun faux positif connu. Un conteneur privilégié volontaire reste compté :
la série n'a pas d'option d'exclusion, et aucune baseline ne la neutralise.
