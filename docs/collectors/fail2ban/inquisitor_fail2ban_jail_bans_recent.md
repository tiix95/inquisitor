# inquisitor_fail2ban_jail_bans_recent

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | `jail`, `window` |
| Anomalie | non |
| Alerte | `InquisitorFail2banBanSurge` (info) |
| Options | `ban_window`, `max_jails` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent compte dans la table `bans` de la base de bannissements les lignes
dont le `timeofban` tombe dans la fenêtre, jail par jail. La série donne donc
le nombre de bannissements qu'une jail a prononcés pendant les
`ban_window` dernières. Le label `window` reprend la valeur de l'option telle
qu'elle est écrite dans `[fail2ban]`, `1h` par défaut : une requête lit la
largeur de sa propre fenêtre sans avoir à ouvrir la configuration de l'hôte.

C'est la preuve que l'action de bannissement part réellement. Une jail qui
remonte un compte nul pendant que les tentatives arrivent ne protège rien,
même si le serveur tourne.

C'est une **gauge sur fenêtre, pas un compteur**, et le choix n'est pas
cosmétique. La table d'historique est purgée par `dbpurgeage`, le réglage de
rétention de fail2ban. Un total lu dans la base décroîtrait donc à chaque
purge, et Prometheus lirait cette décroissance comme la remise à zéro d'un
compteur, c'est-à-dire comme un redémarrage du processus : un `increase()` sur
cette série rendrait des chiffres faux. La fenêtre est calculée par l'agent et
la valeur se lit telle quelle.

## Alerte associée

`InquisitorFail2banBanSurge`, sévérité `info`, sans `for`.

```promql
inquisitor_fail2ban_jail_bans_recent > 20
```

fail2ban qui fait son travail n'est pas un incident : la règle est
informative. Le signal utile est la forme du pic. Vingt bannissements sur une
jail en une heure, c'est un mot de passe mal tapé en boucle ou un scanner ;
le même pic simultané sur plusieurs jails et plusieurs réseaux source est une
tentative distribuée. Ajustez le seuil par hôte, il dépend entièrement de
l'exposition.

## Trouver la source

```bash
sqlite3 -readonly /var/lib/fail2ban/fail2ban.sqlite3 \
    "SELECT jail, COUNT(*) FROM bans WHERE timeofban >= strftime('%s','now') - 3600 GROUP BY jail"
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
```

La requête refait exactement le calcul de l'agent pour une fenêtre d'une
heure ; remplacez `3600` par la largeur de `ban_window` en secondes. Le binaire
vient du paquet `sqlite3`, qui n'est pas une dépendance de l'agent. Le journal
du tier `slow` donne les adresses bannies, au plus 20 par jail.

## Faux positif

Aucun faux positif connu. Au-delà de `max_jails` jails activées, les jails
restantes ne sont pas inspectées et leur série n'existe pas : le fait est
journalisé en `warning`. Changer `ban_window` change la valeur du label
`window`, donc crée une nouvelle série : l'ancienne cesse d'être alimentée et
disparaît après la rétention de Prometheus.
