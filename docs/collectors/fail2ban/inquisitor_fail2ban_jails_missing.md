# inquisitor_fail2ban_jails_missing

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | `InquisitorFail2banJailDisappeared` (warning) |
| Option | `command_timeout` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent compare la liste de `fail2ban-client status` à celle de la baseline.
La série compte les jails enregistrées dans la baseline et qui ne sont plus
configurées dans le serveur. Désactiver la jail qui surveille un service est
exactement l'étape qui précède sa force brute : la machine se laisse alors
marteler sans jamais bannir personne. Les noms des jails disparues ne sont
pas en label, par choix de cardinalité ; ils sont au journal, en `warning`.

## Alerte associée

`InquisitorFail2banJailDisappeared`, sévérité `warning`, sans `for`.

```promql
inquisitor_fail2ban_jails_missing > 0
```

Cette règle existe **parce que** la métrique ne porte pas de drapeau
d'anomalie : le helper de comparaison ne marque que la direction
`unexpected`, donc le filet `InquisitorAnomalyReported` ne verrait jamais ce
constat. C'est la seule règle du fichier dont c'est la raison d'être.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
fail2ban-client status
python3 -m json.tool /var/lib/inquisitor/baseline/fail2ban.json
```

Le journal nomme les jails de la baseline qui ne sont plus configurées. La
deuxième commande donne la liste courante. La troisième donne la liste
enregistrée comme normale.

## Faux positif

Une jail retirée volontairement reste comptée tant que la baseline n'est pas
recapturée : `inquisitor baseline --collector fail2ban`.
