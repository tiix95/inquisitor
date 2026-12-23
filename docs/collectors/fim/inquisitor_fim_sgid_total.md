# inquisitor_fim_sgid_total

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `suid_search_paths` dans `[fim]` |

## Ce qu'elle mesure

La valeur compte les fichiers réguliers portant le bit `S_ISGID` trouvés sous une racine de `suid_search_paths`. Même rôle que `inquisitor_fim_suid_total` : c'est l'inventaire brut, sans comparaison à la baseline. Aucun seuil n'est anormal en soi ; la comparaison est faite par `inquisitor_fim_suid_unexpected`, qui porte sur l'union des ensembles setuid et setgid.

## Alerte associée

Aucune règle ne cible cette métrique et elle ne porte pas le drapeau d'anomalie : elle est purement contextuelle.

## Trouver la source

```bash
grep inquisitor_fim_sgid_total /var/lib/prometheus/node-exporter/inquisitor_fim.prom
inquisitor --verbose show --collector fim
journalctl -u inquisitor@daily.service --since -2d | grep fim
```

Le `.prom` donne la valeur du dernier run, et sa date de modification dit si ce run est récent. `show` rejoue le collecteur sans écrire de `.prom` ni toucher la baseline. Le journal dit si le parcours a été tronqué, auquel cas le compte est un minorant. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours.

## Faux positif

Aucun faux positif connu.
