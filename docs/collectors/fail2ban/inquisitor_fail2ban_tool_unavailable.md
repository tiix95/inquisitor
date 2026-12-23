# inquisitor_fail2ban_tool_unavailable

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | `tool` (`systemctl`, `fail2ban-client`) |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | aucune |

## Ce qu'elle mesure

L'agent cherche les deux outils dont il a besoin : `systemctl` pour l'état de
l'unité, `fail2ban-client` pour tout le reste. La série vaut 1 quand l'outil
nommé par le label n'est pas installé, et la section correspondante de la
collecte est alors sautée. Un 1 sur `tool="fail2ban-client"` sur un hôte qui
est censé se défendre signifie que plus rien n'est mesuré : ni les jails, ni
la configuration, ni le serveur. Ce n'est pas une anomalie en soi, la plupart
des hôtes ne faisant pas tourner fail2ban.

## Alerte associée

Aucune règle dédiée, et la métrique ne porte pas le drapeau d'anomalie :
elle est purement contextuelle, et sert à l'inventaire des dégradations de
visibilité de l'agent. Quand `fail2ban_expected` est à `true`, c'est
`inquisitor_fail2ban_server_unresponsive` qui porte le constat, et donc
`InquisitorFail2banDown` qui alerte.

## Trouver la source

```bash
grep inquisitor_fail2ban_tool_unavailable \
    /var/lib/prometheus/node-exporter/inquisitor_fail2ban.prom
systemctl is-active fail2ban
fail2ban-client ping
```

La première ligne dit quel outil manque, label par label. Les deux suivantes
refont la lecture de l'agent : une commande introuvable confirme le constat.

## Faux positif

Aucun faux positif connu. Sur un hôte sans fail2ban, la série à 1 est le
comportement voulu.
