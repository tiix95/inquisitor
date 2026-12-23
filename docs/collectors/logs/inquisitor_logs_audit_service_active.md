# inquisitor_logs_audit_service_active

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Vaut 1 quand `systemctl is-active auditd` répond exactement `active`, 0 dans tous les autres cas. La série n'est émise que si `systemctl` est installé ; sinon c'est `inquisitor_logs_tool_unavailable{tool="systemctl"}` qui vaut 1 et toute la section des services est sautée.

Le service et le sous-système noyau sont deux choses distinctes : le noyau peut avoir l'audit activé pendant que le démon qui écrit les événements sur disque est arrêté. Dans ce cas les événements s'accumulent dans la file, puis se perdent. Un passage à 0 sur un hôte où auditd est attendu mérite donc une vérification, même si `inquisitor_logs_audit_disabled` reste à 0.

## Alerte associée

Aucune règle dédiée et aucun drapeau d'anomalie : la métrique est contextuelle. Sur un hôte sans auditd, elle vaut légitimement 0 en permanence, ce qui interdit d'en faire une alerte sans distinguer les hôtes ; cette distinction est portée par `audit_expected` et par [`inquisitor_logs_audit_missing`](inquisitor_logs_audit_missing.md).

## Trouver la source

```bash
systemctl is-active auditd
auditctl -s
journalctl -u inquisitor@slow.service --since -1h
```

La première commande refait exactement la lecture de l'agent. `auditctl -s` montre le revers d'un démon arrêté : un `backlog` qui grimpe et un `lost` qui démarre. Le journal du tier `slow` confirme que le collecteur a tourné depuis le changement d'état.

## Faux positif

Aucun faux positif connu. Un hôte qui n'a jamais installé auditd laisse la métrique à 0 sans que rien ne soit cassé.
