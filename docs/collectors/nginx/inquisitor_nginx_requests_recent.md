# inquisitor_nginx_requests_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | aucune directement ; dénominateur de `InquisitorNginxNotFoundFlood` et `InquisitorNginxSingleClientDominates` |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de requêtes servies sur la fenêtre `event_window`, par fichier d'accès. Le collecteur relit la queue du journal à chaque run, parse chaque ligne au format `combined` ou en JSON, et ne compte que les entrées dont l'horodatage tombe dans la fenêtre.

**Ce n'est pas un compteur.** La gauge contient déjà « combien sur la fenêtre », recalculée de zéro à chaque run, l'agent ne gardant aucun état entre deux passages. Une règle la compare donc à un seuil : `rate()` et `increase()` sur cette série ne veulent rien dire.

Le label `log` porte le nom du fichier, pas son chemin — `access.log`, `site-a.access.log` — ce qui donne une série par vhost. Deux fichiers homonymes dans des répertoires différents feraient deux séries identiques, que node_exporter rejette pour toute la collecte : dans ce cas seulement, le label repasse au chemin complet. Le label `window` reprend la valeur de `event_window` ; la changer change le label, donc casse toute requête qui filtre dessus.

Seule, la valeur n'est pas un constat de sécurité : c'est le dénominateur qui donne leur sens aux autres comptes du même journal.

## Alerte associée

Aucune règle dédiée. La série apparaît dans deux expressions, comme dénominateur et comme garde de volume minimal :

```promql
inquisitor_nginx_not_found_recent
  / clamp_min(inquisitor_nginx_requests_recent, 1) > 0.5
and inquisitor_nginx_requests_recent > 100
```

Le `clamp_min` évite la division par zéro sur un serveur au repos, et le seuil de 100 requêtes évite qu'un ratio calculé sur trois requêtes déclenche une alerte.

## Trouver la source

```bash
wc -l /var/log/nginx/access.log
awk '{print $9}' /var/log/nginx/access.log | sort | uniq -c | sort -rn
grep inquisitor_nginx_requests_recent \
    /var/lib/prometheus/node-exporter/inquisitor_nginx.prom
```

La répartition par code de statut situe immédiatement le trafic. Le `.prom` rappelle la valeur et la fenêtre du dernier run. Avec un `log_format` JSON, remplacez l'`awk` par `jq -r .status`.

## Faux positif

Une valeur basse n'est pas forcément un serveur calme : elle peut venir d'un `access_log off` quelque part dans la configuration — voir [`inquisitor_nginx_access_log_disabled`](inquisitor_nginx_access_log_disabled.md) — ou d'un format de journal que le collecteur ne sait pas lire, auquel cas [`inquisitor_nginx_parse_failures_recent`](inquisitor_nginx_parse_failures_recent.md) monte en miroir. Vérifiez ces deux séries avant de conclure que le trafic a chuté.

Sur un journal plus gros que `max_read_bytes` sur la fenêtre, la valeur est un minorant : [`inquisitor_nginx_window_truncated`](inquisitor_nginx_window_truncated.md) passe alors à 1.
