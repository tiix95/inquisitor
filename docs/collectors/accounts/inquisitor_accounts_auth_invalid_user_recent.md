# inquisitor_accounts_auth_invalid_user_recent

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | `window` |
| Anomalie | non |
| Alerte | aucune |
| Option | `auth_window` et `auth_log` dans `[accounts]` |

## Ce qu'elle mesure

Nombre de tentatives SSH contre un compte inexistant sur la fenêtre glissante `auth_window`, dont la valeur est reprise dans le label `window`. Sont comptées les lignes du journal SSH contenant `invalid user` ou `illegal user`. La série sépare le balayage aveugle, qui essaie `admin` ou `test`, de l'attaque ciblée : un grand nombre d'échecs avec peu de comptes inexistants signifie que l'attaquant connaît déjà des noms de comptes valides.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. Série contextuelle, à lire à côté de [`inquisitor_accounts_auth_failures_recent`](inquisitor_accounts_auth_failures_recent.md).

## Trouver la source

```bash
journalctl -u ssh -u sshd --since -1h --no-pager -o cat | grep -i 'invalid user'
grep inquisitor_accounts_auth_invalid_user_recent \
    /var/lib/prometheus/node-exporter/inquisitor_accounts.prom
```

La première commande donne les noms de comptes essayés et les adresses sources. La seconde rappelle la valeur et la fenêtre du dernier run.

## Faux positif

Un hôte exposé sur Internet voit cette valeur rester élevée en permanence sous le bruit des scanners. C'est la raison pour laquelle la série ne porte pas le drapeau d'anomalie : seul un seuil défini par site aurait un sens.
