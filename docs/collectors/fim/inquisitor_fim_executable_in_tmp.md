# inquisitor_fim_executable_in_tmp

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | aucune règle dédiée, filet `InquisitorAnomalyReported` (info) |
| Option | `temp_dirs` dans `[fim]` |

## Ce qu'elle mesure

Le parcours unique relève les fichiers réguliers portant un des bits `0o111` sous une racine de `temp_dirs`. La valeur les compte. Toute valeur non nulle est anormale : rien de légitime n'a besoin d'être exécutable dans `/tmp` ou `/dev/shm`, et un outil déposé là est le mode opératoire le plus courant après une première exécution de code.

## Alerte associée

Aucune règle ne cible cette métrique. Elle porte le drapeau d'anomalie, donc elle est couverte par le filet `InquisitorAnomalyReported` (info), expression `inquisitor_collector_anomalies > 0`, `for: 30m`, le délai évitant qu'un run isolé ne déclenche le filet agrégé.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep 'executable in temporary directory'
ls -l /tmp /dev/shm /var/tmp
dpkg -S /tmp/installer
```

La ligne de journal nomme chaque exécutable trouvé, au plus 20 par constat. `ls -l` montre ce qui reste dans les répertoires temporaires et depuis quand. `dpkg -S` confirme qu'aucun paquet ne revendique le chemin. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours, et un fichier vu hier peut avoir déjà disparu.

## Faux positif

Un installateur ou un script de construction qui travaille dans `/tmp` est compté le temps qu'il y séjourne. Faites-le travailler ailleurs, ou retirez le répertoire concerné de `temp_dirs`. Cette métrique ne se compare pas à la baseline, la recapture n'a donc aucun effet sur elle.
