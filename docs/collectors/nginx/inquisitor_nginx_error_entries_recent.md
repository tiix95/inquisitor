# inquisitor_nginx_error_entries_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | aucune |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre d'entrées du journal d'erreurs, sur la fenêtre `event_window`, dont le niveau est `error`, `crit`, `alert` ou `emerg`. Les niveaux `warn` et inférieurs sont exclus : sur un serveur actif ils sont du bruit permanent et rendraient la série inutilisable.

Le collecteur ne retient que les lignes commençant par un en-tête `AAAA/MM/JJ HH:MM:SS [niveau]`, le format d'une entrée du journal d'erreurs de nginx. L'horodatage est lu comme une heure **locale**, nginx l'écrivant sans décalage : l'agent et le serveur qu'il observe partagent la même horloge et le même fuseau.

La gauge porte le total de la fenêtre, recalculé à chaque run depuis la queue du journal : un seuil, pas un `rate()`.

C'est l'agrégat de niveau. Les familles de causes ont leurs propres séries, toutes lues dans les mêmes lignes : [`upstream_failures_recent`](inquisitor_nginx_upstream_failures_recent.md), [`tls_errors_recent`](inquisitor_nginx_tls_errors_recent.md), [`limit_req_recent`](inquisitor_nginx_limit_req_recent.md), [`worker_crashes_recent`](inquisitor_nginx_worker_crashes_recent.md), [`missing_script_recent`](inquisitor_nginx_missing_script_recent.md).

## Alerte associée

Aucune. Un seuil sur le total mélangerait un backend mort et un scanner qui teste des suites TLS, deux incidents de nature et d'urgence très différentes, déjà couverts par les règles dédiées.

La série reste utile en triage : quand elle monte sans qu'aucune série spécialisée ne bouge, c'est qu'une cause non reconnue est à l'œuvre et qu'il faut lire le journal directement.

## Trouver la source

```bash
grep -oE '\[(error|crit|alert|emerg)\]' /var/log/nginx/error.log | sort | uniq -c
grep -E ' \[(error|crit|alert|emerg)\] ' /var/log/nginx/error.log | tail -50
awk '{print $1, $2}' /var/log/nginx/error.log | tail -1
```

La première commande donne la répartition par niveau. La seconde montre les dernières entrées, texte complet. La troisième donne l'horodatage de la dernière ligne, à comparer à l'heure de l'hôte : un décalage de fuseau entre nginx et l'agent décalerait la fenêtre.

## Faux positif

Un `[error]` n'est pas toujours un incident du serveur. Les plus fréquents sur un hôte exposé sont du HTTP envoyé sur le port TLS, une requête interrompue par un client qui a fermé sa connexion, et des fichiers absents demandés par des robots. Ils remplissent la série sans que rien ne soit à réparer.

Une rotation du journal d'erreurs remet la queue lue à quelques lignes : la série tombe brutalement sans que la situation se soit améliorée. Elle remonte au run suivant si la cause persiste.
