# inquisitor_network_firewall_ruleset_changed

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorFirewallRulesetChanged` (warning, sans `for`) |
| Option | `command_timeout` dans `[network]` |

## Ce qu'elle mesure

Vaut 1 quand l'empreinte SHA-256 du ruleset nftables diffère de la baseline.
Elle porte sur un JSON normalisé, privé de `metainfo`, des compteurs, des
`handle` et des `elem` de sets runtime, mais pas de ceux d'un set statique :
elle répond à « le filtrage a-t-il changé », pas « un paquet est-il arrivé ».

## Alerte associée

`InquisitorFirewallRulesetChanged`, sévérité `warning` :

```promql
inquisitor_network_firewall_ruleset_changed > 0
```

Aucun `for` : la métrique reste à 1 tant que la baseline n'est pas recapturée.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep 'nftables ruleset'
nft -j list ruleset
python3 -m json.tool /var/lib/inquisitor/baseline/network.json
```

Le journal porte `nftables ruleset differs from the baseline`, sans détail : la
métrique est une empreinte, pas un diff. `nft` donne le ruleset courant.

## Faux positif

Toute modification légitime du pare-feu met la métrique à 1 jusqu'à la
recapture : `inquisitor baseline --collector network`. Un bannissement, un
rechargement qui renumérote les handles ou une mise à jour de `nftables`
laissent, eux, l'empreinte stable.
