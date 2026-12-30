# inquisitor_nginx_upstream_failures_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | `InquisitorNginxUpstreamFailures` (warning) |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de lignes du journal d'erreurs, sur la fenêtre `event_window`, signalant une panne du service situé derrière nginx. Les motifs cherchés, en sous-chaîne et sans distinction de casse, sont `upstream timed out`, `no live upstreams`, `upstream prematurely closed`, `connect() failed`, `recv() failed` et `upstream sent invalid`.

Tous les niveaux sont pris en compte ici, pas seulement `error` : une ligne comptée l'est sur son texte, indépendamment de son niveau. Une même ligne ne compte qu'une fois, même si elle contient deux des motifs.

La gauge porte le total de la fenêtre, recalculé à chaque run : un seuil, pas un `rate()`.

C'est la série qui explique les 5xx. nginx ne fabrique presque jamais une erreur serveur de lui-même : il rapporte celle du PHP-FPM, du gunicorn ou de l'API derrière lui. Lue à côté de [`inquisitor_nginx_server_errors_recent`](inquisitor_nginx_server_errors_recent.md), elle dit de quel côté du proxy chercher.

## Alerte associée

`InquisitorNginxUpstreamFailures`, sévérité `warning`, `for: 15m`.

```promql
inquisitor_nginx_upstream_failures_recent > 10
```

Dix échecs par heure. L'annotation résume les trois causes : l'application est tombée, elle est saturée, ou on l'attaque à travers nginx.

## Trouver la source

```bash
grep -iE 'upstream timed out|no live upstreams|connect\(\) failed|upstream prematurely closed' \
    /var/log/nginx/error.log | tail -30
nginx -T | grep -A5 'upstream '
systemctl status php8.2-fpm.service
```

La première commande nomme l'upstream et le socket ou le port en cause, chaque ligne de nginx les contenant. `nginx -T` donne la définition des blocs `upstream`, donc les adresses réelles. La troisième vérifie l'état du backend ; remplacez le nom de l'unité par celui de votre application.

## Faux positif

Un redémarrage planifié du backend produit une rafale de `connect() failed` pendant quelques secondes. Le `for: 15m` ne l'absorbe pas toujours, la gauge couvrant une heure glissante : une poignée d'échecs reste visible pendant une heure après l'opération.

`recv() failed` apparaît aussi quand un client ferme sa connexion pendant que nginx lit, sans qu'aucun upstream ne soit en cause. Sur un site à fort trafic mobile, ces lignes forment un plancher permanent. Lisez les lignes avant de réveiller l'équipe applicative.

Un `keepalive` mal réglé entre nginx et son upstream provoque des `upstream prematurely closed` réguliers et bénins. C'est un réglage à corriger, pas un incident.
