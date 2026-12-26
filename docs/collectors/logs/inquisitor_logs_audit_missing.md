# inquisitor_logs_audit_missing

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorAuditDisabled` (warning) |
| Option | `audit_expected` |

## Ce qu'elle mesure

Vaut 1 quand `auditctl` n'est pas installé sur l'hôte, 0 quand la lecture de l'état d'audit a réellement abouti. La série n'est émise que si l'option `audit_expected` est à `true` ; avec la valeur par défaut `false`, elle n'existe pas du tout.

Elle est tout aussi absente quand `auditctl` est installé mais refuse la lecture d'état : un 0 affirmerait un auditd présent et conforme alors que rien n'a pu être lu. Ce cas est porté par [`inquisitor_logs_audit_unreadable`](inquisitor_logs_audit_unreadable.md), et il demande `CAP_AUDIT_CONTROL` pour être levé.

L'option est la déclaration d'intention de l'administrateur : « auditd fait partie de la défense de cet hôte ». À partir de là, un auditd absent n'est plus un choix d'installation mais une perte de capacité de témoignage, au niveau le plus fin, celui des appels système. Sans l'option, l'absence d'auditd reste visible via `inquisitor_logs_tool_unavailable{tool="auditctl"}`, mais sans anomalie.

## Alerte associée

`InquisitorAuditDisabled`, sévérité `warning`, sans `for` : un paquet absent ne réapparaît pas de lui-même.

```promql
inquisitor_logs_audit_disabled > 0 or inquisitor_logs_audit_missing > 0
```

La règle couvre les deux formes du même problème : l'audit présent mais éteint, et l'audit attendu mais absent. La métrique porte aussi le drapeau d'anomalie, elle est donc comptée dans `inquisitor_collector_anomalies{collector="logs"}`.

## Trouver la source

```bash
auditctl -s
systemctl is-active auditd
grep -r audit_expected /etc/inquisitor/
```

`auditctl -s` échoue si le binaire est absent : c'est exactement ce que constate l'agent. `systemctl is-active auditd` confirme que le service n'existe pas non plus. La dernière commande montre où `audit_expected` a été mis à `true`, dans le fichier principal ou dans un fragment de `conf.d`.

## Faux positif

Si auditd n'est pas censé tourner sur cet hôte, repassez `audit_expected` à `false` : la série disparaît et l'absence d'auditd redevient un simple fait, rapporté par `inquisitor_logs_tool_unavailable`.
