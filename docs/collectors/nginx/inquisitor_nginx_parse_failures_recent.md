# inquisitor_nginx_parse_failures_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | `InquisitorNginxLogFormatUnreadable` (warning) |
| Option | aucune |

## Ce qu'elle mesure

Nombre de lignes de la queue lue que le collecteur n'a pas su interpréter. Deux formats sont compris : le format `combined` de la configuration Debian par défaut, et un `log_format` JSON, reconnu au fait que la ligne commence par `{`. Tout le reste est compté ici.

Une ligne hors fenêtre n'est **pas** une erreur de parsing : elle est reconnue, son horodatage est lu, et elle est simplement ignorée. Sur un serveur peu fréquenté, la queue lue remonte bien au-delà de la fenêtre, ce qui est normal et ne gonfle pas cette série.

La gauge porte le total de la queue lue, recalculé à chaque run : un seuil ou un ratio, jamais `rate()`. Le label `window` est présent pour être cohérent avec les autres séries du journal, mais le compte porte sur tout ce qui a été lu, hors fenêtre compris.

Sans cette métrique, un `log_format` personnalisé donnerait exactement la même image qu'un serveur que personne ne visite : toutes les autres séries à zéro.

## Alerte associée

`InquisitorNginxLogFormatUnreadable`, sévérité `warning`, `for: 30m`.

```promql
inquisitor_nginx_parse_failures_recent
  / clamp_min(
      inquisitor_nginx_requests_recent
        + inquisitor_nginx_parse_failures_recent, 1) > 0.2
```

Plus d'un cinquième des lignes illisibles. En ratio et non en valeur absolue, pour qu'un journal très actif et un journal calme soient jugés de la même façon.

## Trouver la source

```bash
head -3 /var/log/nginx/access.log
nginx -T | grep -A5 'log_format'
grep inquisitor_nginx_parse_failures_recent \
    /var/lib/prometheus/node-exporter/inquisitor_nginx.prom
```

Les trois premières lignes du journal montrent le format réel. `nginx -T` donne les `log_format` déclarés et le `access_log` qui les utilise. Si le format n'est ni `combined` ni du JSON, il faut passer le vhost à l'un des deux : le collecteur ne sait pas en apprendre un troisième.

## Faux positif

La première ligne de la queue lue, presque toujours coupée en son milieu puisque la lecture démarre à un octet arbitraire, n'est **pas** comptée : elle est écartée avant tout parsing. Ce n'est donc pas une source de bruit.

En revanche, une ligne vide au milieu du journal compte pour une erreur, de même qu'une ligne contenant des octets non UTF-8 — un chemin de requête encodé n'importe comment, par exemple — puisque les octets invalides sont remplacés avant le parsing et cassent le motif.

Un `log_format` qui ajoute des champs **après** ceux du format `combined` reste parsé : le motif n'exige pas la fin de ligne. Un format qui en change l'ordre ou en retire un ne l'est pas.

Un journal mixte, parce que le format a été changé sans rotation, donne un ratio intermédiaire qui décroît à mesure que les anciennes lignes sortent de la queue lue. Faites tourner le journal pour en finir immédiatement.
