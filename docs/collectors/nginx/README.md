# Collecteur `nginx`

Ce collecteur décrit la surface HTTP d'un serveur nginx : ce que les journaux prouvent, et ce que la configuration affaiblit. Il lit la queue de chaque journal d'accès pour compter ce qui s'est passé sur une fenêtre glissante, la queue de chaque journal d'erreurs pour les pannes que nginx rapporte sur lui-même et sur ses upstreams, et le texte des fichiers de configuration pour les directives qui exposent le serveur ou l'aveuglent.

Tier : `slow` (`inquisitor@slow.service`, toutes les 5 minutes). Section de configuration : `[nginx]`, dans `/etc/inquisitor/conf.d/nginx.conf`. Toutes les métriques sont des gauges et portent le préfixe `inquisitor_nginx_`.

## Un paquet séparé

Le module et son fragment de configuration sont livrés par le paquet Debian **`inquisitor-nginx`**, distinct de l'agent : un serveur web n'est pas sur tous les hôtes, et le collecteur n'est installé que là où nginx tourne réellement. L'agent le connaît comme un module optionnel et ne l'enregistre tout simplement pas quand le fichier est absent.

```bash
apt install inquisitor-nginx
inquisitor show --collector nginx
```

Les règles d'alerting sont dans le même paquet, pour la même raison : un hôte sans `inquisitor-nginx` ne produit jamais ces séries, et charger des règles qui ne peuvent pas se déclencher ne fait qu'allonger la liste.

```bash
cp /usr/share/inquisitor-nginx/alerts/inquisitor-nginx.rules.yml \
    /etc/prometheus/rules/inquisitor-nginx.rules.yml
systemctl reload prometheus
```

Sur un hôte où ni journal ni fichier de configuration nginx n'existe, le collecteur émet `inquisitor_nginx_installed` à 0 et s'arrête là. Aucune autre série, donc aucune fausse anomalie de posture sur une machine qui n'a jamais servi de HTTP.

## Ce qu'il ne fait pas

`nginx -t` n'est **jamais** lancé. L'unité de l'agent pose `ProtectSystem=strict` et n'accorde pas `CAP_DAC_OVERRIDE`, donc `/var/log` lui est en lecture seule ; or un test de configuration ouvre en écriture chaque journal déclaré. Il échouerait faute de privilège et signalerait une configuration valide comme cassée. La posture est donc lue dans le texte de la configuration, ce qui a une conséquence à garder en tête en permanence : **les directives `include` ne sont pas suivies**, seuls les fichiers de `config_files` sont lus.

Les constats de volume ne portent **pas** le drapeau d'anomalie, et c'est délibéré. Un serveur exposé à Internet voit des centaines de requêtes de balayage par heure ; verser ce compte dans `inquisitor_collector_anomalies` enterrerait tous les autres constats sous le bruit de fond du réseau ouvert. Seuls les constats bornés et binaires sont marqués : un serveur qui annonce sa version, un listage de répertoire ouvert, un journal d'accès désactivé, un protocole TLS faible, un fichier de journal disparu. Le volume est exposé en gauges brutes, et ce sont les règles d'alerting qui décident de ce qu'est une rafale.

Aucun état n'est conservé entre deux runs. Les comptes viennent d'une relecture de la queue du journal, filtrée sur l'horodatage des entrées, comme le fait le collecteur `accounts` pour les échecs SSH.

## Les gauges `_recent` ne sont pas des compteurs

Chaque gauge `_recent` contient déjà « combien sur la fenêtre `event_window` », recalculé de zéro à chaque run. Une règle d'alerte la compare à un seuil ou la met en ratio : **jamais** de `rate()` ni d'`increase()`. La fenêtre est portée par le label `window`, et changer `event_window` invalide tous les seuils des règles livrées, calibrées pour une heure.

## Deux formats de journal

Le collecteur comprend le format `combined` de la configuration Debian par défaut, et un `log_format` JSON, reconnu au fait que la ligne commence par `{`. Un format personnalisé n'est pas analysé : ses lignes alimentent [`parse_failures_recent`](inquisitor_nginx_parse_failures_recent.md), et la règle `InquisitorNginxLogFormatUnreadable` se déclenche au-delà d'un cinquième de lignes illisibles. Sans ce garde-fou, un format inconnu ressemblerait trait pour trait à un serveur que personne ne visite.

