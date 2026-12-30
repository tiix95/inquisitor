# inquisitor_nginx_suspicious_methods_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | `InquisitorNginxSuspiciousMethod` (warning) |
| Option | `suspicious_methods` |

## Ce qu'elle mesure

Nombre de requêtes, sur la fenêtre `event_window`, dont la méthode HTTP figure dans `suspicious_methods`. La comparaison est faite en majuscules, sur la méthode exacte, pas en sous-chaîne.

Le défaut est `TRACE, TRACK, CONNECT, DEBUG, PROPFIND`. `TRACE` et `TRACK` renvoient la requête au client et servent à exfiltrer des en-têtes. `CONNECT` demande au serveur d'ouvrir un tunnel vers ailleurs : c'est la méthode qu'on essaie sur un proxy pour s'en servir comme relais. `DEBUG` active des fonctions de débogage sur certains serveurs applicatifs. `PROPFIND` appartient à WebDAV et énumère le contenu d'un répertoire.

La gauge porte le total de la fenêtre, recalculé à chaque run : un seuil, pas un `rate()`. La méthode et le début du chemin partent au journal du tier `slow` en `info`, au plus 20 entrées par run.

## Alerte associée

`InquisitorNginxSuspiciousMethod`, sévérité `warning`, `for: 5m`.

```promql
inquisitor_nginx_suspicious_methods_recent > 0
```

Seuil à zéro : une méthode qui n'a pas à être servie ne doit pas apparaître une seule fois. Comme le dit l'annotation, c'est soit une sonde, soit un proxy qu'on essaie d'utiliser comme relais ouvert.

## Trouver la source

```bash
awk '{print $6}' /var/log/nginx/access.log | tr -d '"' | sort | uniq -c | sort -rn
grep -E '"(TRACE|TRACK|CONNECT|DEBUG|PROPFIND) ' /var/log/nginx/access.log | tail -30
journalctl -u inquisitor@slow.service --since -1h | grep 'suspicious requests'
```

La première commande donne la répartition complète des méthodes vues sur ce journal, ce qui montre aussi les méthodes légitimes à ne pas ajouter à la liste. Le `grep` donne les lignes complètes, dont le code de retour : un 405 ou un 400 veut dire que nginx a refusé, un 200 sur `TRACE` est un vrai problème de configuration.

## Faux positif

Un hôte qui sert réellement du WebDAV voit `PROPFIND` en permanence : retirez cette méthode de `suspicious_methods`, en recopiant le reste de la liste puisque l'option remplace le défaut.

Inversement, sur un hôte qui ne sert aucune API, ajoutez `PUT` et `DELETE` : elles ne sont pas dans le défaut parce qu'elles sont légitimes partout où une API existe.

Une sonde de supervision ou un scanner de conformité envoie souvent un `TRACE` unique pour vérifier qu'il est bien refusé. L'alerte se déclenche alors sur un contrôle qui confirme que la configuration est correcte. Déclarez la sonde, ou vérifiez l'adresse source avant d'escalader.
