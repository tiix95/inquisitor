# inquisitor_nginx_missing_script_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | aucune |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de lignes du journal d'erreurs, sur la fenêtre `event_window`, correspondant à une ressource que nginx a refusé de servir. Quatre motifs sont regroupés ici, cherchés en sous-chaîne sans distinction de casse : `primary script unknown`, `failed (2: no such file or directory)`, `is forbidden` et `directory index of`.

Le regroupement est volontaire. Les quatre sont ce que laisse derrière lui un scanner qui parcourt une racine web, que la cible ait été absente ou simplement fermée. `primary script unknown` est la réponse de PHP-FPM à une demande de fichier `.php` inexistant, autrement dit la signature d'une recherche de porte dérobée. `is forbidden` et `directory index of` sont le refus d'un répertoire sans index : le scanner a visé un répertoire, nginx a dit non.

La gauge porte le total de la fenêtre, recalculé à chaque run : un seuil, pas un `rate()`. Une ligne n'est comptée qu'une fois même si elle contient plusieurs motifs.

Vue côté client, la même activité produit des 404 et des 403 : c'est [`inquisitor_nginx_not_found_recent`](inquisitor_nginx_not_found_recent.md) et [`inquisitor_nginx_unauthorized_recent`](inquisitor_nginx_unauthorized_recent.md). Cette série en donne la contrepartie côté serveur, avec le **chemin sur le disque** que nginx a cherché, ce que le journal d'accès ne contient pas.

## Alerte associée

Aucune règle livrée. Le volume dépend trop du site : une application mono-page qui laisse son routeur gérer les URL inconnues génère ces lignes en continu, un site statique bien rangé n'en produit aucune.

Le signal de sécurité est déjà porté par [`inquisitor_nginx_not_found_recent`](inquisitor_nginx_not_found_recent.md) et [`inquisitor_nginx_suspicious_paths_recent`](inquisitor_nginx_suspicious_paths_recent.md), qui raisonnent en proportion du trafic. Cette série sert au triage : c'est elle qui donne le chemin disque réellement visé.

## Trouver la source

```bash
grep -iE 'Primary script unknown|No such file or directory|is forbidden|directory index of' \
    /var/log/nginx/error.log | tail -40
grep -oE 'request: "[^"]+"' /var/log/nginx/error.log | sort | uniq -c | sort -rn | head
ls -ld /var/www/html /var/www/html/uploads
```

La première commande donne les lignes complètes : chemin disque cherché, adresse du client, URI demandée. La seconde regroupe par ressource visée pour faire apparaître un balayage. Le `ls` vérifie les permissions des répertoires signalés `is forbidden`, qui peuvent aussi révéler une vraie erreur de déploiement.

## Faux positif

Un `favicon.ico`, un `robots.txt` ou un `apple-touch-icon.png` absents produisent ces lignes à chaque visite de navigateur. C'est la première cause, et de loin.

Une application mono-page dont les routes n'existent pas sur le disque fait monter `no such file or directory` à chaque navigation si le `try_files` est mal réglé.

`directory index of ... is forbidden` est le message normal d'un répertoire sans `index.html` et sans `autoindex`, c'est-à-dire d'une configuration correcte. L'absence de cette ligne serait plus inquiétante : elle voudrait dire que le listage est ouvert, ce que mesure [`inquisitor_nginx_autoindex_directives`](inquisitor_nginx_autoindex_directives.md).
