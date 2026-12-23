# inquisitor_packages_packages_held

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `command_timeout` dans `[packages]` |

## Ce qu'elle mesure

Nombre de paquets gelés en mise à jour, d'après `apt-mark showhold`. La métrique n'est émise que si la commande s'exécute. Geler un paquet est une décision d'administration, mais c'est aussi une façon de maintenir une version vulnérable en place indéfiniment : la valeur doit être connue et justifiée hôte par hôte. Un gel qui apparaît sans intervention connue mérite une vérification.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la métrique est contextuelle. Elle se lit avec `inquisitor_packages_security_updates_pending`, puisqu'un paquet gelé peut être exactement celui qui n'est jamais corrigé.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
apt-mark showhold
```

Le journal du tier `daily` situe le run et signale un échec du collecteur ; la fenêtre `--since` doit couvrir plusieurs jours. `apt-mark showhold` nomme les paquets gelés, information que la métrique ne porte pas.

## Faux positif

Aucun faux positif connu : la métrique reflète une décision explicite prise sur l'hôte.
