# inquisitor_accounts_unexpected

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorAnomalyReported` (info) |
| Option | aucune |

## Ce qu'elle mesure

Nombre d'entrées de la base des comptes absentes de la baseline. L'identité comparée est le triplet `nom:UID:shell`, donc la série couvre aussi bien un compte nouveau qu'un compte existant dont l'UID ou le shell a changé. Un compte créé hors procédure, ou un compte de service à qui on vient de donner un shell, apparaît ici au run suivant. Les noms sont journalisés au niveau `warning`.

## Alerte associée

Aucune règle dédiée. La métrique porte le drapeau d'anomalie, elle est donc couverte par le filet `InquisitorAnomalyReported`, sévérité `info` :

```promql
inquisitor_collector_anomalies > 0
```

Son `for: 30m` laisse passer une création de compte suivie d'une recapture immédiate de la baseline.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep 'accounts not in baseline'
python3 -m json.tool /var/lib/inquisitor/baseline/accounts.json
```

La première commande nomme les comptes en écart. La seconde montre ce que l'hôte considère comme normal, et sa date de modification est la date de capture.

## Faux positif

Toute création ou modification légitime de compte reste comptée jusqu'à la recapture de la baseline :

```bash
inquisitor baseline --collector accounts
```
