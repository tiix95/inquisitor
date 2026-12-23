# inquisitor_kernel_bpf_unexpected

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorAnomalyReported` (info) |
| Option | `bpf_pin_dir` |

## Ce qu'elle mesure

Le nombre d'objets BPF épinglés absents de la baseline. L'agent compare les chemins trouvés sous `bpf_pin_dir` à la clé `bpf_pins` de la baseline du collecteur. Un pin inattendu mérite un regard : un programme BPF épinglé survit au processus qui l'a chargé et peut lire ou réécrire du trafic et des appels système sans charger le moindre module. La série n'est émise qu'une fois la baseline capturée.

## Alerte associée

Aucune règle dédiée. La série porte le drapeau d'anomalie, elle est donc comptée dans `inquisitor_collector_anomalies{collector="kernel"}` et couverte par le filet `InquisitorAnomalyReported`, sévérité `info`, `for: 30m`.

```promql
inquisitor_collector_anomalies > 0
```

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "pinned BPF objects absent"
python3 -m json.tool /var/lib/inquisitor/baseline/kernel.json
find /sys/fs/bpf -maxdepth 4 ! -type d
```

Le journal nomme les pins apparus. La baseline, sous la clé `bpf_pins`, dit ce qui était là à la capture. Le `find` refait le parcours de l'agent pour confirmer.

## Faux positif

Un hôte qui utilise Cilium, systemd-oomd ou tout autre consommateur de BPF voit ses pins varier au gré des redémarrages de service. Recapturez la baseline une fois l'état stabilisé : `inquisitor baseline --collector kernel`.
