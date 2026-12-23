# inquisitor_fail2ban_jail_banned

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | `jail` |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `max_jails` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent lit la clé `currently banned` du `fail2ban-client status <jail>` de
chaque jail. La série donne le nombre d'adresses actuellement bannies par
cette jail. C'est la preuve que l'action de bannissement part réellement :
une jail qui voit des échecs et dont ce compte reste à zéro ne protège rien.
Les adresses elles-mêmes ne sont jamais exposées, un label par adresse étant
une cardinalité non bornée ; elles vont au journal, au plus 20 par jail.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : un compte de
bannissements n'est ni bon ni mauvais en soi, c'est une série contextuelle.
Le constat utile est porté par `inquisitor_fail2ban_jail_banned_total`, sur
lequel reposent `InquisitorFail2banJailDeaf` et
`InquisitorFail2banBanSurge`.

## Trouver la source

```bash
fail2ban-client status <jail>
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
```

La première commande affiche `Currently banned` et la liste des adresses de
la jail nommée par le label. Le journal reprend ces adresses, plafonnées à 20
par jail, en `warning`.

## Faux positif

Aucun faux positif connu. Au-delà de `max_jails` jails configurées, les jails
restantes ne sont pas interrogées et leur série n'existe pas : le fait est
journalisé en `warning`.
