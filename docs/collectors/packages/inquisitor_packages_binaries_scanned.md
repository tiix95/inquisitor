# inquisitor_packages_binaries_scanned

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `path_dirs` et `unpackaged_allowed_prefixes` dans `[packages]` |

## Ce qu'elle mesure

Nombre de binaires dont l'appartenance à un paquet a été vérifiée : les fichiers réguliers et les liens symboliques trouvés dans les répertoires de `path_dirs`, une fois retirés ceux qui tombent sous un préfixe de `unpackaged_allowed_prefixes`. Les répertoires ne sont pas parcourus en profondeur. C'est le dénominateur de `inquisitor_packages_unpackaged_binaries` : sans lui, un compte d'orphelins ne se lit pas. Une chute brutale de la valeur veut dire qu'un répertoire du PATH a disparu ou que la configuration a changé, pas que l'hôte s'est assaini.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la métrique est purement contextuelle. Elle sert à interpréter le constat porté par `inquisitor_packages_unpackaged_binaries`.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
inquisitor --verbose show --collector packages
```

Le journal du tier `daily` situe le run ; la fenêtre `--since` doit couvrir plusieurs jours puisqu'il n'y a qu'un run par jour. La seconde commande rejoue le collecteur à la main et affiche la valeur courante sans écrire de fichier `.prom` ni toucher à la baseline.

## Faux positif

Aucun faux positif connu : la métrique compte ce qui a été regardé, elle ne porte aucun jugement.
