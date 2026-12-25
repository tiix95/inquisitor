# inquisitor_fail2ban_jails_configured

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `database_path` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent exécute `SELECT name FROM jails WHERE enabled = 1` dans la base de
bannissements et compte les lignes rendues. La série donne donc **les jails
que le serveur a enregistrées comme activées dans sa base**, ce qui n'est pas
tout à fait « les jails que le serveur a en mémoire à cet instant » : une jail
ajoutée par un `reload` dont le serveur n'a encore rien écrit n'y est pas, et
une jail que le serveur vient de retirer peut y rester le temps d'une
écriture. L'écart se compte en secondes et la table est la seule vue possible
sans se connecter à la socket de contrôle, voir le
[README du collecteur](README.md).

Elle sert de dénominateur aux autres constats : une chute de ce compte est le
signal d'une défense qu'on a rognée. Elle n'est pas émise quand la base est
absente ou illisible.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la série est purement
contextuelle. Le constat utile, la comparaison à la baseline, est porté par
`inquisitor_fail2ban_jails_unexpected` et
`inquisitor_fail2ban_jails_missing`.

## Trouver la source

```bash
sqlite3 -readonly /var/lib/fail2ban/fail2ban.sqlite3 \
    "SELECT name FROM jails WHERE enabled = 1 ORDER BY name"
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
grep inquisitor_fail2ban_jails_configured \
    /var/lib/prometheus/node-exporter/inquisitor_fail2ban.prom
```

La requête est exactement celle de l'agent et donne la liste des noms ; le
binaire vient du paquet `sqlite3`, qui n'est pas une dépendance de l'agent. Le
journal signale un dépassement de `max_jails`. La troisième commande vérifie
que la série est bien écrite dans le fichier textfile.

## Faux positif

Aucun faux positif connu. Si la série disparaît au lieu de changer de valeur,
regardez `inquisitor_fail2ban_database_present` et
`inquisitor_fail2ban_database_unreadable` : sans base lisible, aucune
métrique de jail n'est émise.
