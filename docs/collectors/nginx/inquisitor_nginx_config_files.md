# inquisitor_nginx_config_files

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `config_files` |

## Ce qu'elle mesure

Nombre de fichiers de configuration que ce collecteur a effectivement ouverts pour les contrôles de posture. Ce sont les entrées de `config_files` qui existent réellement sur le disque, globs développés ; le défaut couvre la disposition Debian : `/etc/nginx/nginx.conf`, `/etc/nginx/conf.d/*.conf` et `/etc/nginx/sites-enabled/*`.

C'est l'étendue de la vue, et elle donne sa portée à quatre séries : [`server_tokens_on`](inquisitor_nginx_server_tokens_on.md), [`autoindex_directives`](inquisitor_nginx_autoindex_directives.md), [`access_log_disabled`](inquisitor_nginx_access_log_disabled.md) et [`weak_tls_protocols`](inquisitor_nginx_weak_tls_protocols.md) ne parlent que de ces fichiers-là.

**Les directives `include` ne sont pas suivies.** Le collecteur lit du texte, il ne construit pas la configuration effective de nginx. Un hôte qui range ses blocs `server` ailleurs — un répertoire `/etc/nginx/vhosts.d`, un chemin de déploiement applicatif — doit l'ajouter à `config_files`, sans quoi les quatre séries de posture décrivent une configuration qu'elles n'ont jamais lue.

Dans chaque fichier, tout ce qui suit un `#` est retiré, ainsi que les lignes vides : une directive commentée ne compte jamais.

## Alerte associée

Aucune. La valeur attendue dépend entièrement du nombre de vhosts de l'hôte.

Une règle locale a du sens sur un parc homogène : une chute brutale du nombre de fichiers lus signifie qu'un vhost a disparu de `sites-enabled`, ou que `config_files` ne correspond plus à la réalité.

## Trouver la source

```bash
ls -l /etc/nginx/nginx.conf /etc/nginx/conf.d/ /etc/nginx/sites-enabled/
nginx -T | grep -c '^# configuration file'
inquisitor show --collector nginx | grep config
```

La première commande montre ce que le défaut couvre. La seconde compte les fichiers que nginx charge *réellement*, `include` suivis : un écart avec `inquisitor_nginx_config_files` est exactement la zone aveugle du collecteur. La troisième donne la valeur courante sans attendre le prochain run.

## Faux positif

Aucun : la métrique est un inventaire, sans jugement. Le piège n'est pas une fausse alerte, c'est une fausse tranquillité — les contrôles de posture à zéro sur un hôte dont les vhosts ne sont pas dans `config_files` ne veulent rien dire. Comparez les deux premières commandes ci-dessus après toute réorganisation de `/etc/nginx`.

Le glob `/etc/nginx/sites-enabled/*` compte aussi bien les liens symboliques que les fichiers ordinaires. Un fichier de sauvegarde laissé là, `site.conf.bak` par exemple, est donc compté et lu — mais la configuration Debian l'inclut elle aussi, le `include` portant sur `*` et non sur `*.conf` : ses directives s'appliquent réellement. Ce n'est pas un faux positif, c'est un piège de configuration que la métrique rend visible.

Les fichiers de `/etc/nginx/sites-available` ne sont ni lus par le collecteur, ni chargés par nginx tant qu'aucun lien ne les active. Une directive dangereuse qui y dort n'est pas signalée, et c'est correct.
