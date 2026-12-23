# inquisitor_packages_packages_installed

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre de paquets installés sur l'hôte, d'après `dpkg-query -W -f '${Package}\n'`. C'est la taille de l'inventaire, donc le dénominateur des deux métriques de dérive qui l'accompagnent. Aucune valeur n'est anormale en soi : ce qui se lit, c'est la comparaison entre hôtes d'un même rôle et le saut d'un jour à l'autre. Si la commande ne s'exécute pas, la valeur tombe à 0 et les métriques de dérive ne sont pas émises du tout.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la métrique est purement contextuelle, faite pour un tableau de bord et pour la corrélation.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
dpkg-query -W -f '${Package}\n' | wc -l
```

Le journal du tier `daily` situe le run et signale un échec éventuel du collecteur ; la fenêtre `--since` doit couvrir plusieurs jours puisqu'il n'y a qu'un run quotidien. La seconde commande refait exactement la lecture de l'agent et doit donner le même nombre.

## Faux positif

Aucun faux positif connu : la métrique ne déclenche rien.
