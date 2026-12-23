# inquisitor_fail2ban_jail_failed

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | `jail` |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `max_jails` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent lit la clé `currently failed` du `fail2ban-client status <jail>`. La
série donne le nombre d'échecs que le filtre de cette jail suit en ce moment,
c'est-à-dire les tentatives comptabilisées qui n'ont pas encore atteint le
seuil de bannissement. Elle dit que le filtre reconnaît toujours le format du
log qu'il surveille. Un compte durablement à zéro sur un service exposé est
suspect, mais c'est aussi l'état normal d'un hôte tranquille : à corréler, pas
à alerter seul.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la série est
contextuelle. Le constat de la panne silencieuse est porté par
`inquisitor_fail2ban_jail_failed_total`, via `InquisitorFail2banJailDeaf`.

## Trouver la source

```bash
fail2ban-client status <jail>
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
```

La première commande affiche `Currently failed` pour la jail nommée par le
label, à côté du nombre total et de la liste de fichiers surveillés. Le
journal du tier `slow` date la collecte et signale un refus de requête.

## Faux positif

Aucun faux positif connu. Au-delà de `max_jails` jails configurées, les jails
restantes ne sont pas interrogées et leur série n'existe pas : le fait est
journalisé en `warning`.
