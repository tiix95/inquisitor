# inquisitor_fim_suid_missing

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `suid_search_paths` dans `[fim]` |

## Ce qu'elle mesure

La valeur compte les chemins setuid ou setgid enregistrés dans la baseline qui ne sont plus trouvés par le parcours. Une disparition n'est pas une anomalie : retirer un bit setuid ou désinstaller un paquet réduit la surface d'attaque. La série sert à mesurer la dérive de l'inventaire et à repérer une baseline devenue obsolète. Tant qu'aucune baseline n'est capturée, elle reste à 0.

## Alerte associée

Aucune règle ne cible cette métrique et elle ne porte pas le drapeau d'anomalie : elle est purement contextuelle. Une valeur élevée se lit à côté de `inquisitor_fim_walk_truncated`, qui dit si les chemins manquent parce qu'ils ont disparu ou parce que le parcours ne les a pas atteints.

## Trouver la source

```bash
python3 -m json.tool /var/lib/inquisitor/baseline/fim.json
grep inquisitor_fim_suid_missing /var/lib/prometheus/node-exporter/inquisitor_fim.prom
journalctl -u inquisitor@daily.service --since -2d | grep fim
```

La baseline, clé `suid_sgid`, liste les chemins attendus : comparez-la à l'inventaire courant. Le `.prom` donne la valeur du dernier run. Le journal dit si le parcours s'est arrêté sur sa limite. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours.

## Faux positif

Un parcours tronqué fait paraître absents des fichiers encore présents : réduisez les racines de `suid_search_paths` ou augmentez `max_walk_entries`. Sinon, recapturez avec `inquisitor baseline --collector fim` pour repartir de l'inventaire réel.
