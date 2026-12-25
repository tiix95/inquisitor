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

L'agent compte dans la table `bips` de la base de bannissements les adresses
dont le bannissement court encore, jail par jail. Un bannissement est compté
comme actif dans deux cas : son `bantime` est négatif, qui est l'écriture
fail2ban d'un bannissement permanent, ou la somme `timeofban + bantime` tombe
dans le futur.

La série donne donc le nombre d'adresses actuellement bannies par cette jail.
C'est la preuve que l'action de bannissement part réellement : une jail qui
voit des échecs et dont ce compte reste à zéro ne protège rien. Les adresses
elles-mêmes ne sont jamais exposées, un label par adresse étant une
cardinalité non bornée ; elles vont au journal, au plus 20 par jail.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : un compte de
bannissements n'est ni bon ni mauvais en soi, c'est une série contextuelle.
Le constat utile est porté par `inquisitor_fail2ban_jail_bans_recent`, sur
lequel repose `InquisitorFail2banBanSurge`.

## Trouver la source

```bash
sqlite3 -readonly /var/lib/fail2ban/fail2ban.sqlite3 \
    "SELECT jail, ip, timeofban, bantime FROM bips WHERE bantime < 0 OR timeofban + bantime > strftime('%s','now') ORDER BY jail"
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
```

La requête est celle de l'agent, détaillée adresse par adresse ; le binaire
vient du paquet `sqlite3`, qui n'est pas une dépendance de l'agent. Le journal
reprend ces adresses, plafonnées à 20 par jail, en `warning`.

## Faux positif

Aucun faux positif connu. Au-delà de `max_jails` jails activées, les jails
restantes ne sont pas interrogées et leur série n'existe pas : le fait est
journalisé en `warning`.
