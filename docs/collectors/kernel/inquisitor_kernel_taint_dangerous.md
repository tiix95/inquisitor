# inquisitor_kernel_taint_dangerous

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorSecurityHardeningDrift` (warning) |
| Option | aucune |

## Ce qu'elle mesure

Le nombre de bits de taint positionnés parmi les trois qui décrivent du code que le noyau n'aurait jamais dû accepter : bit 1 `forced_module`, bit 12 `out_of_tree_module`, bit 13 `unsigned_module`. La valeur va donc de 0 à 3. Toute valeur non nulle est anormale : c'est la trace que laisse un module non signé ou forcé, c'est-à-dire exactement ce que produit une insertion hostile. Le bit ne redescend jamais avant le prochain redémarrage.

## Alerte associée

`InquisitorSecurityHardeningDrift`, sévérité `warning`, `for: 30m`. Le délai évite d'alerter sur un durcissement appliqué en retard au boot ou sur une reconfiguration en cours. La règle couvre trois séries d'un coup.

```promql
inquisitor_kernel_sysctl_unexpected > 0
  or inquisitor_kernel_lsm_missing > 0
  or inquisitor_kernel_taint_dangerous > 0
```

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "dangerous kernel taint bit"
grep inquisitor_kernel_taint_bit /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

Le journal nomme chaque bit dangereux rencontré lors du run. Le fichier `.prom` donne l'état des 19 bits, utile pour voir quels bits bénins accompagnent les dangereux.

## Faux positif

Un pilote tiers (DKMS, GPU propriétaire, VirtualBox) laisse cette série non nulle en permanence. Il n'existe pas d'option pour la taire : c'est le seuil de la règle d'alerting qui doit en tenir compte sur ces hôtes.
