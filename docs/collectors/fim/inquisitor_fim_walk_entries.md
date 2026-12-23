# inquisitor_fim_walk_entries

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `max_walk_entries` dans `[fim]` |

## Ce qu'elle mesure

La valeur compte les entrées du système de fichiers visitées par le dernier parcours, celui que partagent les contrôles setuid, inscriptible par tous et orphelins. C'est une mesure de couverture et de coût, pas un constat de sécurité. Elle se lit par rapport à `max_walk_entries` : s'en approcher annonce une troncature prochaine, donc une couverture qui va devenir partielle.

## Alerte associée

Aucune règle ne cible cette métrique et elle ne porte pas le drapeau d'anomalie : elle est purement contextuelle. C'est `inquisitor_fim_walk_truncated` qui dit si la limite a été atteinte.

## Trouver la source

```bash
grep inquisitor_fim_walk /var/lib/prometheus/node-exporter/inquisitor_fim.prom
journalctl -u inquisitor@daily.service --since -2d | grep 'filesystem walk stopped'
inquisitor --verbose show --collector fim
```

Le `grep` donne d'un coup le nombre d'entrées visitées et l'état de troncature. La ligne de journal n'apparaît que si le parcours s'est arrêté sur sa limite. `show` rejoue le collecteur pour mesurer le parcours maintenant, sans écrire de `.prom` ni toucher la baseline. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours.

## Faux positif

Aucun faux positif connu. Si la valeur dérive vers `max_walk_entries`, réduisez les racines de `suid_search_paths` (`/home` est le cas typique) ou augmentez `max_walk_entries`.
