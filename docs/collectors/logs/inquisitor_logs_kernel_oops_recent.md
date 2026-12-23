# inquisitor_logs_kernel_oops_recent

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | `window` |
| Anomalie | oui |
| Alerte | `InquisitorKernelOops` (warning) |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de messages noyau, sur la fenêtre glissante, contenant `oops`, `kernel panic`, `bug:` ou `call trace`. Le collecteur lit `journalctl -k --since=-<event_window> --no-pager -o cat` et compte les lignes correspondantes.

Toute valeur non nulle est anormale : un noyau sain ne produit pas d'oops. C'est exactement ce que laisse derrière lui un exploit noyau raté. Le compte ne dit pas quel module ou quel appel a fauté ; la trace complète est dans `journalctl -k`.

Le label `window` reprend la valeur de `event_window`, `1h` par défaut. Changer cette option change la valeur du label, donc casse toute requête qui filtre dessus.

## Alerte associée

`InquisitorKernelOops`, sévérité `warning`, sans `for` : un oops est un événement ponctuel déjà passé, attendre ne le confirmerait pas davantage.

```promql
inquisitor_logs_kernel_oops_recent > 0
```

La métrique porte aussi le drapeau d'anomalie, elle est donc comptée dans `inquisitor_collector_anomalies{collector="logs"}`.

## Trouver la source

```bash
journalctl -k --since=-1h --no-pager | grep -iE 'oops|kernel panic|bug:|call trace'
journalctl --list-boots
```

La première commande refait la lecture de l'agent et montre la trace d'appel complète, donc le module en cause. `--list-boots` dit si l'hôte a redémarré derrière, ce qui distingue un oops survivable d'un panic. Remplacez `1h` par la valeur de `event_window` si vous l'avez changée.

## Faux positif

Le motif `oops` est cherché comme sous-chaîne dans les messages noyau : un message applicatif relayé au noyau et contenant ce mot compte. Il n'y a pas d'option de filtre ; vérifiez le détail avec la commande ci-dessus avant d'escalader.
