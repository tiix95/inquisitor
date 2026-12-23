# inquisitor_network_firewall_rules

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `command_timeout` dans `[network]` |

## Ce qu'elle mesure

Nombre de règles du ruleset nftables, compté comme le nombre d'objets portant
une clé `rule` dans la sortie de `nft -j list ruleset`. La valeur donne la
taille du filtrage en place. Une chute brutale vers 0 veut dire qu'un pare-feu
a été vidé ; la métrique n'est pas émise du tout quand `nft` est absent, ce qui
est un cas différent et se lit dans
[`inquisitor_network_tool_unavailable`](inquisitor_network_tool_unavailable.md).

## Alerte associée

Aucune règle dédiée, aucun drapeau d'anomalie : la métrique est purement
contextuelle, à suivre par variation. Le changement de politique est détecté
par [`inquisitor_network_firewall_ruleset_changed`](inquisitor_network_firewall_ruleset_changed.md).

## Trouver la source

```bash
grep inquisitor_network_firewall_rules \
    /var/lib/prometheus/node-exporter/inquisitor_network.prom
nft -j list ruleset
```

Le fichier `.prom` donne le compte du dernier run. `nft -j list ruleset` est
exactement la lecture faite par l'agent : les objets `rule` y sont visibles un
à un.

## Faux positif

Aucun faux positif connu : la métrique ne porte aucun jugement.
