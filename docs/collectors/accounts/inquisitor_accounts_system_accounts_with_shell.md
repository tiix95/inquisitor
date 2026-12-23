# inquisitor_accounts_system_accounts_with_shell

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorAnomalyReported` (info) |
| Option | `system_uid_max` et `allowed_system_shell_accounts` dans `[accounts]` |

## Ce qu'elle mesure

Nombre de comptes qui cumulent trois conditions : un UID inférieur à `system_uid_max`, un shell de login, et une absence de la liste `allowed_system_shell_accounts`. Rendre un shell à `www-data` ou à `backup` transforme un compte de service, souvent sans mot de passe et jamais surveillé, en accès interactif complet. Les noms concernés sont journalisés au niveau `warning` à chaque run.

## Alerte associée

Aucune règle dédiée. La métrique porte le drapeau d'anomalie, elle est donc couverte par le filet `InquisitorAnomalyReported`, sévérité `info` :

```promql
inquisitor_collector_anomalies > 0
```

Son `for: 30m` amortit un run isolé ; les noms sont dans le journal du tier `slow`.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h \
    | grep 'system accounts with a login shell'
getent passwd | awk -F: '$3 < 1000 && $7 !~ /(false|nologin|null)$/ && $7 != ""'
```

La première commande donne directement les comptes nommés par l'agent. La seconde refait la lecture sur l'hôte, avec le défaut de `system_uid_max`.

## Faux positif

Un compte système livré avec un shell par conception alimente la série. Ajoutez son nom à `allowed_system_shell_accounts` dans la section `[accounts]` : `root` et `sync` y sont déjà par défaut.
