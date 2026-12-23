# inquisitor_kernel_selinux_enforce

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le drapeau enforcing de SELinux, lu tel quel dans `/sys/fs/selinux/enforce`. La valeur 1 veut dire que la politique est appliquée, 0 qu'elle est seulement journalisée (mode permissif). La série n'est émise que si selinuxfs est monté, donc jamais sur un hôte Debian standard qui utilise AppArmor. Un passage de 1 à 0 lève la politique sans toucher au LSM : `inquisitor_kernel_lsm_enabled{lsm="selinux"}` reste à 1.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle.

## Trouver la source

```bash
cat /sys/fs/selinux/enforce
grep inquisitor_kernel_selinux_enforce /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

La première commande donne l'état courant, 0 ou 1. La seconde dit si l'agent a produit la série au dernier run : son absence veut dire que selinuxfs n'était pas monté.

## Faux positif

Aucun faux positif connu.
