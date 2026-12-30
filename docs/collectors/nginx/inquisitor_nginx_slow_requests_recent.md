# inquisitor_nginx_slow_requests_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | aucune |
| Option | `slow_request_seconds` |

## Ce qu'elle mesure

Nombre de requêtes dont la durée atteint ou dépasse `slow_request_seconds` sur la fenêtre `event_window`, par fichier d'accès. Le défaut est 5.0 secondes.

**Cette série n'est émise que si le journal porte la durée des requêtes.** Le format `combined` de Debian ne contient pas `$request_time` : sur un journal au format `combined`, la série est tout simplement absente, et c'est normal. En pratique elle n'existe que sur un `log_format` JSON déclarant `request_time`. Le collecteur ne publie pas un zéro trompeur : il ne compte les requêtes lentes que s'il a vu au moins une durée dans la fenêtre.

La gauge porte le total de la fenêtre, recalculé à chaque run : un seuil, pas un `rate()`.

Une requête lente n'est pas un incident en soi. Une série de requêtes lentes sur le même chemin est soit un backend saturé, soit une attaque par épuisement : un client qui ouvre des requêtes qu'il laisse traîner occupe un worker pour chacune.

## Alerte associée

Aucune règle livrée, pour deux raisons. La série est absente sur la plupart des hôtes, et un seuil dépend entièrement de ce que le site sert : un export qui prend trente secondes est normal, une page d'accueil de cinq secondes ne l'est pas.

Si le journal est en JSON et que la latence compte, écrivez une règle locale sur `inquisitor_nginx_slow_requests_recent{log="..."}`, avec un seuil observé sur plusieurs jours, et lisez-la à côté de [`inquisitor_nginx_upstream_failures_recent`](inquisitor_nginx_upstream_failures_recent.md).

## Trouver la source

```bash
head -1 /var/log/nginx/access.log
jq -r 'select(.request_time | tonumber >= 5) | "\(.request_time) \(.status) \(.request_uri)"' \
    /var/log/nginx/access.log | tail -20
nginx -T | grep -A3 log_format
```

La première ligne dit immédiatement si le journal est en JSON : s'il ne commence pas par `{`, la série n'existe pas et il n'y a rien à chercher. Le `jq` liste les requêtes lentes avec leur chemin. `nginx -T` montre le `log_format` effectif, donc si `$request_time` y figure.

## Faux positif

Un point d'accès qui produit un export, une archive ou un rapport dépasse les cinq secondes par conception. Relevez `slow_request_seconds`, ou n'alertez que sur les journaux des vhosts concernés.

Un client sur une liaison lente fait monter `$request_time` sans que le serveur y soit pour rien : la variable mesure le temps total, transfert au client compris, pas le temps de traitement. Un gros fichier servi à un mobile en bord de réseau compte comme une requête lente.
