# inquisitor_persistence_boot_hooks_changed

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorPersistenceChanged` (warning) |
| Option | `boot_hook_paths` et `max_hash_bytes` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre de fichiers de hook de boot ou de périphérique ajoutés ou modifiés
depuis la capture de la baseline, le suivi se faisant par `chemin:empreinte`.
La série n'est émise qu'une fois la baseline capturée. Toute valeur
supérieure à zéro est anormale : une règle udev déclenche du code au
branchement d'un périphérique, et un fichier déposé dans `/etc/ld.so.conf.d`
ajoute un répertoire de bibliothèques où il suffit de placer un `.so`
homonyme.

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
journalctl -u inquisitor@slow.service --since -1h | grep boot_hooks
ls -l /etc/rc.local /etc/update-motd.d/ /etc/udev/rules.d/ /etc/ld.so.conf.d/
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
```

Le journal nomme les fichiers absents de la baseline, au plus 20 par run. Le
`ls` confirme la date de modification. La baseline, clé `boot_hooks`, donne
les empreintes de référence.

## Faux positif

Mettre à jour un paquet qui dépose une règle udev, un script motd ou un
fichier dans `/etc/ld.so.conf.d` fait monter ce compteur. Une fois le
changement jugé légitime, recapturez la baseline :
`inquisitor baseline --collector persistence`.
