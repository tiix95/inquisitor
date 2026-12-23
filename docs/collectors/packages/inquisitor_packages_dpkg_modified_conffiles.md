# inquisitor_packages_dpkg_modified_conffiles

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `include_conffiles` dans `[packages]` |

## Ce qu'elle mesure

Nombre de fichiers de configuration modifiés parmi les fichiers livrés par un paquet : les lignes de `dpkg -V` dont le type, en colonne 10, vaut `c`. Un conffile qui change est la normale sur tout hôte configuré, c'est même sa raison d'être, donc ces fichiers sont comptés ici et exclus du compteur d'anomalie. La valeur sert de contexte : une hausse brutale sur un parc homogène mérite un regard, un chiffre stable et non nul est attendu.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la métrique est purement contextuelle. Si vous voulez qu'un conffile modifié déclenche, passez `include_conffiles` à `true` et ces fichiers rejoignent `inquisitor_packages_dpkg_modified_files`, donc `InquisitorPackagedFileModified`.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
dpkg -V | grep '^..........c'
```

Le journal ne nomme que les fichiers comptés comme modifiés, pas les conffiles exclus : c'est la seconde commande qui les liste, en filtrant sur le type `c` en colonne 10 de `dpkg -V`. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours pour attraper le bon run.

## Faux positif

Aucun faux positif connu : la métrique existe précisément pour sortir du compteur d'anomalie les changements légitimes de configuration.
