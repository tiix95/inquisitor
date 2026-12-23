# inquisitor_process_exe_unreadable

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | `InquisitorProcessVisibilityDegraded` (warning, for 15m) |
| Option | aucune |

## Ce qu'elle mesure

Les lectures du lien `/proc/PID/exe` qui ont échoué en `PermissionError`. La valeur compte les processus dont l'exécutable est resté invisible à l'agent. Ce n'est pas un indice de compromission, mais une mesure de la visibilité de l'agent : plus elle est haute, moins `exe_deleted`, `memfd_exec`, `exe_in_temp` et `exe_unexpected_path` voient quoi que ce soit.

## Alerte associée

`InquisitorProcessVisibilityDegraded`, severity `warning` :

```promql
inquisitor_process_exe_unreadable
  / clamp_min(inquisitor_process_processes_total, 1) > 0.5
```

Elle se déclenche quand plus de la moitié des processus sont aveugles. Le `for: 15m` écarte un pic transitoire pendant le démarrage de l'hôte.

## Trouver la source

```bash
grep inquisitor_process_exe_unreadable \
    /var/lib/prometheus/node-exporter/inquisitor_process.prom
systemctl show inquisitor@fast.service -p CapabilityBoundingSet
```

Le fichier `.prom` donne la valeur du dernier run. La liste des capacités dit si l'unité installée accorde bien `CAP_SYS_PTRACE` et `CAP_DAC_READ_SEARCH` : leur absence est la cause habituelle.

## Faux positif

Aucun faux positif : la valeur est exacte. Un agent sans `CAP_SYS_PTRACE` fait monter cette série au lieu de produire des constats. Rétablissez les capacités de l'unité plutôt que d'ignorer l'alerte.
