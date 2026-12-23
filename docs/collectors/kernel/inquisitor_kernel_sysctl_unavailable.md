# inquisitor_kernel_sysctl_unavailable

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `sysctl_expected` |

## Ce qu'elle mesure

Le nombre de sysctl surveillés que l'agent n'a pas pu lire sous `/proc/sys`. Une clé illisible est comptée ici et non dans `inquisitor_kernel_sysctl_unexpected` : un écart inconnu n'est pas un écart constaté. C'est une métrique de perte de visibilité, pas de sécurité de l'hôte : chaque clé comptée ici est une vérification de durcissement qui ne se fait plus. Les clés qui ne correspondent pas au motif attendu, ou qui contiennent `..`, sont ignorées en amont et n'apparaissent pas dans ce compte.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle, à consulter quand `sysctl_unexpected` reste à zéro de façon suspecte.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "security sysctl unreadable"
cat /proc/sys/kernel/yama/ptrace_scope
```

Le journal nomme chaque clé illisible. Relire le fichier `/proc/sys` correspondant à la main dit si le chemin existe vraiment : une clé mal orthographiée dans `sysctl_expected` produit exactement le même compte qu'un noyau sans l'option.

## Faux positif

Une clé qui n'existe pas sur ce noyau, par exemple un module absent, est comptée à chaque run. Retirez-la de `sysctl_expected`.
