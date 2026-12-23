# inquisitor_persistence_units_unexpected

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorPersistenceChanged` (warning) |
| Option | aucune |

## Ce qu'elle mesure

Le nombre d'unités systemd activées qui ne figurent pas dans la baseline, la
liste courante venant de `systemctl list-unit-files --state=enabled`. La
série n'est émise qu'une fois la baseline capturée. Toute valeur supérieure à
zéro est anormale : un `systemctl enable` est le moyen le plus durable de
faire repartir du code à chaque démarrage.

## Alerte associée

`InquisitorPersistenceChanged`, sévérité `warning`, sans `for` : un point
d'entrée d'exécution ajouté ne redevient pas normal avec le temps.

```promql
inquisitor_persistence_units_unexpected > 0
  or inquisitor_persistence_cron_unexpected > 0
  or inquisitor_persistence_shell_init_changed > 0
  or inquisitor_persistence_boot_hooks_changed > 0
  or inquisitor_persistence_user_units_unexpected > 0
```

Elle couvre cinq séries : interrogez chacune pour savoir laquelle a
déclenché.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep units_enabled
systemctl list-unit-files --state=enabled --no-legend --no-pager --plain
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
```

Le journal nomme les unités absentes de la baseline, au plus 20 par run. La
deuxième commande rejoue la lecture de l'agent. La baseline, clé
`units_enabled`, dit ce que l'hôte considère comme normal.

## Faux positif

Installer un paquet qui active une unité fait monter ce compteur. Une fois
l'unité jugée légitime, recapturez la baseline :
`inquisitor baseline --collector persistence`.
