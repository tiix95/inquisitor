# inquisitor_collector_last_run_timestamp_seconds

| | |
|---|---|
| Origine | [runner](README.md) (meta), écrite dans le `.prom` du collecteur |
| Type | gauge |
| Labels | `collector`, `tier` |
| Anomalie | non |
| Alerte | `InquisitorFastCollectorStale`, `InquisitorSlowCollectorStale`, `InquisitorDailyCollectorStale` |
| Option | aucune |

## Ce qu'elle mesure

L'horodatage Unix du dernier run du collecteur, posé au moment où le runner écrit son `.prom`. C'est la seule série qui révèle un agent mort : un fichier `.prom` continue d'être servi par `node_exporter` jusqu'à ce que quelque chose l'écrase, donc un agent arrêté publie indéfiniment ses dernières valeurs rassurantes. Un Inquisitor silencieux et un hôte sain produisent exactement le même tableau de bord, sauf sur cette métrique. Son label `tier` existe pour qu'un seuil de péremption différent s'applique à chaque cadence.

## Alerte associée

Trois règles, une par tier, toutes construites sur la fraîcheur :

```promql
time() - inquisitor_collector_last_run_timestamp_seconds{tier="fast"} > 300
time() - inquisitor_collector_last_run_timestamp_seconds{tier="slow"} > 1800
time() - inquisitor_collector_last_run_timestamp_seconds{tier="daily"} > 172800
```

`InquisitorFastCollectorStale` est en sévérité `critical`, les deux autres en `warning`. Aucune des trois n'a de clause `for` : l'expression croît mécaniquement avec `time()`, donc elle ne peut pas osciller, et un `for` ne ferait que retarder l'alerte au-delà du seuil qu'elle annonce. Un collecteur `fast` qui tourne chaque minute et dont le seuil est à 300 s a déjà manqué cinq exécutions.

## Trouver la source

```bash
systemctl list-timers 'inquisitor-*'
systemctl status inquisitor@fast.service
ls -l /var/lib/prometheus/node-exporter/
```

Les timers d'abord : un timer désactivé ou en échec explique à lui seul la péremption. Le statut du service du tier concerné dit si la dernière activation a abouti. La date de modification des fichiers du répertoire textfile confirme sur l'hôte ce que Prometheus voit, avant de soupçonner le scrape.

## Faux positif

Un collecteur `daily` muet depuis cinq minutes est un mardi, pas un incident : c'est la raison des trois seuils séparés. Un collecteur désactivé en configuration voit son `.prom` supprimé, donc sa série disparaît au lieu de se périmer, et aucune de ces trois règles ne se déclenche.
