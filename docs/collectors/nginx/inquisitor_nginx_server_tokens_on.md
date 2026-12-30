# inquisitor_nginx_server_tokens_on

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorNginxVersionExposed` (info) |
| Option | `config_files` |

## Ce qu'elle mesure

1 quand **aucune** directive `server_tokens off` n'a été trouvée dans les fichiers de `config_files`. Seule la valeur `off` compte comme désactivée : nginx en accepte une troisième, `build`, qui remplace le numéro de version par le nom de compilation dans l'en-tête `Server` et les pages d'erreur. C'est toujours une annonce, et elle porte souvent la version malgré tout sur un binaire compilé localement, donc elle laisse la métrique à 1.

Le raisonnement est celui du défaut de nginx : sans directive, `server_tokens` vaut `on`, et le serveur annonce sa version exacte dans l'en-tête `Server` et sur ses pages d'erreur. L'absence de preuve est donc, ici, une preuve d'absence.

La valeur est sommée dans `inquisitor_collector_anomalies{collector="nginx"}`. Le constat est borné et binaire, ce qui est le critère retenu dans ce collecteur pour porter le drapeau : le bruit de fond d'Internet ne peut pas le faire bouger. Le journal du tier `slow` le note en `info` : `nginx announces its version: no server_tokens off directive`.

**Les directives `include` ne sont pas suivies.** Un `server_tokens off;` rangé dans un fichier absent de `config_files` n'est pas vu, et la métrique ment alors dans le sens pessimiste. C'est le faux positif principal de cette série.

## Alerte associée

`InquisitorNginxVersionExposed`, sévérité `info`, `for: 6h`.

```promql
inquisitor_nginx_server_tokens_on > 0
```

Six heures de délai et sévérité `info` : ce n'est pas une vulnérabilité en soi. Comme le dit l'annotation, cela épargne seulement à un attaquant le travail de choisir quel exploit essayer.

## Trouver la source

```bash
grep -rn 'server_tokens' /etc/nginx/
nginx -T | grep server_tokens
curl -sI http://localhost/ | grep -i '^Server:'
```

Le `grep` récursif montre toutes les occurrences sur le disque, y compris celles que le collecteur ne lit pas. `nginx -T` donne la configuration effective, `include` suivis : c'est la référence. Le `curl` tranche définitivement — `Server: nginx/1.26.0` confirme l'exposition, `Server: nginx` montre qu'elle est désactivée.

Pour corriger, ajoutez `server_tokens off;` dans le bloc `http` de `/etc/nginx/nginx.conf`, puis `systemctl reload nginx`.

## Faux positif

Le cas de loin le plus fréquent : la directive existe, mais dans un fichier hors de `config_files`. Si le `curl` montre `Server: nginx` sans numéro alors que la métrique vaut 1, c'est cela. Étendez `config_files` au fichier concerné, ne mettez pas l'alerte en silence — sinon le contrôle ne sert plus à rien le jour où la directive sera retirée.

Un reverse proxy ou un CDN en amont qui réécrit l'en-tête `Server` cache la version au monde extérieur, alors que la métrique reste à 1 : elle décrit la configuration de nginx, pas ce que voit Internet.

`server_tokens build` laisse la métrique à 1, et c'est voulu : l'en-tête annonce alors le nom de compilation. Sur un hôte où ce choix est délibéré et assumé, c'est le seul faux positif par excès de la métrique ; l'alerte est en `info` précisément pour cela.

Un fichier illisible fausse le constat dans le même sens : voir [`inquisitor_nginx_config_unreadable`](inquisitor_nginx_config_unreadable.md).
