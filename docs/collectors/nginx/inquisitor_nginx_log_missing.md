# inquisitor_nginx_log_missing

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorNginxLogMissing` (critical) |
| Option | `access_logs`, `error_logs` |

## Ce qu'elle mesure

Nombre d'entrées de `access_logs` et `error_logs` qui ne correspondent à **aucun** fichier sur le disque. Un chemin littéral absent compte pour un. Un glob qui ne correspond à rien compte aussi pour un : `/var/log/nginx/*access.log` qui ne ramène rien sur un hôte servant du HTTP est précisément l'aveuglement que ce contrôle cherche.

C'est la seule métrique volumétrique du collecteur à porter le drapeau d'anomalie, parce qu'elle est bornée et binaire par nature : les constats de volume sont laissés aux règles d'alerting, mais un journal disparu invalide tous les autres constats de ce collecteur. Sa valeur est sommée dans `inquisitor_collector_anomalies{collector="nginx"}`.

Les chemins concernés ne sont pas mis en label. Ils partent au journal du tier `slow`, en `warning`, sous la forme `nginx log files missing: ...`, au plus 20 par run.

## Alerte associée

`InquisitorNginxLogMissing`, sévérité `critical`, `for: 15m`.

```promql
inquisitor_nginx_log_missing > 0
```

C'est la première règle du fichier, et volontairement : tout le reste du groupe est lu dans un journal, donc un journal qui n'existe plus rend muet l'ensemble des constats nginx de cet hôte.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep 'log files missing'
ls -l /var/log/nginx/
nginx -T | grep -E 'access_log|error_log'
```

Le journal nomme les entrées fautives, c'est le point de départ. `ls` montre ce qui existe réellement. `nginx -T` affiche la configuration effective, `include` suivis, et dit donc où nginx écrit vraiment ses journaux — à comparer avec `access_logs` et `error_logs`.

## Faux positif

Un hôte dont les vhosts écrivent sous un autre nom que `*access.log`, par exemple `/var/log/nginx/site.log`, laisse le glob par défaut vide : la métrique monte alors que rien n'a disparu. Corrigez `access_logs`, ne coupez pas la série.

Juste après une rotation logrotate avec `create`, le fichier existe toujours et la métrique ne bouge pas. Avec une rotation qui laisse le répertoire vide quelques secondes, un run tombant pile dans cet intervalle fait monter la métrique pour un cycle : le `for: 15m` de la règle absorbe ce cas.

Un nginx fraîchement installé qui n'a encore jamais servi de requête n'a pas forcément de fichier d'accès. La série monte jusqu'à la première requête.
