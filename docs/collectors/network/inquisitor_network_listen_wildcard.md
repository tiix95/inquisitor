# inquisitor_network_listen_wildcard

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `command_timeout` dans `[network]` |

## Ce qu'elle mesure

Nombre d'endpoints en écoute liés à toutes les adresses locales, c'est-à-dire
dont l'adresse locale vaut `0.0.0.0`, `::`, `*`, `[::]` ou est vide. Un service
prévu pour `127.0.0.1` mais lié à `0.0.0.0` est joignable depuis le réseau
entier : la métrique mesure cet écart entre l'intention et la liaison réelle.
Une hausse sans changement de configuration mérite un coup d'oeil.

## Alerte associée

Aucune règle dédiée, aucun drapeau d'anomalie : la métrique est purement
contextuelle et se suit par variation. Un port nouvellement exposé est compté
par [`inquisitor_network_listen_unexpected`](inquisitor_network_listen_unexpected.md),
qui est, lui, alerté.

## Trouver la source

```bash
grep inquisitor_network_listen_wildcard \
    /var/lib/prometheus/node-exporter/inquisitor_network.prom
ss -H -lntup
```

Le fichier `.prom` donne le compte du dernier run. Dans la sortie de `ss`, les
lignes concernées sont celles dont l'adresse locale commence par `0.0.0.0:`,
`*:` ou `[::]:`.

## Faux positif

Aucun faux positif connu. Un service légitimement exposé, comme un serveur web
public, est compté ici sans que rien ne soit à corriger.
