# inquisitor_nginx_top_client_requests_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | `InquisitorNginxSingleClientDominates` (info) |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de requêtes envoyées par le client **le plus bruyant** du journal sur la fenêtre `event_window`. C'est un volume, jamais une identité : l'adresse de ce client n'est pas mise en label et n'est pas journalisée. Un label par adresse ferait exploser la cardinalité, et une série par client sur un serveur public serait ingérable.

La gauge porte le total de la fenêtre, recalculé à chaque run depuis la queue du journal : elle se compare à un seuil ou se met en ratio, jamais via `rate()`. Elle vaut 0 quand aucune adresse n'a été lue.

La valeur ne vaut rien seule : c'est sa proportion dans [`inquisitor_nginx_requests_recent`](inquisitor_nginx_requests_recent.md) qui dit quelque chose. Un client à 80 % du trafic est une machine, pas un public.

## Alerte associée

`InquisitorNginxSingleClientDominates`, sévérité `info`, `for: 15m`.

```promql
inquisitor_nginx_top_client_requests_recent
  / clamp_min(inquisitor_nginx_requests_recent, 1) > 0.8
and inquisitor_nginx_requests_recent > 200
```

Plus de 80 % du trafic pour une seule adresse, sur un journal ayant vu au moins 200 requêtes. Sévérité `info` : les trois explications possibles — aspiration de contenu, force brute, sonde de supervision non déclarée — ne demandent pas la même urgence.

## Trouver la source

```bash
awk '{print $1}' /var/log/nginx/access.log | sort | uniq -c | sort -rn | head -5
awk '$1 == "203.0.113.7" {print $9, $7}' /var/log/nginx/access.log | sort | uniq -c | sort -rn | head -20
nginx -T | grep -E 'set_real_ip_from|real_ip_header'
```

La première commande donne l'adresse que la métrique ne nomme pas : c'est l'étape obligatoire du triage. Reportez-la dans la seconde, qui montre ce que ce client demande — une page unique en boucle est une sonde, une liste de chemins est un balayage. La troisième vérifie qu'un proxy amont ne masque pas les adresses réelles.

## Faux positif

Une sonde de supervision que personne n'a déclarée est le cas le plus courant : elle interroge une URL de santé toutes les dix secondes et devient le client dominant de tout journal peu fréquenté. Vérifiez l'adresse avant toute autre hypothèse.

Derrière un CDN ou un équilibreur de charge sans `real_ip_header`, tout le trafic porte l'adresse du proxy et le ratio vaut 1 en permanence. Corrigez la configuration de nginx, pas le seuil de la règle.

Un robot d'indexation bien élevé, un miroir de paquets ou une sauvegarde qui tire par HTTP produisent la même forme sans aucune malveillance.
