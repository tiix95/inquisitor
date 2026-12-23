# inquisitor_fim_orphan_files

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | aucune règle dédiée, filet `InquisitorAnomalyReported` (info) |
| Option | `check_orphans`, `max_orphan_files` dans `[fim]` |

## Ce qu'elle mesure

Le collecteur lit les UID de `/etc/passwd` et les GID de `/etc/group` (troisième colonne), puis compare l'`st_uid` et l'`st_gid` de chaque entrée visitée par le parcours. La valeur compte les entrées dont le propriétaire ou le groupe est absent des deux bases, plafonnée à `max_orphan_files`. Toute valeur non nulle est anormale : un attaquant qui crée un compte, pose des fichiers puis supprime le compte laisse exactement cette trace. Si une des deux bases est vide ou illisible, le contrôle est désactivé et le fait est journalisé.

## Alerte associée

Aucune règle ne cible cette métrique. Elle porte le drapeau d'anomalie, donc elle est couverte par le filet `InquisitorAnomalyReported` (info), expression `inquisitor_collector_anomalies > 0`, `for: 30m`, le délai évitant qu'un run isolé ne déclenche le filet agrégé.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep 'orphan owner'
journalctl -u inquisitor@daily.service --since -2d | grep 'user database unreadable'
ls -l /etc/passwd /etc/group
```

La première ligne de journal donne l'UID, le GID et le chemin fautif, au plus 20 par constat. La seconde dit que le contrôle a été désactivé faute de base utilisateurs lisible, donc que le 0 affiché ne prouve rien. `ls -l` vérifie que les deux bases sont lisibles par l'agent. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours.

## Faux positif

Sur un hôte LDAP ou SSSD, chaque fichier appartenant à un compte annuaire paraît orphelin : mettez `check_orphans = false`, le compteur reste alors à 0 plutôt que de signaler un faux positif permanent. Cette métrique ne se compare pas à la baseline, la recapture n'a donc aucun effet sur elle.
