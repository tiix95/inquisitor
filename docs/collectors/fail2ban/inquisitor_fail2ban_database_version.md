# inquisitor_fail2ban_database_version

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `database_path` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent lit la colonne `version` de la table `fail2banDb`, celle dans laquelle
fail2ban déclare lui-même la version de schéma de sa base de bannissements. La
série expose cet entier tel quel. Sur Debian 13 avec fail2ban 1.1.0, la valeur
observée est `4`.

Toutes les métriques de jails de ce collecteur sont des requêtes SQL sur ce
schéma. Cette série sert à voir venir un changement de schéma **avant** qu'il
ne les casse : une montée de version qui change la valeur est le moment de
relire le collecteur, pas le lendemain du jour où les compteurs de
bannissements se sont tus.

Elle n'est émise que si la base s'ouvre et que la table livre une valeur
entière.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : un numéro de schéma n'est
ni bon ni mauvais, c'est une série d'inventaire. La rupture, elle, est portée
par `inquisitor_fail2ban_database_unreadable`, qui passe à 1 dès qu'une table
attendue a disparu.

Une requête utile à garder sous la main sur un parc : la liste des versions en
présence, pour repérer l'hôte qui a migré seul.

```promql
count_values("version", inquisitor_fail2ban_database_version)
```

## Trouver la source

```bash
sqlite3 -readonly /var/lib/fail2ban/fail2ban.sqlite3 \
    "SELECT version FROM fail2banDb"
dpkg-query -W -f '${Version}\n' fail2ban
```

La requête refait exactement la lecture de l'agent ; le binaire vient du
paquet `sqlite3`, qui n'est pas une dépendance de l'agent. La seconde commande
donne la version du paquet qui a écrit ce schéma, les deux allant de pair dans
un rapport de régression.

## Faux positif

Aucun faux positif connu. L'absence de la série, alors que
`inquisitor_fail2ban_database_present` vaut 1, signifie que la table
`fail2banDb` ne porte aucune ligne ou une valeur non entière : regardez
`inquisitor_fail2ban_database_unreadable` et le journal du tier `slow`.
