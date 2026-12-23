# inquisitor_logs_journal_vacuum_recent

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | `window` |
| Anomalie | non |
| Alerte | aucune |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de lignes du journal, sur la fenêtre glissante, contenant `journal cleared`, `vacuum` ou `rotated`. Le collecteur lit `journalctl --since=-<event_window> --no-pager -o cat` et compte les lignes correspondantes, en minuscules.

Une valeur non nulle dit que le journal a été purgé, vacuumé ou tourné pendant la fenêtre. Croisée avec une chute de `inquisitor_logs_journal_disk_usage_bytes`, c'est la trace d'un raccourcissement volontaire du journal, c'est-à-dire d'un effacement de traces.

Le label `window` reprend la valeur de `event_window`, `1h` par défaut. Changer cette option change la valeur du label, donc casse toute requête qui filtre dessus : alignez l'option et vos requêtes.

## Alerte associée

Aucune règle dédiée et aucun drapeau d'anomalie, ce qui est délibéré : le motif `rotated` est trop large pour porter une alerte. La métrique se consulte au triage, jamais en déclencheur.

## Trouver la source

```bash
journalctl --since=-1h --no-pager -o cat | grep -iE 'journal cleared|vacuum|rotated'
journalctl --disk-usage
journalctl --list-boots
```

La première commande refait la lecture de l'agent et montre les lignes comptées, donc le service qui les a écrites. L'occupation disque dit si le volume a réellement baissé. `--list-boots` dit si des démarrages entiers ont disparu. Remplacez `1h` par la valeur de `event_window` si vous l'avez changée.

## Faux positif

Le motif `rotated` est cherché dans toutes les lignes du journal, pas seulement dans celles de journald : n'importe quel service qui écrit « rotated » incrémente la métrique. Il n'y a pas d'option de filtre. C'est la raison pour laquelle la série ne porte pas le drapeau d'anomalie ; lisez le détail avec la commande ci-dessus avant de conclure.
