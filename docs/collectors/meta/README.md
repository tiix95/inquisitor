# Métriques du runner (meta)

Ces onze séries ne disent pas si l'hôte va bien : elles disent si la **mesure** est encore faite. Le runner exécute chaque collecteur dans son propre `try`/`except` et publie sa santé à côté de ses constats. D'où l'ordre de triage, toujours le même : vérifier le groupe `inquisitor-health` avant de lire le moindre constat du groupe `inquisitor-findings`. Un « zéro anomalie » ne veut rien dire tant que l'agent n'est pas connu vivant, puisqu'un fichier `.prom` continue d'être servi par `node_exporter` jusqu'à ce que quelque chose l'écrase. Aucune de ces métriques ne porte le drapeau d'anomalie, et aucune n'est pilotée par une option de configuration : elles sont toujours présentes.

Elles se répartissent en deux familles. Les sept premières décrivent un collecteur : elles sont écrites dans le `.prom` de ce collecteur et portent les labels `collector` et `tier`, ce dernier existant pour qu'un seuil de péremption différent s'applique à chaque cadence. Les quatre dernières décrivent l'agent entier : elles sont écrites dans `inquisitor_meta.prom`, réécrit à chaque invocation, quel que soit le tier, et ne portent pas de label `collector`.

## Par collecteur, labels `collector` et `tier`

| Métrique | Alerte | Ce qu'elle mesure |
|---|---|---|
| [`inquisitor_collector_success`](inquisitor_collector_success.md) | `InquisitorCollectorFailing` | 1 quand le dernier run s'est terminé sans erreur ; à 0, les constats sont absents, pas à zéro |
| [`inquisitor_collector_duration_seconds`](inquisitor_collector_duration_seconds.md) | aucune | Durée du dernier run, en secondes |
| [`inquisitor_collector_last_run_timestamp_seconds`](inquisitor_collector_last_run_timestamp_seconds.md) | `InquisitorFastCollectorStale`, `InquisitorSlowCollectorStale`, `InquisitorDailyCollectorStale` | Horodatage Unix du dernier run ; seule série qui révèle un agent mort |
| [`inquisitor_collector_anomalies`](inquisitor_collector_anomalies.md) | `InquisitorAnomalyReported` | Somme des métriques marquées anomalie de ce collecteur |
| [`inquisitor_collector_samples`](inquisitor_collector_samples.md) | aucune | Nombre d'échantillons produits par le collecteur |
| [`inquisitor_baseline_present`](inquisitor_baseline_present.md) | `InquisitorNoBaseline` | 1 quand une baseline a été capturée ; émise seulement par les collecteurs qui en gèrent une |
| [`inquisitor_baseline_age_seconds`](inquisitor_baseline_age_seconds.md) | aucune | Secondes écoulées depuis la capture de la baseline |

## Pour l'agent entier, dans `inquisitor_meta.prom`

| Métrique | Alerte | Ce qu'elle mesure |
|---|---|---|
| [`inquisitor_up`](inquisitor_up.md) | aucune | 1 quand l'agent a terminé un run ; la valeur 0 n'est jamais émise |
| [`inquisitor_build_info`](inquisitor_build_info.md) | aucune | Toujours 1 ; la version est dans le label `version` |
| [`inquisitor_collectors_registered`](inquisitor_collectors_registered.md) | aucune | Nombre de collecteurs intégrés à l'agent |
| [`inquisitor_collectors_enabled`](inquisitor_collectors_enabled.md) | aucune | Nombre de collecteurs activés sur cet hôte |

## Pour aller plus loin

- [Le guide d'alerting](../../ALERTING.md), et en particulier [Trouver l'origine d'un constat](../../ALERTING.md#trouver-lorigine-dun-constat)
- [L'index de la documentation](../../README.md)
