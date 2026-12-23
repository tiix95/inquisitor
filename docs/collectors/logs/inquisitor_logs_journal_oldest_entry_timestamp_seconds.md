# inquisitor_logs_journal_oldest_entry_timestamp_seconds

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Horodatage Unix, en secondes, de la plus ancienne entrée encore conservée dans le journal. Le collecteur prend le plus petit `first_entry` de `journalctl --list-boots --no-pager -o json` et le convertit depuis les microsecondes. La série n'existe pas si l'hôte n'a pas la sortie JSON de `--list-boots`.

C'est la profondeur de mémoire de l'hôte. Si cet horodatage devient soudain récent, le journal a été raccourci : tout ce qui précède a disparu. Un saut de plusieurs jours vers l'avant, hors fenêtre de rétention attendue, est la signature d'un vacuum ciblé.

## Alerte associée

Aucune règle dédiée et aucun drapeau d'anomalie : la métrique est contextuelle. Elle se lit en variation, par exemple avec `delta()`, et se croise avec `inquisitor_logs_journal_vacuum_recent`.

## Trouver la source

```bash
journalctl --list-boots --no-pager -o json
journalctl --disk-usage
journalctl -u inquisitor@slow.service --since -1h
```

La première commande est exactement celle de l'agent : le plus petit `first_entry` qu'elle imprime, divisé par un million, est la valeur de la série. L'occupation disque dit si le raccourcissement s'est accompagné d'une perte de volume. Le journal du tier `slow` confirme que le collecteur a tourné depuis le saut.

## Faux positif

Aucun faux positif connu. La rétention configurée dans `journald.conf` fait avancer cet horodatage en continu : seule une avance brutale, sans rapport avec la rétention, mérite une enquête.
