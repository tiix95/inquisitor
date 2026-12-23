# inquisitor_accounts_auth_failures_recent

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | `window` |
| Anomalie | non |
| Alerte | `InquisitorBruteForce` (info) |
| Option | `auth_window` et `auth_log` dans `[accounts]` |

## Ce qu'elle mesure

Nombre d'échecs d'authentification SSH observés sur la fenêtre glissante `auth_window`, dont la valeur est reprise dans le label `window`. La source est `journalctl -u ssh -u sshd`, avec un repli sur la queue du fichier `auth_log`. Sont comptées les lignes contenant `failed password`, `failed publickey` ou `authentication failure`. Une valeur élevée seule ne prouve rien : c'est l'échec massif suivi d'une acceptation qui compte.

## Alerte associée

`InquisitorBruteForce`, sévérité `info`.

```promql
inquisitor_accounts_auth_failures_recent > 100
```

Aucun `for` : la métrique est déjà une fenêtre glissante d'une heure par défaut, le lissage est donc dans la mesure elle-même. Le seuil de 100 est générique ; corrélez avec [`inquisitor_accounts_auth_accepted_recent`](inquisitor_accounts_auth_accepted_recent.md) avant d'agir.

## Trouver la source

```bash
journalctl -u ssh -u sshd --since -1h --no-pager -o cat | grep -i 'failed password'
grep inquisitor_accounts_auth_failures_recent \
    /var/lib/prometheus/node-exporter/inquisitor_accounts.prom
```

La première commande est la lecture de l'agent : elle donne les comptes visés et les adresses sources. La seconde rappelle la valeur et la fenêtre du dernier run.

## Faux positif

Un hôte exposé sur Internet reste en permanence au-dessus du seuil sous le bruit des scanners. Relevez le seuil de la règle par site plutôt que de couper la série. Gardez `auth_window` identique sur tout le parc : 100 échecs en une heure et 100 échecs en un jour ne sont pas le même événement.
