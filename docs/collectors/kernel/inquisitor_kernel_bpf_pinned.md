# inquisitor_kernel_bpf_pinned

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `bpf_pin_dir`, `bpf_max_entries` |

## Ce qu'elle mesure

Le nombre d'objets BPF épinglés dans le système de fichiers BPF. L'agent parcourt `bpf_pin_dir` (`/sys/fs/bpf`) en largeur, profondeur maximale 4, et s'arrête à `bpf_max_entries` pins. La série n'est émise que si ce répertoire existe. Elle donne le total brut : un programme BPF épinglé survit au processus qui l'a chargé et peut lire ou réécrire du trafic et des appels système sans aucun module. Le constat de sécurité est dans `inquisitor_kernel_bpf_unexpected`.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle.

## Trouver la source

```bash
find /sys/fs/bpf -maxdepth 4 ! -type d
grep inquisitor_kernel_bpf /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

La première commande refait le parcours de l'agent et nomme les pins. La seconde donne les quatre séries BPF du dernier run, dont `bpf_pinned_truncated` qui dit si le compte est complet.

## Faux positif

Aucun faux positif connu. Le total varie normalement sur un hôte qui utilise Cilium, systemd-oomd ou tout autre consommateur de BPF.
