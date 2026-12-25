# inquisitor_fail2ban_database_unreadable

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorFail2banDatabaseUnreadable` (warning) |
| Option | `database_path` dans `[fail2ban]` |

## Ce qu'elle mesure

C'est la métrique de cécité de l'agent sur fail2ban. Elle vaut 1 dans deux
cas, et dans ces deux cas la base est là mais ne livre rien :

- le fichier existe et ne s'ouvre pas — droits, base corrompue, verrou tenu
  plus longtemps que les cinq secondes accordées ;
- le fichier s'ouvre et il lui manque au moins une des tables attendues,
  `jails`, `bans`, `bips` ou `logs`.

Le second cas est un garde-fou délibéré contre un changement de schéma à la
montée de version de fail2ban. L'agent ne devine pas autour d'une table
absente : il le dit. Le journal nomme la raison exacte, avec la liste des
tables manquantes.

Quand la série vaut 1, **aucune métrique de jail n'est émise** :
`jails_configured`, `jails_missing`, `jails_unexpected`, `jail_banned`,
`jail_bans_recent`, `jail_log_files` et `database_version` disparaissent
toutes. Un hôte dans cet état ressemble en tout point à un hôte qui n'a jamais
fait tourner fail2ban, d'où une métrique et une règle dédiées.

La série vaut 0 quand la base est **absente** : ce cas-là n'est pas une cécité
de l'agent mais un constat sur l'hôte, porté par
`inquisitor_fail2ban_database_present` et par
`InquisitorFail2banDatabaseGone`.

## Alerte associée

`InquisitorFail2banDatabaseUnreadable`, sévérité `warning`, `for: 15m`.

```promql
inquisitor_fail2ban_database_unreadable > 0
```

Le `for` de quinze minutes absorbe un verrou tenu pendant une rafale de
bannissements ou une mise à jour de paquet en cours. La métrique porte aussi
le drapeau d'anomalie, donc le filet `InquisitorAnomalyReported` la voit, mais
en `info` seulement.

## Trouver la source

```bash
ls -l /var/lib/fail2ban/fail2ban.sqlite3
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
sqlite3 -readonly /var/lib/fail2ban/fail2ban.sqlite3 ".tables"
sqlite3 -readonly /var/lib/fail2ban/fail2ban.sqlite3 "PRAGMA integrity_check"
```

Le journal donne la raison exacte, c'est la commande à lire en premier : un
message sqlite d'ouverture, ou `schema has no <table> table`. Les deux
requêtes confirment, l'une sur les tables présentes, l'autre sur l'intégrité
du fichier. Le binaire vient du paquet `sqlite3`, qui n'est pas une dépendance
de l'agent.

## Faux positif

Une base saine dont le schéma a changé à une montée de version de fail2ban
fait remonter un 1 permanent. Ce n'est pas un faux positif : les métriques de
jails sont réellement fausses ou absentes, et c'est le code du collecteur
qu'il faut mettre à jour, pas le seuil. Comparez d'abord
`inquisitor_fail2ban_database_version` avant et après la mise à jour.
