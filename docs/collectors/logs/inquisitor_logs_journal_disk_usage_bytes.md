# inquisitor_logs_journal_disk_usage_bytes

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Espace disque occupé par le journal systemd, en octets. Le collecteur lance `journalctl --disk-usage --no-pager` et convertit la taille lisible qu'il imprime. Si `journalctl` n'est pas installé, la série n'existe pas et `inquisitor_logs_tool_unavailable{tool="journalctl"}` vaut 1 à la place.

La valeur monte lentement en fonctionnement normal. Une chute brutale est la trace d'un vacuum : quelqu'un a raccourci le journal, par `journalctl --vacuum-time` ou `--vacuum-size`, pour en faire disparaître des lignes.

## Alerte associée

Aucune règle dédiée et aucun drapeau d'anomalie : la métrique est contextuelle. C'est une requête de triage, à regarder sur plusieurs heures quand un effacement de traces est suspecté.

## Trouver la source

```bash
journalctl --disk-usage
journalctl -u inquisitor@slow.service --since -1h
ls -l /var/log/journal/*/
```

La première commande refait exactement la lecture de l'agent. Le journal du tier `slow` signale en `warning` si la taille n'a pas pu être analysée. Le listing montre quels fichiers de journal ont disparu, ce qui explique la baisse.

## Faux positif

Aucun faux positif connu. Un `SystemMaxUse=` atteint fait plafonner la valeur, et le nettoyage automatique de journald produit des baisses régulières qui ne sont pas des effacements de traces.
