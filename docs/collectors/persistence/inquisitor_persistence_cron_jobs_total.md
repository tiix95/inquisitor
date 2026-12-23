# inquisitor_persistence_cron_jobs_total

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `cron_paths` et `max_hash_bytes` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre d'entrées cron suivies : les fichiers correspondant à `cron_paths`,
globs compris, chacun haché et suivi sous la forme `chemin:empreinte`. La
liste par défaut couvre `/etc/crontab`, `/etc/cron.d/*`, les répertoires
`/etc/cron.hourly` à `/etc/cron.monthly` et `/var/spool/cron/crontabs/*`.
C'est un inventaire : éditer une crontab ne change pas ce total mais fait
monter `cron_unexpected`. Aucune valeur n'est anormale en soi.

## Alerte associée

Aucune règle ne cible cette série, et elle ne porte pas le drapeau
d'anomalie : elle est purement contextuelle. Le constat est porté par
[`inquisitor_persistence_cron_unexpected`](inquisitor_persistence_cron_unexpected.md).

## Trouver la source

```bash
ls -l /etc/crontab /etc/cron.d/ /var/spool/cron/crontabs/
find /etc/cron.hourly /etc/cron.daily /etc/cron.weekly /etc/cron.monthly -type f
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
```

Les deux premières commandes reproduisent l'expansion de `cron_paths` ;
adaptez-les si l'option a été modifiée. La baseline, clé `cron_jobs`, liste
les entrées `chemin:empreinte` de référence.

## Faux positif

Aucun faux positif connu : la série n'expose qu'un inventaire brut.
