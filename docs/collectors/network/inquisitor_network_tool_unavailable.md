# inquisitor_network_tool_unavailable

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | `tool` (`ss`, `nft`) |
| Anomalie | non |
| Alerte | aucune |
| Option | `command_timeout` dans `[network]` |

## Ce qu'elle mesure

Vaut 1 quand l'outil nommé par le label est absent, a échoué ou a dépassé son
délai. Pour `tool="ss"`, le collecteur se rabat sur la lecture directe de
`/proc/net/tcp`, `/proc/net/tcp6`, `/proc/net/udp` et `/proc/net/udp6` : les
métriques d'écoute restent produites. Pour `tool="nft"`, il n'y a aucun repli
et les cinq métriques de pare-feu ne sont plus émises du tout. Une métrique
absente ne se distingue pas d'un hôte sain : c'est cette série qui dit que la
mesure est perdue, pas l'hôte en danger.

## Alerte associée

Aucune règle dédiée. La métrique ne porte pas le drapeau d'anomalie, donc le
filet `InquisitorAnomalyReported` ne la voit pas non plus. Elle est purement
contextuelle : on la consulte quand une métrique de pare-feu a disparu, pour
savoir si c'est `nft` qui manque.

## Trouver la source

```bash
grep inquisitor_network_tool_unavailable \
    /var/lib/prometheus/node-exporter/inquisitor_network.prom
ss -H -lntup
nft -j list ruleset
```

Le fichier `.prom` donne lequel des deux outils est à 1. Les deux commandes
suivantes sont exactement celles que lance l'agent : si elles échouent dans
votre shell, elles échouent aussi dans le sien.

## Faux positif

Aucun faux positif connu. Sur un hôte en iptables historique, `nft` est
réellement absent : l'état est exact, le collecteur est dégradé.
