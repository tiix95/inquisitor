# inquisitor_kernel_kprobes_unexpected

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorAnomalyReported` (info) |
| Option | `kprobes_path` |

## Ce qu'elle mesure

Le nombre de kprobes installées qui sont absentes de la baseline. L'agent compare les symboles lus dans `kprobes_path` à la clé `kprobes` de la baseline du collecteur. Toute valeur non nulle mérite un regard : une kprobe détourne un symbole noyau arbitraire sans charger de module ni tainter le noyau, elle est donc invisible pour `inquisitor_kernel_modules_unexpected` comme pour `inquisitor_kernel_taint`. La série n'est émise qu'une fois la baseline capturée.

## Alerte associée

Aucune règle dédiée. La série porte le drapeau d'anomalie, elle est donc comptée dans `inquisitor_collector_anomalies{collector="kernel"}` et couverte par le filet `InquisitorAnomalyReported`, sévérité `info`, `for: 30m`.

```promql
inquisitor_collector_anomalies > 0
```

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "kprobes absent from the baseline"
python3 -m json.tool /var/lib/inquisitor/baseline/kernel.json
cat /sys/kernel/debug/kprobes/list
```

Le journal nomme les symboles nouvellement sondés. La baseline, sous la clé `kprobes`, dit ce qui était sondé à la capture. La lecture directe confirme que la sonde est toujours en place au moment du triage.

## Faux positif

Une session de traçage (`bpftrace`, `perf probe`) pose des sondes temporaires qui apparaissent ici. Attendez la fin de la session, ou recapturez la baseline si les sondes sont permanentes : `inquisitor baseline --collector kernel`.
