# inquisitor_fail2ban_jails_configured

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `command_timeout` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent lit `fail2ban-client status`, aplatit l'arbre ASCII en paires
clé/valeur et compte les entrées de la clé `jail list`. La série donne donc
le nombre de jails réellement configurées dans le serveur en cours
d'exécution, pas dans les fichiers. Elle sert de dénominateur aux autres
constats : une chute de ce compte est le signal d'une défense qu'on a
rognée. Elle n'est pas émise quand `fail2ban-client status` est refusé.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la série est purement
contextuelle. Le constat utile, la comparaison à la baseline, est porté par
`inquisitor_fail2ban_jails_unexpected` et
`inquisitor_fail2ban_jails_missing`.

## Trouver la source

```bash
fail2ban-client status
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
grep inquisitor_fail2ban_jails_configured \
    /var/lib/prometheus/node-exporter/inquisitor_fail2ban.prom
```

La première commande donne la liste exacte des jails. Le journal signale un
refus de la requête ou un dépassement de `max_jails`. La troisième vérifie
que la série est bien écrite dans le fichier textfile.

## Faux positif

Aucun faux positif connu. Si la série disparaît au lieu de changer de valeur,
regardez `inquisitor_fail2ban_query_refused{query="status"}`.
