# inquisitor_nginx_window_truncated

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log` |
| Anomalie | non |
| Alerte | `InquisitorNginxWindowTruncated` (info) |
| Option | `max_read_bytes`, `event_window` |

## Ce qu'elle mesure

1 quand la queue lue n'a pas atteint le début de la fenêtre `event_window`. Les comptes de ce journal sont alors un **minorant**, pas une valeur juste.

Deux conditions doivent être réunies pour que la métrique passe à 1 : le fichier est plus gros que `max_read_bytes`, 4 Mio par défaut, **et** l'entrée la plus ancienne effectivement lue est postérieure au début de la fenêtre. Prise isolément, chacune des deux est banale ; ensemble, elles signifient que l'agent a manqué une partie de la fenêtre.

C'est la seule série du collecteur émise aussi bien pour un journal d'accès que pour un journal d'erreurs, et elle ne porte donc que le label `log`, sans `window`.

Le choix d'un plafond de lecture est assumé : un journal d'accès peut faire plusieurs gigaoctets, et le lire en entier toutes les cinq minutes coûterait plus cher que tout le reste de l'agent réuni. Plutôt que de sous-compter en silence, le collecteur le déclare.

## Alerte associée

`InquisitorNginxWindowTruncated`, sévérité `info`, `for: 30m`.

```promql
inquisitor_nginx_window_truncated > 0
```

Sévérité `info` : rien n'est cassé, mais toutes les autres séries de ce journal sont à lire comme des planchers tant qu'elle vaut 1. Deux corrections possibles, données par l'annotation : relever `max_read_bytes`, ou raccourcir `event_window`.

## Trouver la source

```bash
ls -l /var/log/nginx/
du -sh /var/log/nginx/access.log
grep inquisitor_nginx_requests_recent \
    /var/lib/prometheus/node-exporter/inquisitor_nginx.prom
```

La taille du fichier comparée à `max_read_bytes` donne l'ordre de grandeur du dépassement. En divisant la taille par le nombre de requêtes de la fenêtre, on obtient la taille moyenne d'une ligne, donc la valeur à donner à `max_read_bytes` pour couvrir la fenêtre entière.

## Faux positif

Aucun au sens strict : quand la métrique vaut 1, la lecture est bien incomplète. Mais l'alerte peut rester allumée sans qu'il y ait quoi que ce soit à corriger, par exemple sur un serveur dont le trafic est légitimement énorme et dont les comptes volumétriques n'intéressent personne. Dans ce cas, c'est la posture de configuration et le journal d'erreurs qui sont les signaux utiles, et l'alerte peut être mise en silence pour cet hôte.

Un pic de trafic ponctuel — une mise en ligne, un article relayé — fait passer la métrique à 1 pendant quelques heures puis la laisse retomber. Le `for: 30m` ne filtre pas ce cas ; vérifiez le trafic avant de relever définitivement `max_read_bytes`.
