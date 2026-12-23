# inquisitor_process_root_cwd_suspicious

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | aucune règle dédiée, filet `InquisitorAnomalyReported` (info, for 30m) |
| Option | `temp_dirs`, `home_prefixes` |

## Ce qu'elle mesure

Le lien `/proc/PID/cwd`, résolu uniquement pour les processus d'UID effectif 0, et seulement si `temp_dirs` ou `home_prefixes` est non vide. La valeur compte les processus root dont le répertoire de travail est sous l'un de ces préfixes. Un shell root dont le répertoire courant est `/tmp` est la signature d'une session interactive d'attaquant, pas d'un démon.

## Alerte associée

Aucune règle ne cible cette métrique. Elle porte le drapeau d'anomalie, donc elle alimente `inquisitor_collector_anomalies{collector="process"}` et déclenche le filet `InquisitorAnomalyReported`, severity `info` :

```promql
inquisitor_collector_anomalies > 0
```

Le `for: 30m` du filet évite qu'une commande root lancée depuis `/tmp` notifie immédiatement.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "root process works from"
ls -l /proc/<pid>/cwd
```

Le journal du tier `fast` donne le PID, le `comm` et le répertoire de travail en clair. La lecture du lien confirme que le processus y travaille toujours.

## Faux positif

Un administrateur connecté en root et travaillant dans `/home` ou `/tmp` alimente cette série. Réduisez `temp_dirs` ou `home_prefixes` si cet usage est la norme sur l'hôte.
