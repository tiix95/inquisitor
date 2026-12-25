# inquisitor_fail2ban_server_dead

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorFail2banDown` (warning) |
| Options | `fail2ban_expected`, `pid_path` dans `[fail2ban]` |

## Ce qu'elle mesure

Même lecture que `inquisitor_fail2ban_server_running`, drapeau d'anomalie en
plus : la série vaut 1 quand fail2ban est attendu sur cet hôte et que le
processus serveur désigné par `pid_path` n'est pas vivant. Elle n'est émise
que si `fail2ban_expected` est à `true`.

Elle vaut aussi 1 quand fail2ban n'est pas installé du tout, c'est-à-dire
quand `config_dir` est absent : sur un hôte qui déclare dépendre de fail2ban,
un paquet désinstallé et un serveur mort sont le même constat, plus rien ne
ralentit un martèlement. C'est alors la seule série émise avec
`inquisitor_fail2ban_tool_unavailable{tool="fail2ban"}`.

## Alerte associée

`InquisitorFail2banDown`, sévérité `warning`, `for: 10m`.

```promql
inquisitor_fail2ban_service_inactive > 0
  or inquisitor_fail2ban_server_dead > 0
```

Le `for` de dix minutes absorbe un redémarrage ordinaire du service. Les deux
conditions sont dans la même règle parce que le processus serveur peut avoir
disparu alors que l'unité se lit encore comme `active`. Ni l'une ni l'autre ne
détecte un serveur vivant qui ne répond plus.

## Trouver la source

```bash
cat /run/fail2ban/fail2ban.pid
cat /proc/$(cat /run/fail2ban/fail2ban.pid)/comm
systemctl status fail2ban
journalctl -u fail2ban --since -1h
```

Les deux premières commandes refont la lecture de l'agent. La troisième dit
si systemd a vu le serveur mourir. Le journal de fail2ban lui-même donne la
cause du départ : erreur de configuration au démarrage, OOM, arrêt manuel. Sur
un hôte sans fail2ban, `ls -d /etc/fail2ban` échoue et c'est l'explication
complète.

## Faux positif

Sur un hôte où fail2ban n'est pas censé tourner, la série ne devrait pas
exister : repassez `fail2ban_expected` à `false` dans `[fail2ban]`. Si le
serveur tourne bel et bien, vérifiez `pid_path` avec
`systemctl show fail2ban -p PIDFile` avant de conclure à une panne.
