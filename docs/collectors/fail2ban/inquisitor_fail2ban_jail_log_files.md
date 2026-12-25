# inquisitor_fail2ban_jail_log_files

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | `jail` |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `max_jails` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent compte les lignes de la table `logs` de la base de bannissements,
groupées par jail. La série donne le nombre de fichiers de log que le filtre
de cette jail suit. Un filtre qui lit des fichiers et n'en a aucun ne verra
jamais la moindre tentative : la jail existe, elle est activée, et elle est
aveugle.

## Attention : 0 est une valeur normale

C'est le point à retenir de cette fiche. **Une valeur à 0 n'est pas un
défaut dans le cas général.** Une jail dont le `backend` est `systemd` lit le
journal et ne suit aucun fichier par conception : son compte est à 0 et le
restera. C'est le cas de la jail `sshd` telle que Debian la livre.

La base de bannissements ne dit pas quel backend une jail utilise. Un 0 y est
donc strictement indiscernable entre « jail sur backend `systemd` » et
« `logpath` cassé ». C'est pourquoi cette métrique ne porte **aucune alerte**
et aucun drapeau d'anomalie : une règle écrite dessus se déclencherait sur
l'installation par défaut de Debian.

Ce qui reste exploitable, c'est le **changement** : une jail qui suivait deux
fichiers et qui n'en suit plus aucun a perdu son `logpath`. Interrogez la
série par sa variation, jamais par son niveau.

```promql
changes(inquisitor_fail2ban_jail_log_files[1d]) > 0
```

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie, pour la raison ci-dessus.

## Trouver la source

```bash
sqlite3 -readonly /var/lib/fail2ban/fail2ban.sqlite3 \
    "SELECT jail, path FROM logs ORDER BY jail"
grep -r backend /etc/fail2ban/jail.local /etc/fail2ban/jail.d/
```

La requête donne les chemins que l'agent a comptés, jail par jail ; le binaire
vient du paquet `sqlite3`, qui n'est pas une dépendance de l'agent. La seconde
commande tranche la seule question que la base ne répond pas : un 0 sur une
jail en backend `systemd` est normal, un 0 sur une jail en backend fichier ne
l'est pas.

## Faux positif

Une jail en backend `systemd` remonte 0 en permanence, et c'est correct. Au-delà
de `max_jails` jails activées, les jails restantes ne sont pas inspectées et
leur série n'existe pas : le fait est journalisé en `warning`.