Un champ n'existe que dans le format JSON : `request_time`. C'est pourquoi [`slow_requests_recent`](inquisitor_nginx_slow_requests_recent.md) est absente des journaux au format `combined`.

## Une série par fichier de journal

Le label `log` porte le **nom du fichier**, pas son chemin : `access.log`, `site-a.access.log`. `/var/log/nginx` étant le même répertoire sur tous les hôtes Debian, c'est le nom du vhost qui est lisible sur un tableau de bord. Deux fichiers homonymes dans des répertoires différents produiraient deux séries identiques, que node_exporter rejette pour toute la collecte : dans ce cas précis, et dans celui-là seulement, le label repasse au chemin complet.

Aucune adresse IP ne devient un label. La cardinalité serait non bornée ; seuls des volumes agrégés sont exposés, et les chemins ou agents suspects partent au journal du tier `slow`, au plus 20 par constat et par run.

## Options

| Option | Défaut | Effet |
|---|---|---|
| `enabled` | `true` | À `false`, le collecteur est désactivé sans désinstaller le paquet, et son `.prom` est supprimé. |
| `access_logs` | `/var/log/nginx/*access.log` | Journaux d'accès analysés, chemins littéraux ou globs. Un glob qui ne correspond à rien compte comme un journal manquant. |
| `error_logs` | `/var/log/nginx/*error.log` | Journaux d'erreurs analysés, mêmes règles. |
| `config_files` | `/etc/nginx/nginx.conf, /etc/nginx/conf.d/*.conf, /etc/nginx/sites-enabled/*` | Fichiers lus pour les contrôles de posture. Les `include` n'étant pas suivis, un hôte qui range ses blocs `server` ailleurs doit les ajouter ici. |
| `event_window` | `1h` | Fenêtre glissante des gauges `_recent`, en durée systemd (`1h`, `30m`, `2d`). Une valeur qui n'est pas un `<chiffres><unite>` simple est refusée et remplacée par `1h` : la valeur atteint un label. |
| `max_read_bytes` | `4194304` | Plafond d'octets lus dans la queue d'un journal, par run. Plancher dur à 4096. Un journal plus bavard que ce plafond sur la fenêtre met `window_truncated` à 1. |
| `suspicious_paths` | `../, ..%2f, %2e%2e, /..;/, /.env, /.git, /.aws, /.ssh, /.svn, wp-login.php, wp-admin, xmlrpc.php, phpmyadmin, /vendor/phpunit, /actuator, /solr/, /cgi-bin/, /etc/passwd, /shell, eval(, base64_decode, union+select, union%20select, /config.json, /.well-known/../` | Sous-chaînes cherchées dans le chemin de la requête, en minuscules. Liste courte par principe : chaque entrée peut un jour apparaître dans une URL légitime. |
| `suspicious_agents` | `sqlmap, nikto, nmap scripting engine, masscan, zgrab, dirbuster, gobuster, feroxbuster, wpscan, hydra, havij, acunetix, nessus, openvas, netsparker, arachni, whatweb, xsser, commix` | Sous-chaînes cherchées dans le `User-Agent`, en minuscules. Les clients génériques (`curl`, `python-requests`, `go-http-client`) en sont absents exprès : c'est ce qu'annoncent la supervision et les clients d'API. |
| `suspicious_methods` | `TRACE, TRACK, CONNECT, DEBUG, PROPFIND` | Méthodes HTTP qui n'ont pas à être servies. Ajoutez `PUT` et `DELETE` sur un hôte sans API, retirez `PROPFIND` sur un hôte qui sert du WebDAV. |
| `large_response_bytes` | `10485760` | Taille de réponse, en octets, au-delà de laquelle une réponse est comptée comme grosse. |
| `slow_request_seconds` | `5.0` | Durée, en secondes, au-delà de laquelle une requête est comptée comme lente. Lue seulement si le `log_format` porte `$request_time`. |
| `weak_tls_protocols` | `SSLv2, SSLv3, TLSv1, TLSv1.1` | Noms de protocoles qui ne doivent pas apparaître dans un `ssl_protocols`. |
| `service` | `nginx.service` | Unité systemd dont l'état actif est rapporté, repris dans le label `unit`. |

