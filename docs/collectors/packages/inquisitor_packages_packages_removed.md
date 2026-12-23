# inquisitor_packages_packages_removed

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre de paquets présents dans la baseline qui ne sont plus installés. La métrique n'est émise que si la liste des paquets installés n'est pas vide, et elle vaut 0 tant qu'aucune baseline n'a été capturée. Retirer un paquet est un acte d'administration ordinaire, donc cette série ne porte **pas** le drapeau d'anomalie. Elle a quand même son intérêt en analyse : la disparition d'un paquet de supervision ou d'audit se lit ici avant de se lire ailleurs.

## Alerte associée

Aucune règle dédiée. Sans drapeau d'anomalie, elle n'est pas couverte par le filet `InquisitorAnomalyReported` : la métrique est purement contextuelle.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
dpkg-query -W -f '${Package}\n' | sort
python3 -m json.tool /var/lib/inquisitor/baseline/packages.json
```

Le journal du tier `daily` situe le run, avec une fenêtre `--since` de plusieurs jours. La comparaison entre la liste triée des paquets installés et la baseline donne les noms manquants, que la métrique ne porte jamais en label.

## Faux positif

Rien à régler : la dérive est le comportement attendu. Après un retrait voulu, recapturez la baseline avec `inquisitor baseline --collector packages`.
