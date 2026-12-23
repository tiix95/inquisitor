# inquisitor_fim_files_watched

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `watch_paths` dans `[fim]` |

## Ce qu'elle mesure

La valeur compte les fichiers de `watch_paths`, globs expansés, qui existent réellement au moment du run ; les répertoires sont ignorés. C'est la couverture effective du contrôle d'intégrité, pas un constat de sécurité. Une chute brutale par rapport aux jours précédents dit que le collecteur surveille moins de fichiers qu'avant, soit parce que `watch_paths` a été réduit, soit parce que des fichiers ont disparu.

## Alerte associée

Aucune règle ne cible cette métrique et elle ne porte pas le drapeau d'anomalie : elle est purement contextuelle. Ce sont `inquisitor_fim_files_missing` et `inquisitor_fim_files_mismatch_total` qui déclenchent, cette série ne servant qu'à savoir sur combien de fichiers elles portent.

## Trouver la source

```bash
grep inquisitor_fim_files_watched /var/lib/prometheus/node-exporter/inquisitor_fim.prom
inquisitor --verbose show --collector fim
journalctl -u inquisitor@daily.service --since -2d | grep fim
```

Le fichier `.prom` donne la valeur du dernier run, et sa date de modification dit si ce run est récent. `show` rejoue le collecteur à la main sans écrire de `.prom` ni toucher la baseline. Le journal dit si des fichiers surveillés ont disparu depuis. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours.

## Faux positif

Aucun faux positif connu.
