# inquisitor_packages_security_updates_pending

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `command_timeout` dans `[packages]` |

## Ce qu'elle mesure

Nombre de mises à jour en attente provenant d'un dépôt de sécurité : parmi les lignes `Inst ` de `apt-get -s -q upgrade`, celles qui contiennent `security`, sans distinction de casse. C'est le sous-ensemble de `inquisitor_packages_updates_pending` qui compte vraiment : un correctif de sécurité en attente est une vulnérabilité connue, publiée, et toujours exploitable sur cet hôte. Une valeur non nulle qui persiste plusieurs jours est le constat le plus actionnable du collecteur.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la métrique est contextuelle côté agent. C'est la bonne candidate pour une règle locale, puisque le délai acceptable entre la publication d'un correctif et son installation est une décision d'exploitation, pas une constante.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
apt-get -s -q upgrade | grep '^Inst ' | grep -i security
```

Le journal du tier `daily` situe le run et signale un échec du collecteur, avec une fenêtre `--since` de plusieurs jours. La seconde commande rejoue le comptage et nomme les paquets, que la métrique n'expose pas.

## Faux positif

Aucun faux positif connu. Vérifiez cependant `inquisitor_packages_apt_update_age_seconds` : des index périmés font sous-estimer le compte.
