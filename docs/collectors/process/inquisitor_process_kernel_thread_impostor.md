# inquisitor_process_kernel_thread_impostor

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | aucune règle dédiée, filet `InquisitorAnomalyReported` (info, for 30m) |
| Option | `kernel_thread_names` |

## Ce qu'elle mesure

Le champ `Name` de `/proc/PID/status`, comparé aux préfixes de `kernel_thread_names`, croisé avec le lien `exe` et le `PPid`. Est compté comme imposteur un processus qui porte un nom de thread noyau tout en ayant un lien `exe` résolvable, ou qui ne descend pas du PID 2. Un vrai thread noyau n'a aucun exécutable à montrer et descend de `kthreadd` : se nommer `kworker/u8:2` est le camouflage le plus courant dans une sortie de `ps`.

## Alerte associée

Aucune règle ne cible cette métrique. Elle porte le drapeau d'anomalie, donc elle alimente `inquisitor_collector_anomalies{collector="process"}` et déclenche le filet `InquisitorAnomalyReported`, severity `info` :

```promql
inquisitor_collector_anomalies > 0
```

Le `for: 30m` est celui du filet générique, pas un seuil propre à ce contrôle.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "impersonates a kernel thread"
ls -l /proc/<pid>/exe
```

Le journal du tier `fast` donne le PID, le `comm` usurpé et la cible du lien `exe`. La lecture du lien tranche : un vrai thread noyau n'a pas de cible lisible, un imposteur pointe sur un fichier.

## Faux positif

Aucun faux positif connu. Un nom légitime manquant de `kernel_thread_names` ne crée pas de constat : le contrôle ne se déclenche que sur les noms listés.
