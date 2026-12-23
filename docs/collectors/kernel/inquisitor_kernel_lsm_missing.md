# inquisitor_kernel_lsm_missing

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorSecurityHardeningDrift` (warning) |
| Option | `expected_lsm` |

## Ce qu'elle mesure

Le nombre de LSM listés dans `expected_lsm` qui n'apparaissent pas dans `/sys/kernel/security/lsm`. La comparaison se fait en minuscules. Toute valeur non nulle est anormale : désactiver AppArmor au boot supprime le confinement de tous les services d'un coup, sans rien changer d'autre de visible. La série n'est pas émise du tout quand le fichier est illisible ; c'est alors `inquisitor_kernel_lsm_unavailable` qui vaut 1.

## Alerte associée

`InquisitorSecurityHardeningDrift`, sévérité `warning`, `for: 30m`. Le délai évite de réveiller quelqu'un pour un durcissement en cours d'application.

```promql
inquisitor_kernel_sysctl_unexpected > 0
  or inquisitor_kernel_lsm_missing > 0
  or inquisitor_kernel_taint_dangerous > 0
```

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "expected security modules not active"
cat /sys/kernel/security/lsm
```

Le journal nomme les LSM attendus absents. La lecture directe du fichier confirme ce que le noyau fait réellement tourner : un LSM se désactive par la ligne de commande du noyau, donc au boot.

## Faux positif

Un hôte sans AppArmor ni SELinux, par exemple un conteneur, rend cette anomalie permanente. Videz `expected_lsm` sur ces hôtes.
