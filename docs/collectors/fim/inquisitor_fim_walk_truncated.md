# inquisitor_fim_walk_truncated

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `max_walk_entries` dans `[fim]` |

## Ce qu'elle mesure

La valeur vaut 1 quand le parcours s'est arrêté sur `max_walk_entries`, 0 sinon. À 1, l'inventaire du système de fichiers est partiel : `suid_total`, `sgid_total`, `world_writable`, `orphan_files` et `executable_in_tmp` ne sont plus que des minorants, et `suid_missing` peut compter des fichiers encore présents mais non atteints. Ce n'est pas une anomalie, c'est une perte de visibilité, et elle invalide en partie les autres constats du parcours.

## Alerte associée

Aucune règle ne cible cette métrique et elle ne porte pas le drapeau d'anomalie. Elle est contextuelle, mais c'est la première à regarder quand un compteur du parcours semble incohérent.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep 'filesystem walk stopped'
grep inquisitor_fim_walk /var/lib/prometheus/node-exporter/inquisitor_fim.prom
```

La ligne de journal indique après combien d'entrées le parcours s'est arrêté et dit explicitement que la couverture est partielle. Le `grep` donne le nombre d'entrées visitées à côté du drapeau. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours.

## Faux positif

`/home` dans `suid_search_paths` rend le parcours dépendant de la taille des répertoires personnels : sur un serveur de fichiers, le drapeau passe à 1. Réduisez les racines ou augmentez `max_walk_entries`.
