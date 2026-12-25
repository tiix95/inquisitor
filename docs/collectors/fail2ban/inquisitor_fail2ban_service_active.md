# inquisitor_fail2ban_service_active

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `command_timeout` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent lit `systemctl is-active fail2ban`. La série vaut 1 quand la sortie
est exactement `active`, 0 sinon. Arrêter l'unité est la façon la plus simple
de désarmer la défense, et elle ne laisse aucune trace dans la
configuration : c'est donc le premier état à connaître. C'est une gauge
d'état, sans drapeau d'anomalie, sinon tout hôte sain remonterait une
anomalie permanente.

Elle n'est pas émise du tout sur un hôte sans fail2ban : le collecteur
s'arrête sur `tool_unavailable{tool="fail2ban"}` avant d'appeler `systemctl`.
Une série absente veut donc dire « pas de `/etc/fail2ban` », pas « unité
arrêtée ».

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la série est purement
contextuelle, à lire à côté d'une autre alerte fail2ban. C'est sa jumelle
inverse `inquisitor_fail2ban_service_inactive`, émise seulement quand
`fail2ban_expected` est vrai, qui déclenche `InquisitorFail2banDown`.

Lisez-la avec `inquisitor_fail2ban_server_running` : l'unité peut rester
`active` alors que le processus serveur derrière elle a disparu.

## Trouver la source

```bash
systemctl is-active fail2ban
systemctl status fail2ban
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
```

La première commande refait exactement la lecture de l'agent. La deuxième
donne la raison de l'arrêt : échec, arrêt manuel ou unité masquée. Le journal
du tier `slow` situe le constat dans le temps.

## Faux positif

Aucun faux positif connu. Une valeur à 0 pendant un redémarrage de paquet est
normale : c'est le `for: 10m` de `InquisitorFail2banDown` qui l'absorbe.
