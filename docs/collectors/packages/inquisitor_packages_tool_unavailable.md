# inquisitor_packages_tool_unavailable

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | `tool` (valeur `dpkg`) |
| Anomalie | non |
| Alerte | aucune |
| Option | `command_timeout` dans `[packages]` |

## Ce qu'elle mesure

L'agent lance `dpkg --version` avant tout contrôle de provenance. La métrique vaut 1 quand cette commande ne s'exécute pas, 0 sinon. À 1, tous les contrôles qui suivent sont sautés : aucune vérification de fichiers, aucun inventaire, aucune mise à jour en attente. Les deux métriques de dépôts, elles, sont émises avant ce test et restent donc disponibles. Un 1 ici n'est pas une alerte de sécurité, c'est une perte de visibilité : les séries à zéro qui l'accompagnent ne prouvent plus rien.

## Alerte associée

Aucune règle dédiée. La métrique ne porte pas le drapeau d'anomalie, donc `InquisitorAnomalyReported` ne la couvre pas non plus. Elle fait partie de l'inventaire de visibilité dégradée décrit dans le guide d'alerting : surveillez-la avec les autres séries `*_tool_unavailable`.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
dpkg --version
```

La première commande remonte la ligne `packages: dpkg is not available, provenance checks are skipped`. Sur un tier `daily`, le collecteur ne tourne qu'une fois par jour : la fenêtre `--since` doit couvrir plusieurs jours pour attraper le run concerné. La seconde refait la lecture de l'agent, sous le même utilisateur que l'unité si possible.

## Faux positif

Aucun faux positif connu. Sur un hôte sans dpkg, c'est la réalité : désactivez le collecteur dans la section `[packages]` plutôt que de laisser la série à 1 en permanence.
