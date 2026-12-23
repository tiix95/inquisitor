# inquisitor_kernel_kprobes_active

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `kprobes_path` |

## Ce qu'elle mesure

Le nombre de kprobes actuellement installées, compté comme les symboles distincts du troisième champ de chaque ligne de `kprobes_path` (`/sys/kernel/debug/kprobes/list`). La série n'est émise que si ce fichier existe, donc seulement quand debugfs est monté et que l'agent tourne en root. Une kprobe détourne un symbole noyau arbitraire sans charger de module ni tainter le noyau : le total est le contexte, le constat est dans `inquisitor_kernel_kprobes_unexpected`.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle.

## Trouver la source

```bash
cat /sys/kernel/debug/kprobes/list
grep inquisitor_kernel_kprobes /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

La première commande liste les sondes, le symbole sondé étant le troisième champ de la ligne. La seconde donne les séries kprobes du dernier run : leur absence totale veut dire que le fichier n'existait pas.

## Faux positif

Aucun faux positif connu. Un outil de traçage (`bpftrace`, `perf probe`) fait monter puis redescendre ce total le temps de sa session.
