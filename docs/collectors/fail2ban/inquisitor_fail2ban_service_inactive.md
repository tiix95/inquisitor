# inquisitor_fail2ban_service_inactive

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorFail2banDown` (warning) |
| Option | `fail2ban_expected` dans `[fail2ban]` |

## Ce qu'elle mesure

Même lecture que `inquisitor_fail2ban_service_active`, drapeau d'anomalie en
plus : la série vaut 1 quand fail2ban est attendu sur cet hôte et que
`systemctl is-active fail2ban` ne répond pas `active`. Elle n'est émise que
si `fail2ban_expected` est à `true`, et pas du tout sur un hôte sans
`/etc/fail2ban`, où c'est `server_dead` qui porte le constat. Un 1 signifie
que la contre-mesure anti-force-brute est à l'arrêt sur une machine qui compte
dessus : plus rien ne ralentit un martèlement.

## Alerte associée

`InquisitorFail2banDown`, sévérité `warning`, `for: 10m`.

```promql
inquisitor_fail2ban_service_inactive > 0
  or inquisitor_fail2ban_server_dead > 0
```

Le `for` de dix minutes absorbe un redémarrage ordinaire du service. Cette
série est l'une des deux branches de la règle ; l'autre est
`inquisitor_fail2ban_server_dead`, parce que le processus serveur peut avoir
disparu alors que l'unité se lit encore comme `active`.

## Trouver la source

```bash
systemctl is-active fail2ban
systemctl status fail2ban
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
```

La première commande refait la lecture de l'agent. La deuxième dit pourquoi
l'unité n'est pas active : échec au démarrage, arrêt manuel, unité masquée.
Le journal du tier `slow` date le constat.

## Faux positif

Sur un hôte où fail2ban n'est pas censé tourner, la série ne devrait pas
exister : repassez `fail2ban_expected` à `false` dans `[fail2ban]`.
