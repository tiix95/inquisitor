# inquisitor_accounts_duplicate_uid

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorAnomalyReported` (info) |
| Option | aucune |

## Ce qu'elle mesure

Écart entre le nombre d'entrées de la base des comptes et le nombre d'UID distincts. Une valeur supérieure à zéro signifie qu'au moins deux noms de compte partagent le même UID. Deux noms sur un même UID, ce sont deux jeux d'identifiants, deux mots de passe et deux jeux de clés SSH pour une seule identité noyau : l'un des deux accès peut être révoqué sans que l'autre le soit.

## Alerte associée

Aucune règle dédiée. La métrique porte le drapeau d'anomalie, elle est donc couverte par le filet `InquisitorAnomalyReported`, sévérité `info` :

```promql
inquisitor_collector_anomalies > 0
```

Son `for: 30m` évite qu'un run isolé ne réveille quelqu'un ; le détail se lit dans les métriques individuelles et dans le journal du tier `slow`.

## Trouver la source

```bash
getent passwd | cut -d: -f3 | sort | uniq -d
inquisitor --verbose show --collector accounts
```

La première commande donne les UID portés par plusieurs comptes. La seconde rejoue le collecteur pour vérifier que le constat tient toujours.

## Faux positif

Aucun faux positif connu. Il n'y a pas d'option de filtre : un UID partagé se corrige dans la base des comptes.
