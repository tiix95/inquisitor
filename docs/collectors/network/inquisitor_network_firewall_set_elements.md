# inquisitor_network_firewall_set_elements

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `command_timeout` dans `[network]` |

## Ce qu'elle mesure

Nombre total d'entrées des sets nftables alimentés à l'exécution, c'est-à-dire
les objets `set` de `nft -j list ruleset` portant `flags dynamic`,
`flags timeout` ou une clé `timeout`. Les bannissements fail2ban en font
partie. Aucun drapeau d'anomalie n'est posé : un bannissement est la
contre-mesure qui fonctionne, pas un incident. La série existe pour garder la
visibilité par taux de variation.

## Alerte associée

Aucune règle dédiée, aucun drapeau d'anomalie : la métrique est purement
contextuelle. Deux mouvements restent intéressants à alerter sur votre
instance : une flambée soudaine, et une chute à zéro parce que le démon de
bannissement a été réduit au silence.

## Trouver la source

```bash
grep inquisitor_network_firewall_set_elements \
    /var/lib/prometheus/node-exporter/inquisitor_network.prom
nft -j list ruleset
```

Le fichier `.prom` donne le total du dernier run. Dans la sortie JSON, les sets
comptés sont ceux dont les `flags` contiennent `dynamic` ou `timeout` ; leurs
`elem` donnent les adresses, que la métrique n'expose pas.

## Faux positif

Aucun faux positif connu : la métrique ne porte aucun jugement.
