# inquisitor_nginx_limit_conn_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | aucune |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de lignes du journal d'erreurs, sur la fenêtre `event_window`, contenant `limiting connections` : le message écrit par nginx quand une directive `limit_conn` refuse une connexion parce qu'une adresse en a déjà trop d'ouvertes simultanément.

La gauge porte le total de la fenêtre, recalculé à chaque run : un seuil, pas un `rate()`.

À ne pas confondre avec [`inquisitor_nginx_limit_req_recent`](inquisitor_nginx_limit_req_recent.md) : `limit_req` plafonne un **débit** de requêtes, `limit_conn` un **nombre de connexions simultanées**. Les attaques visées ne sont pas les mêmes. Le second attrape la saturation par connexions lentes maintenues ouvertes, qui n'apparaît pas du tout dans un compte de requêtes puisque, par définition, ces connexions n'en envoient presque aucune.

Si aucune directive `limit_conn` n'est configurée, la série reste à zéro sans rien signifier.

## Alerte associée

Aucune règle livrée. `limit_conn` est beaucoup moins utilisé que `limit_req` et son réglage est très spécifique au site : un seuil générique serait muet sur presque tous les hôtes.

Là où la directive existe et protège quelque chose, une règle locale sur `inquisitor_nginx_limit_conn_recent > 0` se justifie : contrairement au débit, il est rare qu'un client légitime ouvre plus de connexions simultanées que la limite autorisée.

## Trouver la source

```bash
grep -F 'limiting connections' /var/log/nginx/error.log | tail -30
grep -F 'limiting connections' /var/log/nginx/error.log | grep -oE 'client: [0-9a-f.:]+' | sort | uniq -c | sort -rn | head
nginx -T | grep -E 'limit_conn_zone|limit_conn '
ss -tn state established '( sport = :443 )' | wc -l
```

Les deux premières commandes donnent les lignes et la répartition par adresse. `nginx -T` rappelle la zone et son plafond. La dernière compte les connexions réellement établies sur le port TLS, à comparer au plafond.

## Faux positif

Un navigateur ouvre couramment six connexions vers un même hôte, et davantage avec le préchargement. Une limite réglée à deux ou trois connexions par adresse rejette alors des utilisateurs ordinaires.

Derrière un NAT d'entreprise ou un opérateur mobile, des centaines d'utilisateurs partagent une adresse source : la limite par adresse les traite comme un seul client. C'est le faux positif structurel de `limit_conn`, et il ne se corrige pas côté métrique.
