# inquisitor_process_exe_in_temp

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | `dir` |
| Anomalie | oui |
| Alerte | aucune règle dédiée, filet `InquisitorAnomalyReported` (info, for 30m) |
| Option | `temp_dirs`, `temp_exec_allowed` |

## Ce qu'elle mesure

Le chemin de l'exécutable de chaque processus, comparé aux préfixes de `temp_dirs`. Une série par entrée de `temp_dirs`, le label `dir` portant le répertoire concerné, donc une cardinalité bornée par la configuration. Toute valeur non nulle est anormale : `/tmp` et `/dev/shm` sont inscriptibles par tous, c'est là qu'atterrit une charge utile téléchargée. Un chemin qui correspond à un motif de `temp_exec_allowed` est compté dans `inquisitor_process_exe_in_temp_allowed` et n'apparaît pas ici.

## Alerte associée

Aucune règle ne cible cette métrique. Elle porte le drapeau d'anomalie, donc elle alimente `inquisitor_collector_anomalies{collector="process"}` et déclenche le filet `InquisitorAnomalyReported`, severity `info` :

```promql
inquisitor_collector_anomalies > 0
```

Le `for: 30m` évite qu'une exécution temporaire ponctuelle réveille quelqu'un.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "temporary directory"
ls -l /proc/<pid>/exe
```

Le journal du tier `fast` donne le PID, le `comm` et le chemin complet de l'exécutable, que le label `dir` ne porte pas. La lecture du lien confirme le chemin encore en vol.

## Faux positif

Ansible avec un `become` vers un compte non privilégié repousse sa charge utile de module vers `/var/tmp` et alimente cette série en permanence. Le premier correctif est côté Ansible : pointez `remote_tmp` vers un chemin hors de `temp_dirs`, le contrôle reste intact. En dernier recours, ajoutez le motif à `temp_exec_allowed`.
