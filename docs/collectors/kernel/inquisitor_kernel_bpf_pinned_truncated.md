# inquisitor_kernel_bpf_pinned_truncated

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `bpf_max_entries` |

## Ce qu'elle mesure

Vaut 1 quand le parcours du système de fichiers BPF a atteint le plafond `bpf_max_entries` (2000 par défaut) et s'est arrêté avant la fin. Le plafond existe pour qu'un bpffs hostile ou énorme ne transforme jamais ce collecteur `fast` en parcours de système de fichiers. Tant que cette série vaut 1, `inquisitor_kernel_bpf_pinned` est un minorant et la comparaison à la baseline porte sur un inventaire partiel : les constats BPF deviennent peu fiables.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle, et qualifie la fiabilité des trois autres séries BPF.

## Trouver la source

```bash
find /sys/fs/bpf -maxdepth 4 ! -type d | wc -l
grep inquisitor_kernel_bpf_pinned /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

La première commande donne le nombre réel de pins, à comparer au plafond configuré. La seconde montre le compte retenu par l'agent, qui s'arrête exactement au plafond quand la troncature a eu lieu.

## Faux positif

Un hôte qui épingle légitimement plus de pins que le plafond laisse cette série à 1 en permanence. Augmentez `bpf_max_entries` en gardant à l'esprit que le parcours se fait à chaque minute.
