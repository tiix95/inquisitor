# inquisitor_logs_audit_disabled

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorAuditDisabled` (warning) |
| Option | aucune |

## Ce qu'elle mesure

Vaut 1 quand `auditctl -s` répond mais annonce `enabled` à 0, c'est-à-dire quand auditd est installé sur l'hôte et se déclare désactivé. Vaut 0 dans tous les autres cas où `auditctl` a répondu. La série n'existe pas si `auditctl` n'est pas installé, ni si l'agent tourne sans `CAP_AUDIT_CONTROL` : le noyau refuse alors la lecture d'état et [`inquisitor_logs_audit_unreadable`](inquisitor_logs_audit_unreadable.md) passe à 1 à sa place.

C'est un constat de sécurité direct. Désactiver l'audit avant d'agir supprime la trace au niveau appel système : plus aucune ouverture de fichier, aucune exécution, aucun changement d'identité n'est enregistré. Un auditd installé et volontairement éteint ne s'explique pas par un accident de configuration.

## Alerte associée

`InquisitorAuditDisabled`, sévérité `warning`, sans `for` : l'audit éteint ne se rallume pas tout seul, attendre n'apporterait rien.

```promql
inquisitor_logs_audit_disabled > 0 or inquisitor_logs_audit_missing > 0
```

La règle couvre les deux formes du même problème : l'audit présent mais éteint, et l'audit attendu mais absent. La métrique porte aussi le drapeau d'anomalie, elle est donc comptée dans `inquisitor_collector_anomalies{collector="logs"}`.

## Trouver la source

```bash
auditctl -s
systemctl is-active auditd
auditctl -l
```

`auditctl -s` refait la lecture de l'agent : c'est la ligne `enabled` qui décide. `systemctl is-active auditd` dit si le démon lui-même a été arrêté, ce qui est une cause fréquente. `auditctl -l` dit si les règles ont été vidées en même temps, ce qui signe une action délibérée.

## Faux positif

Aucun faux positif connu. Pour réactiver l'audit, c'est la configuration d'auditd qu'il faut corriger, pas le collecteur : aucune option ne permet d'ignorer ce constat.
