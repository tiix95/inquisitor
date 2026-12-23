# inquisitor_logs_tool_unavailable

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | `tool` (`journalctl`, `auditctl`, `systemctl`) |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

La métrique vaut 1 quand un des trois outils dont dépend ce collecteur n'est pas installé sur l'hôte. Les valeurs du label `tool` sont les seules trois citées ci-dessus, une par section du collecteur. Aucune série n'est émise pour un outil présent.

Ce n'est pas un constat de sécurité mais une mesure de la visibilité : chaque outil absent fait sauter toute une section. Sans `journalctl`, les métriques de journal et les compteurs noyau disparaissent ; sans `auditctl`, l'état du sous-système d'audit ; sans `systemctl`, l'état des services. Une série à 1 explique donc l'absence d'autres séries, qu'il ne faut pas lire comme un hôte sain.

## Alerte associée

Aucune règle dédiée, et la métrique ne porte pas le drapeau d'anomalie : elle est purement contextuelle. Elle se consulte au moment du triage, quand une série attendue manque, pour savoir si l'hôte va bien ou si l'agent est aveugle.

## Trouver la source

```bash
grep inquisitor_logs_tool_unavailable \
    /var/lib/prometheus/node-exporter/inquisitor_logs.prom
journalctl -u inquisitor@slow.service --since -1h | grep 'not installed'
inquisitor --verbose show --collector logs
```

Le `.prom` donne l'outil concerné par son label. Le journal du tier `slow` porte le message `warning` qui nomme l'outil et la section sautée. Rejouer le collecteur à la main montre immédiatement ce qui est produit et ce qui ne l'est pas, sans écrire de `.prom`.

## Faux positif

Aucun faux positif connu. Un outil réellement absent est un fait, pas une anomalie : installez-le, ou acceptez que la section correspondante reste muette.
