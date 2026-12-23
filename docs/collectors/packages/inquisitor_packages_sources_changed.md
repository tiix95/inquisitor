# inquisitor_packages_sources_changed

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorAnomalyReported` (info) |
| Option | `sources_files` dans `[packages]` |

## Ce qu'elle mesure

Chaque fichier existant de `sources_files` est haché, et l'ensemble réduit à une empreinte unique. La métrique vaut 1 quand cette empreinte diffère de celle de la baseline, 0 sinon. Elle est émise avant le test de disponibilité de dpkg, donc elle reste exposée même sur un hôte où dpkg ne répond pas. Ajouter un dépôt permet d'installer ensuite n'importe quoi par les voies normales : c'est une étape discrète, qui ne laisse ni processus ni fichier modifié derrière elle.

## Alerte associée

Aucune règle dédiée. La métrique porte le drapeau d'anomalie, donc elle est couverte par le filet `InquisitorAnomalyReported`, sévérité `info`, sur `inquisitor_collector_anomalies > 0` avec `for: 30m`. Ce délai évite de notifier un écart vu une seule fois ; le collecteur étant quotidien, le 1 reste de toute façon en place jusqu'au run suivant.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
ls -l /etc/apt/sources.list /etc/apt/sources.list.d/
python3 -m json.tool /var/lib/inquisitor/baseline/packages.json
```

Le journal porte la ligne `packages: repository definitions changed`. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours. Les mtime des fichiers de dépôts datent la modification, et la baseline contient l'empreinte considérée comme normale.

## Faux positif

Toute modification légitime de `/etc/apt/sources.list.d` — ajout d'un miroir, passage à une nouvelle version stable — met la métrique à 1 jusqu'à la recapture de la baseline. Revoyez le changement, puis `inquisitor baseline --collector packages`.
