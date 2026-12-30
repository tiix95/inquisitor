# inquisitor_nginx_access_log_disabled

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorNginxAccessLoggingDisabled` (warning) |
| Option | `config_files` |

## Ce qu'elle mesure

Nombre de directives `access_log off;` trouvées dans les fichiers de `config_files`. Le motif exige la forme exacte `access_log off;`, en début de ligne aux espaces près. Les commentaires étant retirés avant l'analyse, une directive commentée ne compte pas.

Un bloc `server` ou `location` qui ne journalise rien ne peut pas être audité après coup. Plus immédiatement : tous les comptes de ce collecteur s'arrêtent à sa porte. Les requêtes servies par ce bloc n'apparaissent ni dans [`requests_recent`](inquisitor_nginx_requests_recent.md), ni dans [`not_found_recent`](inquisitor_nginx_not_found_recent.md), ni dans [`suspicious_paths_recent`](inquisitor_nginx_suspicious_paths_recent.md). Une zone sensible privée de journal est donc invisible de bout en bout.

La valeur est sommée dans `inquisitor_collector_anomalies{collector="nginx"}`, et le journal du tier `slow` le note en `warning` : `nginx access logging disabled by N directive(s)`.

**Les directives `include` ne sont pas suivies** : un `access_log off;` dans un fichier hors de `config_files` n'est pas compté.

## Alerte associée

`InquisitorNginxAccessLoggingDisabled`, sévérité `warning`, `for: 1h`.

```promql
inquisitor_nginx_access_log_disabled > 0
```

Une heure de délai, comme les autres règles de posture : une configuration ne change pas d'elle-même, et ce délai absorbe une édition en cours.

## Trouver la source

```bash
grep -rn 'access_log' /etc/nginx/
nginx -T | grep -B15 'access_log off'
curl -s http://localhost/health && tail -1 /var/log/nginx/access.log
```

Le `grep` localise la directive. `nginx -T` avec le contexte amont montre quel bloc `server` ou `location` est concerné, ce que la métrique ne dit pas. La troisième commande vérifie concrètement : une requête qui n'ajoute aucune ligne au journal confirme que le bloc visé ne journalise rien.

## Faux positif

Un point de contrôle de santé interrogé toutes les dix secondes est très souvent exclu du journal exprès, pour ne pas le noyer. C'est une pratique défendable, et c'est le principal faux positif de cette série : la métrique ne distingue pas un `location = /health` muet d'un `server` entier privé de journal.

Un bloc qui redirige simplement vers HTTPS, sans rien servir, est aussi un candidat légitime au silence.

Si l'exclusion est voulue, restreignez-la au `location` concerné plutôt qu'au `server`, et mettez la règle en silence pour cette instance en gardant la mesure. Dans tous les cas, vérifiez avec `nginx -T` l'étendue réelle du bloc : un `access_log off;` placé dans `http` coupe le journal de tout l'hôte.
