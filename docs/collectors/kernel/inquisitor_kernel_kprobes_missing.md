# inquisitor_kernel_kprobes_missing

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `kprobes_path` |

## Ce qu'elle mesure

Le nombre de kprobes présentes dans la baseline qui ne sont plus installées. La comparaison porte sur la clé `kprobes` de la baseline du collecteur. Une sonde qui disparaît est rarement hostile, d'où l'absence de drapeau d'anomalie : c'est en général un outil de traçage qui a rendu la main, ou un redémarrage. La série n'est émise qu'une fois la baseline capturée.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle, à corréler avec `inquisitor_kernel_boot_id_changed`.

## Trouver la source

```bash
python3 -m json.tool /var/lib/inquisitor/baseline/kernel.json
cat /sys/kernel/debug/kprobes/list
```

La baseline, sous la clé `kprobes`, donne les symboles de référence. La lecture directe donne les symboles actuels : la différence est exactement ce que compte la métrique, le journal ne nommant que les sondes ajoutées.

## Faux positif

Une baseline capturée pendant une session de traçage enregistre des sondes temporaires qui disparaîtront ensuite à chaque run. Recapturez hors session : `inquisitor baseline --collector kernel`.
