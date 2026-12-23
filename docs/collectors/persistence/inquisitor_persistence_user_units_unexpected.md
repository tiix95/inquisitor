# inquisitor_persistence_user_units_unexpected

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorPersistenceChanged` (warning) |
| Option | `user_unit_dirs`, `linger_dir` et `max_hash_bytes` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre d'entrées de la famille « unités utilisateur » apparues depuis la
capture de la baseline : une unité ajoutée ou modifiée sous `user_unit_dirs`,
ou un marqueur de linger ajouté dans `linger_dir`. La série n'est émise
qu'une fois la baseline capturée. Toute valeur supérieure à zéro est
anormale : une unité utilisateur n'apparaît dans aucun inventaire système, et
le linger la fait tourner sans session ouverte.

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
journalctl -u inquisitor@slow.service --since -1h | grep user_units
find /home/*/.config/systemd/user /root/.config/systemd/user -type f
ls -l /var/lib/systemd/linger/
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
```

Le journal nomme les entrées absentes de la baseline, au plus 20 par run ; un
marqueur de linger y apparaît sous la forme `linger:<nom>`. Les deux lectures
d'hôte donnent l'état courant, la baseline (clé `user_units`) la référence.

## Faux positif

Le linger est souvent légitime sur un hôte multi-utilisateur
(`loginctl enable-linger`). Une fois l'entrée jugée normale, recapturez la
baseline : `inquisitor baseline --collector persistence`.
