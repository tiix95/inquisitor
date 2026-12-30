# inquisitor_nginx_limit_req_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | `InquisitorNginxRateLimitSaturated` (info) |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de lignes du journal d'erreurs, sur la fenêtre `event_window`, contenant `limiting requests` : c'est le message qu'écrit nginx chaque fois qu'une directive `limit_req` refuse ou retarde une requête.

La gauge porte le total de la fenêtre, recalculé à chaque run depuis la queue du journal : un seuil, pas un `rate()`.

Une valeur non nulle n'est pas une panne, c'est une défense qui fonctionne. Ce qu'elle dit, c'est que quelque chose pousse contre la limite. La question du triage est : une seule source ou beaucoup ? La réponse est dans [`inquisitor_nginx_top_client_requests_recent`](inquisitor_nginx_top_client_requests_recent.md) — un client unique qui sature la limite est soit une attaque, soit une boucle applicative chez un client légitime.

Si aucune directive `limit_req` n'est configurée, la série reste à zéro et ne dit rien : elle ne mesure pas l'absence de protection.

## Alerte associée

`InquisitorNginxRateLimitSaturated`, sévérité `info`, `for: 15m`.

```promql
inquisitor_nginx_limit_req_recent > 100
```

Cent rejets par heure. Sévérité `info` parce que le serveur, lui, va bien : c'est précisément le comportement attendu de la configuration.

## Trouver la source

```bash
grep -F 'limiting requests' /var/log/nginx/error.log | tail -30
grep -F 'limiting requests' /var/log/nginx/error.log | grep -oE 'client: [0-9a-f.:]+' | sort | uniq -c | sort -rn | head
nginx -T | grep -E 'limit_req_zone|limit_req '
```

La première commande montre les lignes complètes, avec la zone concernée et le serveur visé. La seconde compte les rejets par adresse : une seule adresse dominante se traite au pare-feu ou avec fail2ban. La troisième rappelle quelle zone limite quoi et à quel débit.

## Faux positif

Une limite trop basse pour le trafic réel fait monter la série en permanence et pénalise des utilisateurs légitimes, sans qu'aucune attaque n'existe. Vérifiez le débit de la zone avant de chercher un coupable : c'est le cas le plus fréquent après une mise en production.

Une application mono-page qui déclenche vingt requêtes au chargement sature une limite réglée par requête et par seconde. Le `burst` de la directive existe pour cela.

Un robot d'indexation agressif mais légitime remplit la série sans intention hostile.
