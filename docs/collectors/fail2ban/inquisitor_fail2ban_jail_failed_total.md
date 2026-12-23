# inquisitor_fail2ban_jail_failed_total

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | counter |
| Labels | `jail` |
| Anomalie | non |
| Alerte | `InquisitorFail2banJailDeaf` (warning) |
| Option | `max_jails` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent lit la clé `total failed` du `fail2ban-client status <jail>`. La série
cumule les échecs matchés par le filtre depuis le démarrage du serveur, et
repart de zéro à chaque redémarrage de fail2ban. C'est le détecteur de la
panne silencieuse : un `increase()` figé alors que
`inquisitor_accounts_auth_failures_recent` est élevé signifie que le filtre
ne reconnaît plus le format du log, donc que fail2ban tourne, répond, affiche
ses jails et ne bannit plus personne.

## Alerte associée

`InquisitorFail2banJailDeaf`, sévérité `warning`, sans `for`.

```promql
increase(inquisitor_fail2ban_jail_failed_total[1d]) > 50
  and increase(inquisitor_fail2ban_jail_banned_total[1d]) == 0
```

La règle est écrite comme « le filtre matche mais l'action ne part pas », et
non comme « aucun bannissement », qui est l'état normal d'un hôte tranquille.
Aucune anomalie ne peut couvrir cette série : un counter ne porte jamais le
drapeau. Les seuils, 50 échecs sur un jour, sont à ajuster par hôte.

## Trouver la source

```promql
increase(inquisitor_fail2ban_jail_failed_total[1d])
```

```bash
fail2ban-client status <jail>
```

La requête dit si le filtre matche encore, ce que la valeur brute ne dit pas.
La commande affiche `Total failed` et la liste de fichiers surveillés de la
jail nommée par le label.

## Faux positif

La série repart de zéro au redémarrage de fail2ban. `increase()` et `rate()`
gèrent cette remise à zéro, une requête sur la valeur brute lira une chute.
