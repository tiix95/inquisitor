# inquisitor_logs_journal_boots

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre de démarrages encore enregistrés dans le journal. Le collecteur lance `journalctl --list-boots --no-pager -o json` et compte les entrées, avec repli sur la sortie en texte brut pour les versions de systemd sans l'option JSON.

La valeur croît d'une unité à chaque redémarrage, tant que journald conserve les anciens boots. Une baisse signifie que des démarrages entiers ont été retirés du journal : c'est l'effet d'un vacuum, ou d'un nettoyage par rétention. Une valeur qui tombe à 1 veut dire que l'hôte n'a plus de mémoire d'avant son dernier démarrage.

## Alerte associée

Aucune règle dédiée et aucun drapeau d'anomalie : la métrique est contextuelle. Elle se lit avec `inquisitor_logs_journal_oldest_entry_timestamp_seconds` pour estimer jusqu'où le journal remonte encore.

## Trouver la source

```bash
journalctl --list-boots
journalctl --disk-usage
journalctl -u inquisitor@slow.service --since -1h
```

La première commande refait la lecture de l'agent et montre les boots restants avec leurs dates. L'occupation disque dit si la baisse vient d'une purge. Le journal du tier `slow` signale en `warning` quand `--list-boots` n'est pas utilisable sur cet hôte, auquel cas la série est absente.

## Faux positif

Aucun faux positif connu. La rétention normale de journald finit par faire tomber les plus vieux boots, sans qu'aucune intervention humaine soit en cause.
