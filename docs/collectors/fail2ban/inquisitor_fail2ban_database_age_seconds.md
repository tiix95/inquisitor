# inquisitor_fail2ban_database_age_seconds

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `database_path` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent relève la date de dernière écriture de `database_path` par un `stat`,
sans jamais ouvrir le fichier, et expose les secondes écoulées depuis. La
série n'est émise que quand le fichier existe. Elle sert à constater qu'une
base autrefois active s'est figée : plus aucune écriture alors que l'hôte
reçoit toujours des tentatives veut dire que fail2ban ne bannit plus.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la série est purement
contextuelle, à lire à côté d'un constat de jail sourde. Un seuil absolu
serait un faux positif permanent, voir plus bas. La disparition du fichier,
elle, est couverte par `InquisitorFail2banDatabaseGone` via
`inquisitor_fail2ban_database_present`.

## Trouver la source

```bash
ls -l /var/lib/fail2ban/fail2ban.sqlite3
fail2ban-client status
```

La première commande donne la date de dernière écriture, celle-là même que
l'agent a lue ; adaptez le chemin si `database_path` a été redéfini. La
seconde met cet âge en regard des jails réellement configurées.

## Faux positif

La valeur croît sans limite sur un hôte qui ne bannit jamais personne, ce qui
est le cas normal d'un hôte bien filtré en amont. N'écrivez pas de seuil
absolu sur cette série : elle constate un figement, elle ne juge pas un hôte
calme.
