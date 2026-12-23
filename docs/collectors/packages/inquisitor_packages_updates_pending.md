# inquisitor_packages_updates_pending

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `command_timeout` dans `[packages]` |

## Ce qu'elle mesure

Nombre de paquets qu'une mise à jour installerait : les lignes `Inst ` de `apt-get -s -q upgrade`, ou à défaut les lignes contenant `[upgradable from:` de `apt list --upgradable`. Tout se fait en simulation, donc aucun verrou en écriture n'est pris et aucune base de paquets n'est touchée. La valeur mesure le retard de l'hôte : elle n'est jamais anormale en soi, mais une valeur qui ne redescend jamais dit que personne n'applique les mises à jour.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la métrique est contextuelle. Lisez-la avec `inquisitor_packages_updates_unavailable`, qui dit si le compte a seulement pu être fait, et avec `inquisitor_packages_security_updates_pending`, qui isole ce qui presse.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
apt-get -s -q upgrade | grep '^Inst '
```

Le journal du tier `daily` situe le run et signale un échec du collecteur ; la fenêtre `--since` doit couvrir plusieurs jours. La seconde commande refait la lecture de l'agent et nomme les paquets concernés, que la métrique n'expose pas.

## Faux positif

Aucun faux positif connu : la métrique reflète l'état réel du retard de l'hôte.
