# inquisitor_nginx_server_errors_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | `InquisitorNginxServerErrors` (warning) |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de réponses dont le code est supérieur ou égal à 500 sur la fenêtre `event_window`, par fichier d'accès. Ce sont les requêtes que le serveur n'a pas su honorer : 500 applicatif, 502 et 504 d'un backend mort ou trop lent, 503 d'un `limit_req` ou d'un `return 503` de maintenance.

La gauge porte déjà le total de la fenêtre, recalculé à chaque run depuis la queue du journal. Comparez-la à un seuil ; `rate()` sur une gauge de ce type n'a pas de sens.

Un 5xx est toujours un échec visible par le client. La cause est presque toujours derrière nginx, ce qui se vérifie avec [`inquisitor_nginx_upstream_failures_recent`](inquisitor_nginx_upstream_failures_recent.md), lue dans le journal d'erreurs du même hôte.

## Alerte associée

`InquisitorNginxServerErrors`, sévérité `warning`, `for: 15m`.

```promql
inquisitor_nginx_server_errors_recent > 25
```

Le seuil de 25 par heure est celui d'un serveur exposé à Internet. Derrière un VPN, où personne n'envoie de requête malformée au hasard, il peut être divisé par dix.

## Trouver la source

```bash
awk '$9 ~ /^5/ {print $9, $7}' /var/log/nginx/access.log | sort | uniq -c | sort -rn | head
grep -E ' \[(error|crit)\] ' /var/log/nginx/error.log | tail -50
systemctl status nginx.service
```

La première commande donne les codes et les chemins concernés : un seul chemin désigne une route applicative cassée, tous les chemins désignent un backend tombé. Le journal d'erreurs, au même horodatage, nomme l'upstream ou le socket fautif.

## Faux positif

Une maintenance planifiée qui renvoie 503 remplit cette série sans qu'il y ait d'incident. Mettez l'alerte en silence pendant la fenêtre de maintenance plutôt que de relever le seuil.

Un scanner qui envoie des requêtes volontairement malformées peut aussi provoquer des 5xx, notamment sur un backend PHP : le pic est alors un symptôme du balayage, à lire avec [`inquisitor_nginx_suspicious_paths_recent`](inquisitor_nginx_suspicious_paths_recent.md), et non un dysfonctionnement propre du serveur.
