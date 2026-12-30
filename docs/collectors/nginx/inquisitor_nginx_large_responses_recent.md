# inquisitor_nginx_large_responses_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | `InquisitorNginxLargeResponses` (info) |
| Option | `large_response_bytes` |

## Ce qu'elle mesure

Nombre de réponses dont la taille atteint ou dépasse `large_response_bytes` sur la fenêtre `event_window`, par fichier d'accès. Le défaut est 10485760 octets, soit 10 Mio. La taille est lue dans le champ d'octets envoyés du format `combined`, ou dans `body_bytes_sent` — à défaut `bytes_sent` — d'un `log_format` JSON. Une valeur `-` compte comme zéro.

La gauge porte le total de la fenêtre, recalculé à chaque run : un seuil, pas un `rate()`.

L'intérêt de cette série est qu'une exfiltration se voit dans la réponse, pas dans la requête. Un attaquant qui a trouvé une route de téléchargement n'envoie rien de suspect : il reçoit beaucoup. Aucune autre série du collecteur ne regarde le volume sortant.

## Alerte associée

`InquisitorNginxLargeResponses`, sévérité `info`, `for: 15m`.

```promql
inquisitor_nginx_large_responses_recent > 10
```

Sévérité `info` parce que le sens de la valeur dépend entièrement de ce que le serveur distribue : normal là où il sert des archives ou de la vidéo, à expliquer partout ailleurs.

## Trouver la source

```bash
awk '$10 >= 10485760 {print $1, $7, $10}' /var/log/nginx/access.log | sort -k3 -rn | head -20
awk '{total[$1] += $10} END {for (ip in total) print total[ip], ip}' /var/log/nginx/access.log | sort -rn | head
grep inquisitor_nginx_large_responses_recent \
    /var/lib/prometheus/node-exporter/inquisitor_nginx.prom
```

La première commande liste les plus grosses réponses avec leur destinataire et leur chemin. La seconde cumule les octets par adresse source, ce que le collecteur ne fait pas : c'est elle qui distingue un gros téléchargement unique d'un pompage méthodique. Avec un journal JSON, remplacez `$10` par `.body_bytes_sent` dans un `jq`.

## Faux positif

Un serveur qui distribue des images système, des sauvegardes ou des médias dépasse le seuil en permanence. Relevez `large_response_bytes` à la taille typique de ce que vous servez, plutôt que de couper la règle.

Un backend de streaming peut produire une entrée unique de plusieurs gigaoctets pour une session normale. Inversement, une exfiltration lente par petits morceaux reste entièrement sous le seuil : cette série attrape le téléchargement massif, pas le filet d'eau. Pour celui-là, c'est le cumul par adresse, deuxième commande ci-dessus, qui parle.
