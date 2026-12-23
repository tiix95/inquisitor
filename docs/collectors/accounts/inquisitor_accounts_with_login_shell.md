# inquisitor_accounts_with_login_shell

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre de comptes possédant un shell interactif. Est considéré comme shell de login tout ce qui n'appartient pas à la liste fermée `""`, `/bin/false`, `/usr/bin/false`, `/bin/nologin`, `/sbin/nologin`, `/usr/sbin/nologin`, `/usr/bin/nologin`, `/dev/null`. La valeur mesure la surface d'accès interactif de l'hôte : plus elle est haute, plus il y a de comptes par lesquels une session peut s'ouvrir. Le cas réellement suspect, un compte système à qui on rend un shell, est isolé dans [`inquisitor_accounts_system_accounts_with_shell`](inquisitor_accounts_system_accounts_with_shell.md).

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. Série contextuelle, utile pour comparer les hôtes d'un même parc.

## Trouver la source

```bash
getent passwd | awk -F: '$7 !~ /(false|nologin|null)$/ && $7 != ""'
grep inquisitor_accounts_with_login_shell \
    /var/lib/prometheus/node-exporter/inquisitor_accounts.prom
```

La première commande liste les comptes porteurs d'un shell interactif. La seconde donne la valeur du dernier run.

## Faux positif

Aucun faux positif connu.