Chaque option de liste **remplace** la liste intégrée, elle ne s'y ajoute pas : recopiez les entrées à conserver.

## Métriques

| Métrique | Anomalie | Alerte | Ce qu'elle mesure |
|---|---|---|---|
| [`inquisitor_nginx_installed`](inquisitor_nginx_installed.md) | non | aucune | 1 quand au moins un journal ou un fichier de configuration nginx existe. |
| [`inquisitor_nginx_service_active`](inquisitor_nginx_service_active.md) | non | `InquisitorNginxServiceInactive` | 1 quand l'unité nginx est active. |
| [`inquisitor_nginx_log_missing`](inquisitor_nginx_log_missing.md) | **oui** | `InquisitorNginxLogMissing` | Entrées de journal configurées qui ne correspondent à aucun fichier. |
| [`inquisitor_nginx_requests_recent`](inquisitor_nginx_requests_recent.md) | non | aucune | Requêtes servies sur la fenêtre. |
| [`inquisitor_nginx_client_errors_recent`](inquisitor_nginx_client_errors_recent.md) | non | aucune | Réponses 4xx sur la fenêtre. |
| [`inquisitor_nginx_server_errors_recent`](inquisitor_nginx_server_errors_recent.md) | non | `InquisitorNginxServerErrors` | Réponses 5xx sur la fenêtre. |
| [`inquisitor_nginx_not_found_recent`](inquisitor_nginx_not_found_recent.md) | non | `InquisitorNginxNotFoundFlood` | Réponses 404 sur la fenêtre. |
| [`inquisitor_nginx_unauthorized_recent`](inquisitor_nginx_unauthorized_recent.md) | non | aucune | Réponses 401 et 403 sur la fenêtre. |
| [`inquisitor_nginx_suspicious_paths_recent`](inquisitor_nginx_suspicious_paths_recent.md) | non | `InquisitorNginxPathScan` | Requêtes dont le chemin correspond à un motif de balayage ou d'attaque. |
| [`inquisitor_nginx_suspicious_agents_recent`](inquisitor_nginx_suspicious_agents_recent.md) | non | `InquisitorNginxScannerUserAgent` | Requêtes dont le `User-Agent` nomme un outil de balayage. |
| [`inquisitor_nginx_suspicious_methods_recent`](inquisitor_nginx_suspicious_methods_recent.md) | non | `InquisitorNginxSuspiciousMethod` | Requêtes utilisant une méthode HTTP qui ne doit pas être servie. |
| [`inquisitor_nginx_large_responses_recent`](inquisitor_nginx_large_responses_recent.md) | non | `InquisitorNginxLargeResponses` | Réponses plus grosses que `large_response_bytes`. |
| [`inquisitor_nginx_slow_requests_recent`](inquisitor_nginx_slow_requests_recent.md) | non | aucune | Requêtes plus lentes que `slow_request_seconds`. Absente sans `$request_time`. |
| [`inquisitor_nginx_clients_recent`](inquisitor_nginx_clients_recent.md) | non | aucune | Adresses clientes distinctes vues sur la fenêtre. |
| [`inquisitor_nginx_top_client_requests_recent`](inquisitor_nginx_top_client_requests_recent.md) | non | `InquisitorNginxSingleClientDominates` | Requêtes du seul client le plus bruyant, jamais son adresse. |
| [`inquisitor_nginx_parse_failures_recent`](inquisitor_nginx_parse_failures_recent.md) | non | `InquisitorNginxLogFormatUnreadable` | Lignes de journal que le collecteur n'a pas su analyser. |
| [`inquisitor_nginx_window_truncated`](inquisitor_nginx_window_truncated.md) | non | `InquisitorNginxWindowTruncated` | 1 quand la queue lue n'atteint pas le début de la fenêtre. |
| [`inquisitor_nginx_error_entries_recent`](inquisitor_nginx_error_entries_recent.md) | non | aucune | Entrées du journal d'erreurs de niveau `error` ou au-dessus. |
| [`inquisitor_nginx_upstream_failures_recent`](inquisitor_nginx_upstream_failures_recent.md) | non | `InquisitorNginxUpstreamFailures` | Pannes d'upstream rapportées sur la fenêtre. |
| [`inquisitor_nginx_limit_req_recent`](inquisitor_nginx_limit_req_recent.md) | non | `InquisitorNginxRateLimitSaturated` | Requêtes rejetées par `limit_req` sur la fenêtre. |
| [`inquisitor_nginx_limit_conn_recent`](inquisitor_nginx_limit_conn_recent.md) | non | aucune | Connexions rejetées par `limit_conn` sur la fenêtre. |
| [`inquisitor_nginx_tls_errors_recent`](inquisitor_nginx_tls_errors_recent.md) | non | `InquisitorNginxTlsErrors` | Échecs de négociation TLS et erreurs de certificat. |
| [`inquisitor_nginx_worker_crashes_recent`](inquisitor_nginx_worker_crashes_recent.md) | non | `InquisitorNginxWorkerCrash` | Workers morts sur un signal sur la fenêtre. |
| [`inquisitor_nginx_missing_script_recent`](inquisitor_nginx_missing_script_recent.md) | non | aucune | Requêtes pour un fichier ou un index que nginx a refusé de servir. |
| [`inquisitor_nginx_config_files`](inquisitor_nginx_config_files.md) | non | aucune | Fichiers de configuration lus par ce collecteur. |
| [`inquisitor_nginx_config_unreadable`](inquisitor_nginx_config_unreadable.md) | non | aucune | Fichiers de configuration présents mais illisibles. |
| [`inquisitor_nginx_server_tokens_on`](inquisitor_nginx_server_tokens_on.md) | **oui** | `InquisitorNginxVersionExposed` | 1 quand aucune directive ne désactive `server_tokens`. |
| [`inquisitor_nginx_autoindex_directives`](inquisitor_nginx_autoindex_directives.md) | **oui** | `InquisitorNginxDirectoryListing` | Directives `autoindex on` trouvées dans la configuration. |
| [`inquisitor_nginx_access_log_disabled`](inquisitor_nginx_access_log_disabled.md) | **oui** | `InquisitorNginxAccessLoggingDisabled` | Directives `access_log off` trouvées dans la configuration. |
| [`inquisitor_nginx_weak_tls_protocols`](inquisitor_nginx_weak_tls_protocols.md) | **oui** | `InquisitorNginxWeakTlsProtocol` | Protocoles faibles listés dans un `ssl_protocols`. |

