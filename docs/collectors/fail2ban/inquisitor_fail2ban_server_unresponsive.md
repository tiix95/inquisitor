# inquisitor_fail2ban_server_unresponsive

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorFail2banDown` (warning) |
| Option | `fail2ban_expected` dans `[fail2ban]` |

## Ce qu'elle mesure

La série vaut 1 quand fail2ban est attendu sur cet hôte mais que son serveur
ne répond pas `pong` à `fail2ban-client ping`. Elle n'est émise que si
`fail2ban_expected` est à `true`, et elle vaut alors 1 même quand
`fail2ban-client` est absent : dans ce cas la collecte s'arrête là, et c'est
cette série qui porte le constat. Un serveur muet veut dire aucun
bannissement, quel que soit l'état affiché par systemd.

## Alerte associée

`InquisitorFail2banDown`, sévérité `warning`, `for: 10m`.

```promql
inquisitor_fail2ban_service_inactive > 0
  or inquisitor_fail2ban_server_unresponsive > 0
```

Le `for` de dix minutes absorbe un redémarrage ordinaire du service. Les deux
conditions partagent une règle parce que l'unité peut rester `active` pendant
que la socket du serveur est bloquée.

## Trouver la source

```bash
fail2ban-client ping
systemctl is-active fail2ban
grep inquisitor_fail2ban_tool_unavailable \
    /var/lib/prometheus/node-exporter/inquisitor_fail2ban.prom
```

La première commande refait la lecture de l'agent. La deuxième sépare le
serveur mort du serveur bloqué sous une unité active. La troisième vérifie si
le constat vient en réalité d'un `fail2ban-client` absent.

## Faux positif

Sur un hôte où fail2ban n'est pas censé tourner, la série ne devrait pas
exister : repassez `fail2ban_expected` à `false` dans `[fail2ban]`.
