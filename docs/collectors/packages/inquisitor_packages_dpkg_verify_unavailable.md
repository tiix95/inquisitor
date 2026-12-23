# inquisitor_packages_dpkg_verify_unavailable

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `verify_timeout` dans `[packages]` |

## Ce qu'elle mesure

L'agent appelle `dpkg -V` pour comparer chaque fichier empaqueté à ce que dpkg a enregistré. La métrique vaut 1 quand cette commande n'a pas pu s'exécuter ou a dépassé `verify_timeout`, 0 quand la vérification a abouti. À 1, aucun fichier n'a été vérifié : `inquisitor_packages_dpkg_modified_files` n'est pas émise, et son absence ne veut pas dire que les fichiers sont intacts. C'est le cas le plus trompeur du collecteur, parce qu'une absence de contrôle ressemble à un hôte propre.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie, donc le filet `InquisitorAnomalyReported` ne la couvre pas. À surveiller explicitement : c'est elle qui dit si `InquisitorPackagedFileModified` a encore quelque chose à observer.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
time dpkg -V
```

Le journal porte la ligne `packages: dpkg -V did not run:` suivie de l'erreur renvoyée. Sur un tier `daily`, étendez `--since` sur plusieurs jours : il n'y a qu'un run par jour. La seconde commande mesure le temps réel de la vérification sur cet hôte, à comparer aux 600 secondes par défaut de `verify_timeout`.

## Faux positif

Sur un hôte à gros volume de paquets, le dépassement de délai est structurel et non un incident : montez `verify_timeout` dans `[packages]` jusqu'à couvrir le temps mesuré ci-dessus.
