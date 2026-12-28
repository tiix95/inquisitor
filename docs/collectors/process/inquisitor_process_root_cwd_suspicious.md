# inquisitor_process_root_cwd_suspicious

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | aucune règle dédiée, filet `InquisitorAnomalyReported` (info, for 30m) |
| Option | `temp_dirs`, `home_prefixes`, `exempt_admin_homes` |

## Ce qu'elle mesure

Le lien `/proc/PID/cwd`, résolu uniquement pour les processus d'UID effectif 0, et seulement si `temp_dirs` ou `home_prefixes` est non vide. La valeur compte les processus root dont le répertoire de travail est sous l'un de ces préfixes. Un shell root dont le répertoire courant est `/tmp` est la signature d'une session interactive d'attaquant, pas d'un démon.

Le répertoire temporaire est jugé en premier : un cwd sous `temp_dirs` est compté ici quoi qu'il arrive. Vient ensuite la branche home, où le répertoire personnel d'un membre d'un groupe administratif est exempté par défaut et compté dans [`inquisitor_process_root_cwd_allowed`](inquisitor_process_root_cwd_allowed.md). Les groupes sont ceux de `sudo_groups`, dans la section `[accounts]`, et l'exemption s'annule avec `exempt_admin_homes = false`.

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

Un administrateur qui laisse un `sudo` ou un shell root ouvert dans son propre répertoire personnel est déjà exempté : son home est compté dans `root_cwd_allowed`, pas ici. Si cet usage alimente quand même cette série, vérifiez que le compte est bien membre d'un groupe de `sudo_groups` avec `getent group sudo`, et que `exempt_admin_homes` n'a pas été mis à `false`.

Reste le cas d'un hôte où aucun compte administratif n'a de home sous `/home`, et où la branche home ne produit que du bruit : videz `home_prefixes`. Le contrôle du répertoire temporaire continue alors de tourner.

Ne réduisez pas `temp_dirs` pour faire taire cette série : la même option borne `exe_in_temp`, et la rétrécir désarmerait une détection sans rapport. Un shell root dans `/tmp` est un constat à expliquer, pas à masquer.
