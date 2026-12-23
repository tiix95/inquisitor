# inquisitor_fim_immutable_changed

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | aucune règle dédiée, filet `InquisitorAnomalyReported` (info) |
| Option | `watch_paths`, `command_timeout` dans `[fim]` |

## Ce qu'elle mesure

Le collecteur appelle `lsattr -d` sur les chemins surveillés existants, par lots de 100 pour rester sous `ARG_MAX`, et compare l'ensemble des chemins portant l'attribut `i` à la baseline. La valeur somme les deux sens : apparition **et** disparition de l'attribut. Toute valeur non nulle est anormale, parce que rendre un fichier immuable est une façon de résister à la remédiation, et le lever sur un fichier qui l'était une façon de préparer sa modification. La série n'est pas émise quand `lsattr` est absent.

## Alerte associée

Aucune règle ne cible cette métrique. Elle porte le drapeau d'anomalie, donc elle est couverte par le filet `InquisitorAnomalyReported` (info), expression `inquisitor_collector_anomalies > 0`, `for: 30m`, le délai évitant qu'un run isolé ne déclenche le filet agrégé.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep 'immutable attribute changed'
python3 -m json.tool /var/lib/inquisitor/baseline/fim.json
lsattr -d /etc/passwd /etc/shadow /etc/sudoers
```

La ligne de journal nomme les chemins concernés, au plus 20 par constat, sans dire dans quel sens. La baseline, clé `immutable`, liste les chemins qui portaient l'attribut à la capture : le sens se déduit de la comparaison. `lsattr -d` refait la lecture, le `i` apparaissant dans la colonne d'attributs. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours.

## Faux positif

Un attribut posé délibérément par l'administration se règle par la recapture : `inquisitor baseline --collector fim`. Vérifiez d'abord `inquisitor_fim_lsattr_unavailable` : si la série a disparu puis est revenue, le contrôle n'a pas tourné entre-temps.
