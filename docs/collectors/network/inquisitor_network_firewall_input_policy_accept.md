# inquisitor_network_firewall_input_policy_accept

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `command_timeout` dans `[network]` |

## Ce qu'elle mesure

Nombre de chaînes de type `filter` accrochées au hook `input` dont la politique
est `accept`, comptées dans la sortie de `nft -j list ruleset`. Une politique
d'entrée en `accept` rend toute règle de blocage contournable par un port
qu'aucune règle ne couvre : le filtrage n'est alors plus une allowlist. Zéro
est la valeur attendue sur un hôte filtré par défaut.

## Alerte associée

Aucune règle dédiée, aucun drapeau d'anomalie : la métrique est contextuelle.
Un basculement de politique change la structure du ruleset, donc il fait passer
[`inquisitor_network_firewall_ruleset_changed`](inquisitor_network_firewall_ruleset_changed.md)
à 1, et c'est cette métrique-là qui déclenche une alerte.

## Trouver la source

```bash
grep inquisitor_network_firewall_input_policy_accept \
    /var/lib/prometheus/node-exporter/inquisitor_network.prom
nft -j list ruleset
```

Le fichier `.prom` donne le compte du dernier run. Dans la sortie JSON, les
chaînes concernées sont celles qui portent à la fois `"type": "filter"`,
`"hook": "input"` et `"policy": "accept"`.

## Faux positif

Aucun faux positif connu. Sur un hôte qui filtre volontairement en sortie
uniquement, la valeur est non nulle et exacte : c'est une décision de
configuration, pas une erreur de mesure.
