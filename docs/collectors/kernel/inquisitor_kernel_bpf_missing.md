# inquisitor_kernel_bpf_missing

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `bpf_pin_dir` |

## Ce qu'elle mesure

Le nombre d'objets BPF épinglés présents dans la baseline qui ont disparu du système de fichiers BPF. La comparaison porte sur la clé `bpf_pins` de la baseline du collecteur. Un pin qui disparaît traduit le plus souvent un service redémarré ; il n'est pas marqué comme anomalie pour cette raison. La série n'est émise qu'une fois la baseline capturée.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle, à lire avec `inquisitor_kernel_bpf_unexpected` : les deux séries montent ensemble quand un service réépingle ses objets sous un nouveau nom.

## Trouver la source

```bash
python3 -m json.tool /var/lib/inquisitor/baseline/kernel.json
find /sys/fs/bpf -maxdepth 4 ! -type d
```

La baseline, sous la clé `bpf_pins`, donne la liste de référence. Le `find` donne la liste actuelle : la différence entre les deux est exactement ce que compte la métrique, le journal ne nommant que les pins ajoutés.

## Faux positif

Un hôte qui utilise Cilium, systemd-oomd ou tout autre consommateur de BPF voit ses pins varier au gré des redémarrages de service. Recapturez la baseline une fois l'état stabilisé : `inquisitor baseline --collector kernel`.
