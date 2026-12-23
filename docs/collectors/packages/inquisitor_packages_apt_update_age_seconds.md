# inquisitor_packages_apt_update_age_seconds

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `apt_update_stamp` et `apt_lists_dir` dans `[packages]` |

## Ce qu'elle mesure

Secondes écoulées depuis le dernier rafraîchissement réussi des index de paquets, calculées à partir du mtime de `apt_update_stamp`, avec le mtime de `apt_lists_dir` en repli. La métrique n'est émise que si l'une des deux dates existe. Un hôte dont les index ne sont plus rafraîchis ne verra jamais arriver un correctif de sécurité : les compteurs de mises à jour en attente y restent bas, non parce que l'hôte est à jour, mais parce qu'il ne sait plus ce qui est disponible.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la métrique est contextuelle côté agent. Elle se prête bien à une règle locale, le seuil raisonnable dépendant de la fréquence d'`apt update` choisie sur le parc.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
ls -l /var/lib/apt/periodic/update-success-stamp /var/lib/apt/lists
```

Le journal du tier `daily` situe le run et signale un échec du collecteur ; la fenêtre `--since` doit couvrir plusieurs jours. La seconde commande montre les deux dates que l'agent lit, dans l'ordre où il les lit.

## Faux positif

Sur un hôte dont le fichier d'horodatage n'est pas alimenté, la valeur vient du repli `apt_lists_dir` et peut paraître plus ancienne que la réalité. Pointez `apt_update_stamp` sur le fichier réellement mis à jour par le mécanisme en place.
