# inquisitor_logs_audit_enabled

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Drapeau `enabled` tel que le rapporte `auditctl -s`, recopié brut. La valeur 0 signifie que l'audit est désactivé, 1 qu'il est actif, 2 qu'il est actif et verrouillé : dans ce dernier cas, les règles ne peuvent plus être modifiées avant un redémarrage. La série n'est émise qu'à deux conditions : `auditctl` installé, et l'agent doté de `CAP_AUDIT_CONTROL`, sans laquelle le noyau refuse la lecture d'état et [`inquisitor_logs_audit_unreadable`](inquisitor_logs_audit_unreadable.md) passe à 1.

Un hôte durci doit être à 2. Un passage de 2 à 1 veut dire que le verrou est tombé, donc que les règles d'audit sont redevenues modifiables : c'est le préalable à leur suppression.

## Alerte associée

Aucune règle dédiée et aucun drapeau d'anomalie : la métrique est contextuelle. Le cas critique, `enabled` à 0, est porté par sa propre série, [`inquisitor_logs_audit_disabled`](inquisitor_logs_audit_disabled.md), qui est elle couverte par `InquisitorAuditDisabled`.

## Trouver la source

```bash
auditctl -s
systemctl is-active auditd
journalctl -u inquisitor@slow.service --since -1h
```

`auditctl -s` refait exactement la lecture de l'agent : la ligne `enabled` y est la valeur de la série. `systemctl is-active auditd` dit si le démon tourne, ce qui est une question distincte du drapeau noyau. Le journal du tier `slow` signale en `warning` quand `auditctl -s` a refusé de répondre, auquel cas la série est absente.

## Faux positif

Aucun faux positif connu. Sur un hôte où l'audit n'est pas requis, la série reste simplement absente, faute d'`auditctl`.
