# inquisitor_kernel_lsm_unavailable

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Vaut 1 quand `/sys/kernel/security/lsm` n'a pas pu être lu. Dans ce cas `inquisitor_kernel_lsm_missing` n'est pas émis du tout : l'agent ne sait pas si les LSM attendus tournent, il ne prétend donc pas qu'ils manquent. La série est absente du fichier `.prom` quand la lecture réussit, elle ne passe pas à 0. C'est une perte de visibilité sur le confinement, pas un constat de sécurité.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle, et explique la disparition de `inquisitor_kernel_lsm_missing`.

## Trouver la source

```bash
cat /sys/kernel/security/lsm
grep inquisitor_kernel_lsm /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

La première commande dit si le fichier existe et qui peut le lire : securityfs n'est pas toujours monté. La seconde montre quelles séries LSM l'agent a réussi à produire au dernier run.

## Faux positif

Un hôte dont securityfs n'est pas monté laisse cette série à 1 en permanence. Aucune option du collecteur ne change cela.
