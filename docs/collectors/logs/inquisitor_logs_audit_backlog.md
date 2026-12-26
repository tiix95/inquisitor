# inquisitor_logs_audit_backlog

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre d'événements d'audit en attente dans la file du noyau au moment de la mesure, repris du champ `backlog` de `auditctl -s`. La série n'est émise que si `auditctl` est installé et si l'agent dispose de `CAP_AUDIT_CONTROL` : sans cette capacité, la lecture d'état est refusée et [`inquisitor_logs_audit_unreadable`](inquisitor_logs_audit_unreadable.md) passe à 1.

La file est normalement proche de zéro : auditd la vide au fil de l'eau. Une file qui reste haute veut dire que le démon ne suit pas, et une file qui atteint sa limite fait commencer les pertes, comptées par `inquisitor_logs_audit_lost`. C'est l'indicateur avancé d'un audit qui va devenir incomplet.

## Alerte associée

Aucune règle dédiée et aucun drapeau d'anomalie : la métrique est contextuelle. Sa limite d'alerte dépend du `backlog_limit` propre à chaque hôte, que la métrique n'expose pas.

## Trouver la source

```bash
auditctl -s
systemctl is-active auditd
auditctl -l
```

`auditctl -s` refait la lecture de l'agent et imprime `backlog` à côté de `backlog_limit` : c'est le rapport entre les deux qui compte. `systemctl is-active auditd` dit si le consommateur de la file tourne. `auditctl -l` montre le volume de règles chargées, donc le débit d'événements produit.

## Faux positif

Aucun faux positif connu. La valeur est une photographie prise toutes les 5 minutes : une pointe brève entre deux runs n'apparaît jamais dans la série.
