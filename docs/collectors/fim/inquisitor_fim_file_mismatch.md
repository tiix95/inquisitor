# inquisitor_fim_file_mismatch

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | `path` |
| Anomalie | oui |
| Alerte | aucune règle dédiée, filet `InquisitorAnomalyReported` (info) |
| Option | `watch_paths` dans `[fim]` |

## Ce qu'elle mesure

Une série par chemin surveillé, qui vaut 1 quand ce fichier ne correspond plus au hachage de la baseline, 0 sinon. C'est la version nommée de `inquisitor_fim_files_mismatch_total` : elle dit lequel des fichiers a changé sans passer par le journal. Elle n'est émise que pour les entrées **littérales** de `watch_paths`, jamais pour les globs, dont l'expansion est sous le contrôle d'un attaquant. Les valeurs du label `path` sont donc bornées par la configuration.

## Alerte associée

Aucune règle ne cible cette métrique : l'alerte de contenu se fait sur le compteur total. Elle porte le drapeau d'anomalie, donc elle est couverte par le filet `InquisitorAnomalyReported` (info), expression `inquisitor_collector_anomalies > 0`, `for: 30m`, le délai évitant qu'un run isolé ne déclenche le filet agrégé.

## Trouver la source

```bash
grep inquisitor_fim_file_mismatch /var/lib/prometheus/node-exporter/inquisitor_fim.prom
journalctl -u inquisitor@daily.service --since -2d | grep 'watched files changed'
python3 -m json.tool /var/lib/inquisitor/baseline/fim.json
```

Le fichier `.prom` liste toutes les séries avec leur label `path`, donc le chemin exact à 1. Le journal confirme le constat du dernier run. La baseline, clé `watched_files`, donne l'empreinte attendue pour ce chemin. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours.

## Faux positif

Même traitement que le compteur total : recapturez avec `inquisitor baseline --collector fim` une fois le changement examiné, ou retirez de `watch_paths` un chemin qui bouge par conception sur cet hôte.
