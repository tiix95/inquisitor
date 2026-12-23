# inquisitor_packages_dpkg_modified_packages

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `query_batch` et `command_timeout` dans `[packages]` |

## Ce qu'elle mesure

Nombre de paquets distincts possédant au moins un fichier modifié. `dpkg -V` ne nomme pas le paquet, donc les chemins modifiés sont résolus dans un second temps par `dpkg -S`, groupés par lots de `query_batch`. Cette métrique sert à juger l'étendue d'un constat : un seul paquet touché ressemble à une mise à jour interrompue, dix paquets touchés ressemblent à autre chose. Au-delà de 2000 chemins, seuls les 2000 premiers sont résolus et la valeur devient un minorant, ce qui est dit dans le journal.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la métrique est contextuelle. C'est `inquisitor_packages_dpkg_modified_files`, et son alerte `InquisitorPackagedFileModified`, qui porte le constat.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
dpkg -S /chemin/remonte/par/le/journal
```

Le journal nomme les fichiers modifiés et, le cas échéant, porte la ligne `only the first 2000 were resolved to a package` qui signale un minorant. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours. `dpkg -S` sur chaque chemin remonté donne le nom du paquet propriétaire.

## Faux positif

Aucun faux positif connu en propre : la métrique suit `inquisitor_packages_dpkg_modified_files`, c'est là que les exclusions se règlent.
