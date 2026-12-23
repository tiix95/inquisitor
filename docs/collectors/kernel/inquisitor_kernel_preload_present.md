# inquisitor_kernel_preload_present

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `preload_path` |

## Ce qu'elle mesure

Vaut 1 quand le fichier de préchargement du chargeur dynamique existe et a pu être lu, 0 quand il n'existe pas. Le chemin surveillé est celui de `preload_path`, `/etc/ld.so.preload` par défaut, et rien n'est émis si ce chemin n'est pas absolu. Sur un hôte sain, ce fichier est absent ou vide : la présence seule n'est pas une anomalie, c'est son contenu qui l'est, compté par `inquisitor_kernel_preload_entries`.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle, et dit si `preload_entries` a du sens au dernier run.

## Trouver la source

```bash
ls -l /etc/ld.so.preload
grep inquisitor_kernel_preload /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

La première commande dit si le fichier existe, depuis quand et avec quels droits. La seconde donne les deux séries de préchargement du dernier run : `preload_present` à 1 sans `preload_entries` est impossible, l'une ne va pas sans l'autre.

## Faux positif

Aucun faux positif connu. Un fichier vide laisse cette série à 1 avec `preload_entries` à 0, ce qui est le cas normal d'un hôte dont le fichier a existé puis été vidé.
