# inquisitor_nginx_not_found_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | `InquisitorNginxNotFoundFlood` (warning) |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de réponses de code 404 sur la fenêtre `event_window`, par fichier d'accès. La gauge contient le total de la fenêtre, recalculé à chaque run en relisant la queue du journal : elle se compare à un seuil ou se met en ratio, jamais via `rate()`.

Le 404 est la trace que laisse quelqu'un qui cherche. Un attaquant qui déroule une liste de chemins connus — panneaux d'administration, sauvegardes oubliées, fichiers de configuration — produit presque exclusivement des 404, parce que la quasi-totalité de sa liste ne correspond à rien sur cet hôte. C'est pourquoi la règle raisonne en proportion du trafic et non en valeur absolue : ce qui est anormal, ce n'est pas d'avoir des 404, c'est que la majorité du trafic en soit.

## Alerte associée

`InquisitorNginxNotFoundFlood`, sévérité `warning`, `for: 15m`.

```promql
inquisitor_nginx_not_found_recent
  / clamp_min(inquisitor_nginx_requests_recent, 1) > 0.5
and inquisitor_nginx_requests_recent > 100
```

Plus de la moitié des requêtes en 404, sur un journal qui a vu au moins 100 requêtes. Les deux conditions comptent : sans la seconde, un serveur quasi inactif alerterait sur deux requêtes égarées.

## Trouver la source

```bash
awk '$9 == 404 {print $7}' /var/log/nginx/access.log | sort | uniq -c | sort -rn | head -30
awk '$9 == 404 {print $1}' /var/log/nginx/access.log | sort | uniq -c | sort -rn | head
ls -ld /var/www/html
```

La liste des chemins tranche tout de suite : des noms de panneaux d'administration et de fichiers de sauvegarde sont un balayage, une poignée d'URL applicatives répétées est une régression de déploiement. La répartition par adresse dit si une seule source est en cause. Le `ls` vérifie la troisième hypothèse : une racine web absente renvoie 404 sur tout.

## Faux positif

Un déploiement qui a effacé ou déplacé la racine documentaire produit exactement la même forme : beaucoup de requêtes, presque toutes en 404. L'annotation de la règle le dit explicitement. Regardez la liste des chemins avant de parler d'attaque.

Un site en refonte, dont les anciennes URL ne sont plus redirigées, tient le ratio au-dessus du seuil tant que les robots d'indexation réessaient les anciens liens. C'est un vrai constat, pas une attaque.
