# inquisitor_fail2ban_database_present

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | `InquisitorFail2banDatabaseGone` (warning) |
| Option | `database_path` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent fait un `stat` de `database_path`, jamais une ouverture : le schéma
sqlite est l'affaire privée de fail2ban, et un parser casserait à la
prochaine mise à jour. La série vaut 1 quand le fichier existe, 0 sinon. Une
base effacée, c'est l'historique des bannissements détruit et tous les
bannissements en cours relâchés : la destruction de preuves et la levée de la
défense en une seule opération. L'absence est aussi journalisée en `warning`,
avec le chemin.

## Alerte associée

`InquisitorFail2banDatabaseGone`, sévérité `warning`, `for: 15m`.

```promql
inquisitor_fail2ban_database_present == 0
```

Le `for` de quinze minutes laisse une mise à jour de paquet recréer le
fichier. La métrique ne porte pas le drapeau d'anomalie, donc le filet
`InquisitorAnomalyReported` ne l'attrape pas : cette règle est la seule
couverture de ce constat.

## Trouver la source

```bash
ls -l /var/lib/fail2ban/fail2ban.sqlite3
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
```

La première commande confirme l'absence et donne les droits du répertoire.
Le journal porte le chemin exact qu'a testé l'agent, utile quand
`database_path` a été redéfini dans `[fail2ban]`.

## Faux positif

Un hôte dont fail2ban n'écrit pas sa base à l'emplacement par défaut remonte
un 0 permanent. Pointez `database_path` vers le chemin réellement utilisé,
dans `[fail2ban]`.
