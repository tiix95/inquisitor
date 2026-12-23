# inquisitor_fail2ban_jail_banned_total

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | counter |
| Labels | `jail` |
| Anomalie | non |
| Alerte | `InquisitorFail2banJailDeaf` (warning), `InquisitorFail2banBanSurge` (info) |
| Option | `max_jails` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent lit la clé `total banned` du `fail2ban-client status <jail>`. La
série cumule les bannissements de la jail depuis le démarrage du serveur, et
repart donc de zéro à chaque redémarrage de fail2ban. C'est la variation qui
compte : un `increase()` nul sur un jour, alors que le filtre matche encore,
dénonce une action qui ne part plus. Interrogez-la par `increase()` ou
`rate()`, jamais par sa valeur brute.

## Alerte associée

`InquisitorFail2banJailDeaf`, sévérité `warning`, sans `for`.

```promql
increase(inquisitor_fail2ban_jail_failed_total[1d]) > 50
  and increase(inquisitor_fail2ban_jail_banned_total[1d]) == 0
```

`InquisitorFail2banBanSurge`, sévérité `info`, sans `for` :
`increase(inquisitor_fail2ban_jail_banned_total[10m]) > 20`. Aucune anomalie
ne peut couvrir cette série : c'est un counter, et un counter ne porte jamais
le drapeau d'anomalie. Les seuils sont à ajuster par hôte.

## Trouver la source

```promql
increase(inquisitor_fail2ban_jail_banned_total[1d])
```

```bash
fail2ban-client status <jail>
```

La requête donne les bannissements du jour pour chaque jail : c'est elle, pas
la valeur brute, qui dit si la jail agit encore. La commande affiche
`Total banned` pour la jail nommée par le label.

## Faux positif

La série repart de zéro au redémarrage de fail2ban. `increase()` et `rate()`
gèrent cette remise à zéro, une requête sur la valeur brute lira une chute.
