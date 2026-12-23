# inquisitor_kernel_lsm_enabled

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | `lsm` |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Une série à 1 par Linux Security Module actif dans le noyau en cours. La liste est lue dans `/sys/kernel/security/lsm`, séparée par des virgules, et chaque nom est mis en minuscules : le label `lsm` vaut par exemple `apparmor`, `capability`, `lockdown` ou `yama`. Les valeurs dépendent donc du noyau installé, pas de la configuration de l'agent. Cette série dit ce qui tourne ; `inquisitor_kernel_lsm_missing` dit ce qui manque.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle, et sert à expliquer un `lsm_missing` non nul.

## Trouver la source

```bash
cat /sys/kernel/security/lsm
grep inquisitor_kernel_lsm_enabled /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

La première commande donne la liste exacte telle que le noyau l'expose. La seconde liste les modules vus au dernier run : une série qui disparaît entre deux runs est un LSM désactivé au dernier boot.

## Faux positif

Aucun faux positif connu : la métrique recopie la liste du noyau.
