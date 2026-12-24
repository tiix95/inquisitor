# inquisitor_kernel_sysctl_unexpected

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorSecurityHardeningDrift` (warning) |
| Option | `sysctl_expected` |

## Ce qu'elle mesure

Le nombre de sysctl surveillés dont la valeur lue ne satisfait pas son entrée. Pour chaque entrée de `sysctl_expected`, écrite `clé=valeur`, `clé>=valeur` ou `clé<=valeur`, l'agent lit le fichier correspondant sous `/proc/sys`, les points de la clé devenant des slashs, puis compare. Le binaire `sysctl` n'est jamais invoqué. Toute valeur non nulle est anormale : désactiver `kernel.yama.ptrace_scope` ou activer `net.ipv4.ip_forward` sont des préparatifs classiques d'injection dans un processus ou de rebond réseau.

Une valeur qui dépasse l'attendu dans la direction déclarée par l'opérateur ne compte pas ici : elle alimente [`inquisitor_kernel_sysctl_stricter`](inquisitor_kernel_sysctl_stricter.md). Une entrée en égalité stricte, elle, n'accorde jamais ce traitement, y compris à une valeur plus dure : la rigueur d'un sysctl n'est pas déductible de son nombre.

## Alerte associée

`InquisitorSecurityHardeningDrift`, sévérité `warning`, `for: 30m`. Le délai laisse passer un durcissement appliqué tardivement au boot ou une reconfiguration en cours.

```promql
inquisitor_kernel_sysctl_unexpected > 0
  or inquisitor_kernel_lsm_missing > 0
  or inquisitor_kernel_taint_dangerous > 0
```

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "security sysctl"
grep inquisitor_kernel_sysctl_value /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

Le journal donne la clé, sa valeur courante et la valeur attendue, en clair. Le fichier `.prom` permet de comparer d'un coup d'œil toutes les clés numériques surveillées.

## Faux positif

Un hôte qui route ou forwarde légitimement du trafic fait échouer `net.ipv4.ip_forward=0` à chaque run. Déclarez la valeur réelle de cet hôte, `net.ipv4.ip_forward=1` sur un hyperviseur, plutôt que de retirer la clé : un routage qui s'arrête reste alors visible. Sur un hôte durci au-delà du défaut, `kernel.yama.ptrace_scope=2` et `kernel.kptr_restrict=2` satisfont les entrées `>=1` livrées par défaut et ne comptent plus ici.
