# inquisitor_persistence_shell_init_changed

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorPersistenceChanged` (warning) |
| Option | `shell_init_paths` et `max_hash_bytes` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre de fichiers d'initialisation de shell ajoutés ou modifiés depuis la
capture de la baseline, le suivi se faisant par `chemin:empreinte`. La série
n'est émise qu'une fois la baseline capturée. Toute valeur supérieure à zéro
est anormale : une ligne ajoutée dans un `.bashrc` ou dans `/etc/profile.d`
s'exécute à chaque ouverture de session, y compris celle de l'administrateur
qui vient enquêter.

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
journalctl -u inquisitor@slow.service --since -1h | grep shell_init
ls -l /etc/profile.d/ /etc/profile /etc/bash.bashrc
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
```

Le journal nomme les fichiers absents de la baseline, au plus 20 par run. Le
`ls` confirme la date de modification. La baseline, clé `shell_init`, donne
les empreintes de référence.

## Faux positif

Installer un paquet qui dépose un script dans `/etc/profile.d`, ou modifier
un `.bashrc`, fait monter ce compteur. Une fois le changement jugé légitime,
recapturez la baseline : `inquisitor baseline --collector persistence`.
