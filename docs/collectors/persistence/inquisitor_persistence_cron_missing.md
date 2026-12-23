# inquisitor_persistence_cron_missing

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `cron_paths` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre d'entrées cron présentes dans la baseline et disparues depuis. La
série n'est émise qu'une fois la baseline capturée. Elle n'est pas marquée
comme anomalie : supprimer une tâche cron est une opération d'administration
banale. Attention toutefois, une entrée modifiée compte à la fois ici et dans
`cron_unexpected`, puisque le suivi se fait par `chemin:empreinte` : les deux
séries qui montent ensemble du même nombre désignent une édition, pas une
suppression.

## Alerte associée

Aucune règle ne cible cette série, et elle ne porte pas le drapeau
d'anomalie : elle n'alimente pas non plus le filet
`InquisitorAnomalyReported`. Elle est purement contextuelle et se lit pendant
le triage de `cron_unexpected`.

## Trouver la source

```bash
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
ls -l /etc/crontab /etc/cron.d/ /var/spool/cron/crontabs/
journalctl -u inquisitor@slow.service --since -1h | grep cron_jobs
```

La baseline, clé `cron_jobs`, liste les entrées de référence ; le `ls` donne
l'état courant, et les chemins présents dans la première et absents du second
sont ceux que compte la métrique. Le journal, lui, ne nomme que les entrées
ajoutées : une entrée disparue n'y figure pas.

## Faux positif

Aucun faux positif connu. Une suppression volontaire reste comptée jusqu'à la
recapture de la baseline : `inquisitor baseline --collector persistence`.
