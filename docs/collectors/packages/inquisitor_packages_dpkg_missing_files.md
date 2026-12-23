# inquisitor_packages_dpkg_missing_files

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `include_missing` dans `[packages]` |

## Ce qu'elle mesure

Nombre de fichiers qu'un paquet a livrés mais que dpkg ne trouve plus sur le disque : les lignes de `dpkg -V` dont les neuf caractères d'attributs valent `missing`. Ces fichiers sont comptés ici et, tant que `include_missing` est à `false`, exclus du compteur d'anomalie. La raison est qu'une installation minimale en manque légitimement des milliers, mais sur un hôte normalement installé un fichier empaqueté qui disparaît est un signal réel.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la métrique est contextuelle par défaut. Sur un hôte où un fichier empaqueté manquant a un sens, alertez directement sur cette série, ou passez `include_missing` à `true` pour que ces fichiers rejoignent `inquisitor_packages_dpkg_modified_files` et son alerte `InquisitorPackagedFileModified`.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
dpkg -V | grep '^missing'
dpkg -S /chemin/absent
```

Le journal ne nomme pas les fichiers absents tant qu'ils sont exclus du compteur d'anomalie : c'est `dpkg -V` qui les liste. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours. `dpkg -S` rattache un chemin absent à son paquet, à réinstaller si l'absence n'est pas voulue.

## Faux positif

Un hôte construit avec des règles `path-exclude` — toute image de conteneur, toute installation minbase — manque légitimement ses fichiers de documentation. Laissez `include_missing` à `false` sur ces hôtes et lisez la valeur comme un chiffre de référence, pas comme un constat.
