# inquisitor_packages_packages_unexpected

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre de paquets installés qui ne figurent pas dans la baseline du collecteur. La métrique n'est émise que si la liste des paquets installés n'est pas vide, et elle vaut 0 tant qu'aucune baseline n'a été capturée. Installer un paquet est un acte d'administration ordinaire, donc cette série ne porte **pas** le drapeau d'anomalie : c'est de la dérive d'inventaire, utile pour dater un changement et le corréler avec un autre constat, pas pour réveiller quelqu'un.

## Alerte associée

Aucune règle dédiée. Sans drapeau d'anomalie, elle n'entre pas non plus dans le filet `InquisitorAnomalyReported` : la métrique est purement contextuelle. Utilisez-la comme repère chronologique à côté d'un constat porté par une autre série.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
dpkg-query -W -f '${Package}\n' | sort
python3 -m json.tool /var/lib/inquisitor/baseline/packages.json
```

Le journal du tier `daily` situe le run, avec une fenêtre `--since` couvrant plusieurs jours. La liste triée des paquets installés se compare au contenu de la baseline, qui est ce que l'hôte considère comme normal ; la date de modification du fichier JSON est la date de capture.

## Faux positif

Rien à régler : la dérive est le comportement attendu. Pour repartir d'un inventaire propre après une installation voulue, recapturez la baseline avec `inquisitor baseline --collector packages`.
