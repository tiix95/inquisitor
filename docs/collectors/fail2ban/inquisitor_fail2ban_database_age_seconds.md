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

L'agent relève la date de dernière écriture de `database_path` par un `stat`
et expose les secondes écoulées depuis. La série n'est émise que quand le
fichier existe.

**Ce n'est pas un signal de vivacité.** La base n'est écrite qu'à un
bannissement ou à un débannissement : sur un hôte calme, elle peut
légitimement dater de plusieurs jours sans que rien n'aille mal. La valeur ne
dit donc jamais à elle seule si fail2ban fonctionne. Elle sert à constater
qu'une base **autrefois active** s'est figée, et uniquement par comparaison
avec son propre passé.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la série est purement
contextuelle, à lire à côté de `inquisitor_fail2ban_server_running` et de
`inquisitor_fail2ban_jail_bans_recent`. Un seuil absolu serait un faux positif
permanent, voir plus bas. La disparition du fichier, elle, est couverte par
`InquisitorFail2banDatabaseGone` via
`inquisitor_fail2ban_database_present` ; un fichier présent et illisible par
`InquisitorFail2banDatabaseUnreadable`.

## Trouver la source

```bash
ls -l /var/lib/fail2ban/fail2ban.sqlite3
sqlite3 -readonly /var/lib/fail2ban/fail2ban.sqlite3 \
    "SELECT jail, MAX(timeofban) FROM bans GROUP BY jail"
```

La première commande donne la date de dernière écriture, celle-là même que
l'agent a lue ; adaptez le chemin si `database_path` a été redéfini. La
requête donne la date du dernier bannissement par jail, ce qui dit si l'âge du
fichier s'explique simplement par un hôte tranquille ; le binaire vient du
paquet `sqlite3`, qui n'est pas une dépendance de l'agent.

## Faux positif

La valeur croît sans limite sur un hôte qui ne bannit jamais personne, ce qui
est le cas normal d'un hôte bien filtré en amont. N'écrivez pas de seuil
absolu sur cette série : elle constate un figement, elle ne juge pas un hôte
calme.
