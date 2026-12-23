# inquisitor_collector_success

| | |
|---|---|
| Origine | [runner](README.md) (meta), écrite dans le `.prom` du collecteur |
| Type | gauge |
| Labels | `collector`, `tier` |
| Anomalie | non |
| Alerte | `InquisitorCollectorFailing` |
| Option | aucune |

## Ce qu'elle mesure

1 quand le collecteur a terminé son dernier run sans lever d'exception, 0 sinon. Le runner exécute chaque collecteur dans son propre `try`/`except` : une panne ne casse jamais l'agent, elle se déclare ici. À 0, les constats de ce collecteur sont **absents, pas à zéro** : rien ne surveille plus le domaine qu'il couvre, et aucune règle du groupe `inquisitor-findings` ne peut se déclencher pour lui.

## Alerte associée

`InquisitorCollectorFailing`, sévérité `warning`, avec une clause `for: 15m` :

```promql
inquisitor_collector_success == 0
```

Le délai de 15 minutes évite d'alerter sur un échec isolé, par exemple un outil momentanément occupé, tout en restant court devant la cadence du tier `daily`.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h
inquisitor --verbose show --collector accounts
grep inquisitor_collector_success /var/lib/prometheus/node-exporter/inquisitor_accounts.prom
```

Le journal du tier contient la trace complète de l'exception, c'est là qu'est la cause. Rejouer le collecteur à la main dit si l'échec se reproduit maintenant ; `show` n'écrit aucun `.prom` et ne touche pas à la baseline. La lecture du fichier confirme la valeur réellement publiée sur l'hôte.

## Faux positif

Aucun faux positif connu : la valeur 0 vient toujours d'une exception réelle. Attention en revanche à ne pas lire une série absente comme un échec : un collecteur désactivé en configuration voit son `.prom` supprimé, donc sa série disparaît au lieu de passer à 0.
