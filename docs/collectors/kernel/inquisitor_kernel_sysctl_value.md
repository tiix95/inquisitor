# inquisitor_kernel_sysctl_value

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | `key` |
| Anomalie | non |
| Alerte | aucune |
| Option | `sysctl_expected` |

## Ce qu'elle mesure

La valeur actuelle de chaque sysctl de sécurité surveillé, quand elle s'analyse comme un entier décimal unique. Le label `key` porte le nom du sysctl, par exemple `kernel.yama.ptrace_scope` : les clés présentes sont exactement celles de `sysctl_expected`. Une clé dont la valeur n'est pas un entier simple n'apparaît pas ici, mais reste comparée dans `inquisitor_kernel_sysctl_unexpected`. Cette série sert à voir la valeur réelle et son historique, pas à juger l'écart.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle, et sert à savoir quelle valeur a déclenché `InquisitorSecurityHardeningDrift`.

## Trouver la source

```bash
cat /proc/sys/kernel/yama/ptrace_scope
grep inquisitor_kernel_sysctl_value /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

Chaque clé est lue dans `/proc/sys`, les points du nom devenant des slashs ; adaptez le chemin à la clé qui vous intéresse. Le fichier `.prom` liste toutes les clés surveillées et leur valeur au dernier run.

## Faux positif

Aucun faux positif connu : la métrique recopie une valeur sans la comparer à l'attendue.
