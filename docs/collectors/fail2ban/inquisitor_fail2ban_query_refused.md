# inquisitor_fail2ban_query_refused

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | `query` (`status`, `config`) |
| Anomalie | **oui** |
| Alerte | `InquisitorFail2banQueryRefused` (warning) |
| Option | `command_timeout` dans `[fail2ban]` |

## Ce qu'elle mesure

`fail2ban-client` est installé, mais la commande a tourné et a été refusée :
`status` pour l'inventaire des jails, `-d` pour l'empreinte de configuration
sous le label `query="config"`. La cause habituelle est une socket fail2ban
que l'agent n'a pas le droit de lire. La série est toujours émise, à 0 quand
tout va bien, pour qu'un refus soit une transition de 0 à 1 et non une série
qui surgit de nulle part. Elle n'est pas conditionnée à `fail2ban_expected` :
ne pas pouvoir interroger un fail2ban installé est un problème de l'agent,
pas une question de politique d'hôte.

## Alerte associée

`InquisitorFail2banQueryRefused`, sévérité `warning`, `for: 15m`.

```promql
inquisitor_fail2ban_query_refused > 0
```

Sans cette règle, les métriques de jails cesseraient simplement d'être
émises, ce qui ressemble en tout point, côté Prometheus, à un hôte qui n'a
jamais fait tourner fail2ban. Le cas « la commande n'existe pas » n'est pas
couvert ici : il reste dans `inquisitor_fail2ban_tool_unavailable`.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
fail2ban-client status
fail2ban-client -d
```

Le journal porte le `stderr` exact du refus, en `warning`. Les deux commandes
suivantes rejouent la requête refusée : lancez-les sous l'utilisateur de
l'agent, un refus visible seulement là désigne un problème de droits sur la
socket.

## Faux positif

Un `command_timeout` trop court fait échouer `fail2ban-client -d` sur un hôte
à nombreuses jails, ce qui se lit comme un refus. Augmentez `command_timeout`
dans `[fail2ban]`.