## Faux positifs connus

- **Un serveur exposé à Internet n'est jamais à zéro** sur les séries de balayage. Les seuils des règles livrées sont calibrés pour cette réalité ; derrière un VPN, où ce bruit n'existe pas, chaque seuil volumétrique peut être divisé par dix.
- **Une sonde de supervision non déclarée** ressemble trait pour trait à un client unique dominant : elle interroge une URL de santé en boucle et déclenche `InquisitorNginxSingleClientDominates` sur tout journal peu fréquenté. Identifiez l'adresse avant toute autre hypothèse.
- **Un audit de sécurité commandé en interne** déclenche `InquisitorNginxScannerUserAgent` dès la première requête, le seuil étant à zéro. Prévenez l'astreinte avant un test d'intrusion.
- **Derrière un CDN ou un équilibreur de charge sans `set_real_ip_from`**, toutes les requêtes portent l'adresse du proxy : `clients_recent` vaut 1 et le client dominant représente 100 % du trafic, en permanence.
- **Un déploiement qui a effacé la racine documentaire** produit la même forme qu'un balayage de dictionnaire : beaucoup de requêtes, presque toutes en 404. Lisez la liste des chemins avant de conclure.
- **`config_files` qui ne couvre pas tous les vhosts** rend les quatre séries de posture fausses, et dans les deux sens : un `server_tokens off;` non lu fait croire à une exposition, un `autoindex on;` non lu la cache. Comparez `inquisitor_nginx_config_files` au nombre de fichiers que `nginx -T` charge réellement.
- **`access_log off` sur un point de contrôle de santé** est une pratique courante et défendable, que la métrique ne distingue pas d'un vhost entier privé de journal.
- **Un journal plus bavard que `max_read_bytes`** rend tous les comptes du fichier minorants. Tant que `window_truncated` vaut 1 pour ce journal, aucun seuil volumétrique n'est fiable dessus.

## Pour aller plus loin

- [Le guide d'alerting](../../ALERTING.md), et sa méthode de triage « [Trouver l'origine d'un constat](../../ALERTING.md#trouver-lorigine-dun-constat) ».
- [L'index de la documentation](../../README.md).
