# inquisitor_kernel_uptime_seconds

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le nombre de secondes écoulées depuis le démarrage du noyau, lu dans le premier champ de `/proc/uptime` et tronqué à l'entier. Aucune valeur n'est anormale en soi. La série sert à dater un redémarrage : couplée à `inquisitor_kernel_boot_id_changed`, elle dit non seulement que l'hôte a redémarré mais quand, ce qui permet de confronter l'événement à la fenêtre de changement prévue. Un uptime très long est aussi le signe d'un noyau non mis à jour.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle.

## Trouver la source

```bash
cat /proc/uptime
journalctl --list-boots
```

La première commande donne l'uptime en secondes, exactement ce que lit l'agent. `journalctl --list-boots` date chaque démarrage, ce qui permet de vérifier que l'uptime correspond bien au dernier boot connu du journal.

## Faux positif

Aucun faux positif connu.
