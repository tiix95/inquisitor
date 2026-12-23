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

Le nombre de sysctl surveillés dont la valeur lue diffère de la valeur attendue. Pour chaque paire clé=valeur de `sysctl_expected`, l'agent lit le fichier correspondant sous `/proc/sys`, les points de la clé devenant des slashs, puis compare. Le binaire `sysctl` n'est jamais invoqué. Toute valeur non nulle est anormale : désactiver `kernel.yama.ptrace_scope` ou activer `net.ipv4.ip_forward` sont des préparatifs classiques d'injection dans un processus ou de rebond réseau.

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

Un hôte qui route ou forwarde légitimement du trafic fait échouer `net.ipv4.ip_forward=0` à chaque run. Retirez la paire concernée de `sysctl_expected` plutôt que de laisser une anomalie permanente.
