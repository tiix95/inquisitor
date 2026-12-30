# inquisitor_nginx_autoindex_directives

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorNginxDirectoryListing` (warning) |
| Option | `config_files` |

## Ce qu'elle mesure

Nombre de directives `autoindex on;` trouvées dans les fichiers de `config_files`. Le motif exige la forme exacte `autoindex on;`, en début de ligne aux espaces près ; les commentaires ayant été retirés avant l'analyse, une directive commentée ne compte pas.

`autoindex on` fait servir à nginx la liste du contenu d'un répertoire quand aucun fichier d'index ne s'y trouve. Le défaut de nginx est `off`, donc chaque occurrence est une décision explicite prise par quelqu'un. Un listage ouvert livre l'inventaire de la racine documentaire, y compris les fichiers vers lesquels aucun lien ne pointe : sauvegardes, exports, archives oubliées.

La valeur est sommée dans `inquisitor_collector_anomalies{collector="nginx"}`. Le compte n'est pas affecté par le trafic, ce qui justifie le drapeau d'anomalie là où les séries volumétriques ne l'ont pas.

**Les directives `include` ne sont pas suivies** : seuls les fichiers de `config_files` sont lus. Le compte est donc un minorant dès que des vhosts vivent ailleurs.

## Alerte associée

`InquisitorNginxDirectoryListing`, sévérité `warning`, `for: 1h`.

```promql
inquisitor_nginx_autoindex_directives > 0
```

Une heure de délai : la directive ne disparaît pas toute seule, mais ce délai laisse passer un rechargement de configuration en cours d'édition.

## Trouver la source

```bash
grep -rn 'autoindex' /etc/nginx/
nginx -T | grep -B10 'autoindex on'
curl -s http://localhost/uploads/ | head -20
```

Le `grep` donne fichier et ligne. `nginx -T` avec le contexte précédent montre dans quel bloc `location` ou `server` la directive s'applique, ce que la métrique ne dit pas. Le `curl` confirme ce qu'un visiteur obtient réellement : une page `Index of /uploads/` est la preuve.

## Faux positif

Un listage **voulu** est le cas courant : un miroir de paquets, un dépôt de fichiers public, une racine de téléchargement vivent très bien avec `autoindex on`. La métrique n'a aucun moyen de distinguer l'intentionnel de l'oubli. Sur ces hôtes, mettez la règle en silence pour l'instance plutôt que de modifier la configuration.

Une directive présente dans un bloc `location` interne, ou dans un `server` écoutant seulement sur `127.0.0.1`, compte comme les autres : le collecteur ne sait pas si le répertoire est joignable depuis l'extérieur.

À l'inverse, un `autoindex on` rangé dans un fichier inclus depuis `nginx.conf` mais absent de `config_files` n'est pas compté du tout : un zéro sur cette série ne prouve rien tant que `config_files` ne couvre pas tous les vhosts, voir [`inquisitor_nginx_config_files`](inquisitor_nginx_config_files.md).
