# inquisitor_logs_audit_unreadable

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | `InquisitorAuditUnreadable` (warning, for 15m) |
| Option | aucune |

## Ce qu'elle mesure

Vaut 1 quand `auditctl` est installé et répond, mais refuse la lecture de l'état du sous-système d'audit. Vaut 0 quand cette lecture a abouti. La série n'existe pas quand `auditctl` n'est pas installé : ce cas-là est porté par [`inquisitor_logs_tool_unavailable`](inquisitor_logs_tool_unavailable.md) avec le label `tool="auditctl"`.

Ce n'est pas un constat de sécurité sur l'hôte mais une mesure de cécité de l'agent, au même titre que `tool_unavailable`. Quand la série vaut 1, tout le bloc audit disparaît : `audit_enabled`, `audit_disabled`, `audit_lost`, `audit_backlog` et `audit_rules` ne sont pas émises, et `audit_missing` non plus, car publier un 0 affirmerait un sous-système d'audit conforme sur la seule foi d'un refus. Conséquence directe : `InquisitorAuditDisabled` ne peut pas se déclencher, et un audit éteint passerait inaperçu.

La cause est presque toujours la capacité. Le noyau garde `AUDIT_GET` (`auditctl -s`) et `AUDIT_LIST_RULES` (`auditctl -l`) derrière `CAP_AUDIT_CONTROL` et n'offre aucune variante en lecture seule. `CAP_AUDIT_READ` n'ouvre que le flux multicast du journal d'audit, donc elle ne donne accès à ni l'un ni l'autre.

## Alerte associée

`InquisitorAuditUnreadable`, sévérité `warning`, `for: 15m`.

```promql
inquisitor_logs_audit_unreadable > 0
```

Le `for` de quinze minutes couvre trois exécutions du tier `slow` : un refus isolé, le temps d'une mise à jour du paquet `auditd`, n'alerte pas. La métrique ne porte pas le drapeau d'anomalie, elle n'entre donc pas dans `inquisitor_collector_anomalies{collector="logs"}` : elle décrit l'agent, pas l'hôte, et l'alerte vit dans le groupe `inquisitor-health`.

## Trouver la source

```bash
systemctl show inquisitor@slow.service -p CapabilityBoundingSet
systemd-run --pipe -q -p CapabilityBoundingSet=CAP_AUDIT_CONTROL auditctl -s
journalctl -u inquisitor@slow.service --since -1h | grep auditctl
```

La première commande tranche : `CAP_AUDIT_CONTROL` doit figurer dans le jeu que systemd a réellement chargé. Si elle manque, c'est qu'un drop-in ou une unité plus ancienne écrase celle du paquet. La deuxième rejoue la lecture avec cette seule capacité, hors de l'agent : si elle imprime l'état de l'audit, le mécanisme est confirmé et le problème est bien dans l'unité.

Le journal du tier `slow` porte le message `auditctl -s refused, audit state unknown:` suivi de la sortie d'erreur. Cette sortie est `You must be root to run this program.` et elle est trompeuse : c'est la formulation de libaudit pour une capacité manquante, pas pour un uid. L'agent tourne bien en root ; ne cherchez pas un `User=` dans l'unité.

## Faux positif

Aucun faux positif connu. Un refus qui persiste n'en est pas un : les métriques d'audit sont réellement absentes et l'hôte n'est plus surveillé de ce côté. La seule correction est de rendre `CAP_AUDIT_CONTROL` à l'unité, aucune option du collecteur ne permet de taire la série. Sur un hôte où `auditctl` n'est pas installé, la question ne se pose pas : la série n'est pas émise du tout.
