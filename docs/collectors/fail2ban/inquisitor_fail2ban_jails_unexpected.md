# inquisitor_fail2ban_jails_unexpected

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorAnomalyReported` (info) |
| Option | `command_timeout` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent compare la liste de `fail2ban-client status` à celle de la baseline.
La série compte les jails présentes sur l'hôte et absentes de la baseline.
Une jail ajoutée est le plus souvent une administration ordinaire, mais c'est
aussi la trace d'une configuration modifiée sans que personne l'ait
enregistrée. Les noms des jails concernées ne sont pas en label, par choix de
cardinalité : ils sont au journal, en `warning`.

## Alerte associée

Aucune règle dédiée. La métrique porte le drapeau d'anomalie, donc elle est
comptée dans `inquisitor_collector_anomalies` et attrapée par le filet
`InquisitorAnomalyReported`, sévérité `info`.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
fail2ban-client status
python3 -m json.tool /var/lib/inquisitor/baseline/fail2ban.json
```

Le journal nomme les jails absentes de la baseline. La deuxième commande
donne la liste courante. La troisième donne la liste enregistrée comme
normale, à comparer ligne à ligne.

## Faux positif

Une jail légitimement ajoutée reste comptée tant que la baseline n'est pas
recapturée : `inquisitor baseline --collector fail2ban`.
