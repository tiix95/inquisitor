# inquisitor_fail2ban_server_responsive

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `command_timeout` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent lance `fail2ban-client ping` et attend `pong`. La série vaut 1 quand
le serveur répond sur sa socket, 0 sinon. Ce contrôle vient en plus de l'état
de l'unité : celle-ci peut rester `active` pendant que la socket du serveur
est bloquée, et un contrôle qui n'interrogerait que systemd déclarerait cet
hôte protégé alors qu'il ne bannit plus personne. Sans drapeau d'anomalie :
c'est une gauge d'état.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la série est purement
contextuelle. C'est sa jumelle inverse
`inquisitor_fail2ban_server_unresponsive`, émise seulement quand
`fail2ban_expected` est vrai, qui déclenche `InquisitorFail2banDown`.

## Trouver la source

```bash
fail2ban-client ping
systemctl is-active fail2ban
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
```

La première commande refait la lecture de l'agent : une absence de `pong`
confirme le constat. La deuxième distingue un serveur mort d'un serveur
bloqué, unité encore active. Le journal du tier `slow` date le constat.

## Faux positif

Un `command_timeout` trop court sur un hôte chargé fait expirer le ping avant
la réponse. Augmentez `command_timeout` dans `[fail2ban]`.
