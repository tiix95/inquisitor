# Alerting

Comment exploiter les règles Prometheus livrées avec Inquisitor.

Une alerte qui sonne se lit dans la fiche de sa métrique déclenchante, sous `collectors/<collecteur>/<nom de la métrique>.md` : la fiche donne ce que la métrique mesure, ce que signifie un constat et les faux positifs connus. Ce document-ci donne l'installation des règles, l'ordre de triage et la méthode de recherche d'origine. Le point d'entrée de l'ensemble est [l'index de la documentation](README.md).

## Installation

Le paquet installe le fichier de règles dans `/usr/share/inquisitor/alerts/inquisitor.rules.yml`. Copiez-le dans le répertoire de règles de votre Prometheus et rechargez :

```bash
install -m 0644 /usr/share/inquisitor/alerts/inquisitor.rules.yml \
    /etc/prometheus/rules/inquisitor.rules.yml
promtool check rules /etc/prometheus/rules/inquisitor.rules.yml
systemctl reload prometheus
```

Les règles supposent que les métriques sont scrapées via le collecteur textfile de `node_exporter`, donc que le label `instance` identifie l'hôte. Rien d'autre n'est requis : aucune règle ne dépend d'un `job` ou d'un label de parc particulier.

Le collecteur `nginx` a son propre fichier, livré par le paquet `inquisitor-nginx`, à installer de la même façon sur les Prometheus qui scrapent des serveurs web :

```bash
install -m 0644 /usr/share/inquisitor-nginx/alerts/inquisitor-nginx.rules.yml \
    /etc/prometheus/rules/inquisitor-nginx.rules.yml
promtool check rules /etc/prometheus/rules/inquisitor-nginx.rules.yml
systemctl reload prometheus
```

Deux fichiers plutôt qu'un seul parce que le collecteur est lui-même livré à part : un hôte sans `inquisitor-nginx` ne produit jamais ces séries, et des règles qui ne peuvent pas se déclencher ne font qu'allonger la liste à relire. Les groupes s'appellent `inquisitor-nginx-posture` et `inquisitor-nginx-findings`, et la même règle de triage s'applique : la santé de l'agent d'abord.

Un point propre à ce fichier : les gauges `inquisitor_nginx_*_recent` ne sont pas des compteurs. Chacune contient déjà « combien sur `event_window` », recalculé à chaque run en relisant la queue du journal, donc les expressions comparent la gauge à un seuil et n'utilisent jamais `rate()` ni `increase()`. Les seuils livrés sont calibrés pour une fenêtre d'une heure sur un serveur exposé à internet ; derrière un VPN, ils peuvent être divisés par dix.

## Santé avant constats

Un fichier `.prom` est servi par `node_exporter` jusqu'à ce que quelque chose l'écrase. Un agent mort continue donc de publier ses dernières valeurs, rassurantes, indéfiniment : un Inquisitor silencieux et un hôte sain produisent exactement le même tableau de bord.

La seule série qui révèle la panne est la fraîcheur de `inquisitor_collector_last_run_timestamp_seconds`. D'où une règle de péremption **par tier** : le label `tier` est porté par toutes les métriques de santé précisément pour qu'un seuil différent s'applique à chaque cadence. Un collecteur `fast` muet depuis cinq minutes est un incident ; un collecteur `daily` muet depuis cinq minutes est un mardi.

Ordre de triage : vérifier le groupe `inquisitor-health` avant de lire quoi que ce soit du groupe `inquisitor-findings`. Un « zéro anomalie » ne veut rien dire tant que l'agent n'est pas connu vivant.

## Les règles

### Groupe `inquisitor-health`

| Alerte | Sévérité | Condition | `for` | Fiche |
|---|---|---|---|---|
| `InquisitorFastCollectorStale` | critical | Dernier run du tier `fast` > 300 s | — | [`collector_last_run_timestamp_seconds`](collectors/meta/inquisitor_collector_last_run_timestamp_seconds.md) |
| `InquisitorSlowCollectorStale` | warning | Dernier run du tier `slow` > 1800 s | — | [`collector_last_run_timestamp_seconds`](collectors/meta/inquisitor_collector_last_run_timestamp_seconds.md) |
| `InquisitorDailyCollectorStale` | warning | Dernier run du tier `daily` > 172800 s (2 jours) | — | [`collector_last_run_timestamp_seconds`](collectors/meta/inquisitor_collector_last_run_timestamp_seconds.md) |
| `InquisitorCollectorFailing` | warning | `inquisitor_collector_success == 0` | 15m | [`collector_success`](collectors/meta/inquisitor_collector_success.md) |
| `InquisitorNoBaseline` | warning | `inquisitor_baseline_present == 0` | 1h | [`baseline_present`](collectors/meta/inquisitor_baseline_present.md) |
| `InquisitorProcessVisibilityDegraded` | warning | Plus de la moitié des processus ont un lien `exe` illisible | 15m | [`process_exe_unreadable`](collectors/process/inquisitor_process_exe_unreadable.md), [`process_processes_total`](collectors/process/inquisitor_process_processes_total.md) |
| `InquisitorAuditUnreadable` | warning | `inquisitor_logs_audit_unreadable > 0` | 15m | [`logs_audit_unreadable`](collectors/logs/inquisitor_logs_audit_unreadable.md) |

Les trois règles de péremption n'ont pas de clause `for` : leur expression croît mécaniquement avec `time()`, donc elle ne peut pas osciller. Un `for` ne ferait que retarder l'alerte au-delà du seuil qu'elle annonce — un collecteur qui tourne chaque minute et dont le seuil est à 300 s a déjà manqué cinq exécutions.

`InquisitorNoBaseline` n'est pas cosmétique : sans baseline, chaque comparaison reste muette par conception, donc l'hôte n'est surveillé qu'à moitié. `InquisitorProcessVisibilityDegraded` signale presque toujours un agent qui ne tourne pas avec les capacités dont il a besoin, et `InquisitorAuditUnreadable` dit la même chose du sous-système d'audit : `auditctl` répond, mais refuse la lecture d'état faute de `CAP_AUDIT_CONTROL`, et tout le bloc audit du collecteur `logs` disparaît.

### Groupe `inquisitor-findings`

| Alerte | Sévérité | Métrique déclenchante | `for` | Fiche |
|---|---|---|---|---|
| `InquisitorKernelModuleUnexpected` | critical | `inquisitor_kernel_modules_unexpected > 0` | — | [`kernel_modules_unexpected`](collectors/kernel/inquisitor_kernel_modules_unexpected.md) |
| `InquisitorMemfdExecution` | critical | `inquisitor_process_memfd_exec > 0` | — | [`process_memfd_exec`](collectors/process/inquisitor_process_memfd_exec.md) |
| `InquisitorDeletedBinaryRunning` | critical | `inquisitor_process_exe_deleted > 0` | 10m | [`process_exe_deleted`](collectors/process/inquisitor_process_exe_deleted.md) |
| `InquisitorLoaderPreloadSet` | critical | `inquisitor_kernel_preload_entries > 0` | — | [`kernel_preload_entries`](collectors/kernel/inquisitor_kernel_preload_entries.md) |
| `InquisitorNewSuidBinary` | critical | `inquisitor_fim_suid_unexpected > 0` | — | [`fim_suid_unexpected`](collectors/fim/inquisitor_fim_suid_unexpected.md) |
| `InquisitorRootAccountAdded` | critical | `inquisitor_accounts_uid0_extra > 0` | — | [`accounts_uid0_extra`](collectors/accounts/inquisitor_accounts_uid0_extra.md) |
| `InquisitorEmptyPasswordAccount` | critical | `inquisitor_accounts_empty_password_accounts > 0` | — | [`accounts_empty_password_accounts`](collectors/accounts/inquisitor_accounts_empty_password_accounts.md) |
| `InquisitorLogTruncated` | critical | Delta négatif de `inquisitor_logs_file_size_bytes` à `inquisitor_logs_file_inode` constant sur 15 min | — | [`logs_file_size_bytes`](collectors/logs/inquisitor_logs_file_size_bytes.md), [`logs_file_inode`](collectors/logs/inquisitor_logs_file_inode.md) |
| `InquisitorCriticalFileChanged` | warning | `inquisitor_fim_files_mismatch_total > 0` | — | [`fim_files_mismatch_total`](collectors/fim/inquisitor_fim_files_mismatch_total.md) |
| `InquisitorCriticalFileMissing` | warning | `inquisitor_fim_files_missing > 0` | — | [`fim_files_missing`](collectors/fim/inquisitor_fim_files_missing.md) |
| `InquisitorSshKeyAdded` | warning | `inquisitor_accounts_ssh_authorized_keys_unexpected > 0` | — | [`accounts_ssh_authorized_keys_unexpected`](collectors/accounts/inquisitor_accounts_ssh_authorized_keys_unexpected.md) |
| `InquisitorSudoRulesChanged` | warning | `inquisitor_accounts_sudo_nopasswd_rules_changed` ou `inquisitor_accounts_sudoers_unexpected` | — | [`accounts_sudo_nopasswd_rules_changed`](collectors/accounts/inquisitor_accounts_sudo_nopasswd_rules_changed.md), [`accounts_sudoers_unexpected`](collectors/accounts/inquisitor_accounts_sudoers_unexpected.md) |
| `InquisitorUnexpectedListener` | warning | `inquisitor_network_listen_unexpected > 0` | 5m | [`network_listen_unexpected`](collectors/network/inquisitor_network_listen_unexpected.md) |
| `InquisitorFirewallRulesetChanged` | warning | `inquisitor_network_firewall_ruleset_changed > 0` | — | [`network_firewall_ruleset_changed`](collectors/network/inquisitor_network_firewall_ruleset_changed.md) |
| `InquisitorPersistenceChanged` | warning | `units_unexpected`, `cron_unexpected`, `shell_init_changed`, `boot_hooks_changed` ou `user_units_unexpected` de `persistence` | — | [`persistence_units_unexpected`](collectors/persistence/inquisitor_persistence_units_unexpected.md), [`persistence_cron_unexpected`](collectors/persistence/inquisitor_persistence_cron_unexpected.md), [`persistence_shell_init_changed`](collectors/persistence/inquisitor_persistence_shell_init_changed.md), [`persistence_boot_hooks_changed`](collectors/persistence/inquisitor_persistence_boot_hooks_changed.md), [`persistence_user_units_unexpected`](collectors/persistence/inquisitor_persistence_user_units_unexpected.md) |
| `InquisitorPackagedFileModified` | warning | `inquisitor_packages_dpkg_modified_files > 0` | — | [`packages_dpkg_modified_files`](collectors/packages/inquisitor_packages_dpkg_modified_files.md) |
| `InquisitorPrivilegedContainer` | warning | `inquisitor_persistence_containers_privileged > 0` | — | [`persistence_containers_privileged`](collectors/persistence/inquisitor_persistence_containers_privileged.md) |
| `InquisitorAuditDisabled` | warning | `inquisitor_logs_audit_disabled` ou `inquisitor_logs_audit_missing` | — | [`logs_audit_disabled`](collectors/logs/inquisitor_logs_audit_disabled.md), [`logs_audit_missing`](collectors/logs/inquisitor_logs_audit_missing.md) |
| `InquisitorLoggingServiceInactive` | warning | `inquisitor_logs_logging_services_inactive > 0` | 10m | [`logs_logging_services_inactive`](collectors/logs/inquisitor_logs_logging_services_inactive.md) |
| `InquisitorKernelOops` | warning | `inquisitor_logs_kernel_oops_recent > 0` | — | [`logs_kernel_oops_recent`](collectors/logs/inquisitor_logs_kernel_oops_recent.md) |
| `InquisitorSecurityHardeningDrift` | warning | `sysctl_unexpected`, `lsm_missing` ou `taint_dangerous` de `kernel` | 30m | [`kernel_sysctl_unexpected`](collectors/kernel/inquisitor_kernel_sysctl_unexpected.md), [`kernel_lsm_missing`](collectors/kernel/inquisitor_kernel_lsm_missing.md), [`kernel_taint_dangerous`](collectors/kernel/inquisitor_kernel_taint_dangerous.md) |
| `InquisitorFail2banJailDisappeared` | warning | `inquisitor_fail2ban_jails_missing > 0` | — | [`fail2ban_jails_missing`](collectors/fail2ban/inquisitor_fail2ban_jails_missing.md) |
| `InquisitorFail2banDown` | warning | `inquisitor_fail2ban_service_inactive > 0` ou `inquisitor_fail2ban_server_dead > 0` | 10m | [`fail2ban_service_inactive`](collectors/fail2ban/inquisitor_fail2ban_service_inactive.md), [`fail2ban_server_dead`](collectors/fail2ban/inquisitor_fail2ban_server_dead.md) |
| `InquisitorFail2banDatabaseUnreadable` | warning | `inquisitor_fail2ban_database_unreadable > 0` | 15m | [`fail2ban_database_unreadable`](collectors/fail2ban/inquisitor_fail2ban_database_unreadable.md) |
| `InquisitorFail2banDatabaseGone` | warning | `inquisitor_fail2ban_database_present == 0` | 15m | [`fail2ban_database_present`](collectors/fail2ban/inquisitor_fail2ban_database_present.md) |
| `InquisitorBruteForce` | info | `inquisitor_accounts_auth_failures_recent > 100` | — | [`accounts_auth_failures_recent`](collectors/accounts/inquisitor_accounts_auth_failures_recent.md) |
| `InquisitorFail2banBanSurge` | info | `inquisitor_fail2ban_jail_bans_recent > 20` | — | [`fail2ban_jail_bans_recent`](collectors/fail2ban/inquisitor_fail2ban_jail_bans_recent.md) |
| `InquisitorAnomalyReported` | info | `inquisitor_collector_anomalies > 0` | 30m | [`collector_anomalies`](collectors/meta/inquisitor_collector_anomalies.md) |

Les `for` ne sont pas arbitraires. `InquisitorDeletedBinaryRunning` attend dix minutes parce qu'un processus tournant sur un binaire supprimé est attendu brièvement après une mise à jour de paquet ; au-delà, c'est un binaire qui s'est effacé lui-même. `InquisitorSecurityHardeningDrift` attend trente minutes pour ne pas déclencher pendant une application de configuration. `InquisitorFail2banDown` attend dix minutes pour absorber un redémarrage ordinaire du service, `InquisitorFail2banDatabaseGone` quinze pour laisser une mise à jour de paquet recréer le fichier, et `InquisitorFail2banDatabaseUnreadable` quinze pour absorber un verrou tenu pendant une rafale de bannissements.

### Les cinq règles fail2ban, et les trois qui ne se devinent pas

`InquisitorFail2banJailDisappeared` **existe parce que `inquisitor_fail2ban_jails_missing` ne porte pas de drapeau d'anomalie**, le helper de comparaison ne marquant que la direction `unexpected`. Le filet de sécurité `InquisitorAnomalyReported` ne l'attraperait donc pas, et désactiver la jail qui surveille un service est précisément l'étape qui précède sa force brute. C'est la seule règle du fichier dont c'est la raison d'être : partout ailleurs, une règle dédiée ne fait qu'affiner la sévérité d'un constat que le filet voit déjà.

`InquisitorFail2banDatabaseUnreadable` couvre la **cécité de l'agent** : le fichier est là et ne s'ouvre pas, ou fail2ban a changé le schéma de sa base à une montée de version. Toutes les séries de jails cessent alors d'être émises, ce qui ressemble en tout point à un hôte qui n'a jamais fait tourner fail2ban — d'où une règle dédiée plutôt qu'une série absente que personne ne regarde. Le journal du tier `slow` nomme la raison exacte, tables manquantes comprises. Ne la confondez pas avec `InquisitorFail2banDatabaseGone`, qui est le cas inverse, un fichier effacé.

`InquisitorFail2banBanSurge` se lit sur `inquisitor_fail2ban_jail_bans_recent`, une **gauge sur fenêtre**, et son expression n'a donc pas d'`increase()`. La fenêtre est calculée par l'agent, de largeur `ban_window`, parce que l'historique des bannissements est purgé par le `dbpurgeage` de fail2ban : un total lu dans la base décroîtrait à chaque purge et Prometheus lirait cette décroissance comme une remise à zéro de compteur. La règle est en `info`, fail2ban qui bannit faisant son travail ; le signal est la forme du pic, plusieurs jails et plusieurs réseaux source à la fois.

Ce qu'**aucune** règle ne couvre : un serveur vivant qui ne répond plus. L'état vient de la base de bannissements et de systemd, jamais de la socket de contrôle, pour ne pas accorder `CAP_DAC_OVERRIDE` à l'agent — la [fiche du collecteur](collectors/fail2ban/README.md) détaille ce choix. Le faisceau à lire à la main est un `inquisitor_fail2ban_database_age_seconds` élevé sur un hôte exposé, avec `inquisitor_fail2ban_jail_bans_recent` à zéro et `inquisitor_fail2ban_server_running` à 1.

### Groupes `inquisitor-nginx-posture` et `inquisitor-nginx-findings`

Fichier séparé, `inquisitor-nginx.rules.yml`, livré par le paquet `inquisitor-nginx`. Le premier groupe porte sur ce que l'agent peut encore voir et sur la façon dont le serveur est réglé, le second sur ce que les clients lui ont fait.

| Alerte | Sévérité | Métrique déclenchante | `for` | Fiche |
|---|---|---|---|---|
| `InquisitorNginxLogMissing` | critical | `inquisitor_nginx_log_missing > 0` | 15m | [`nginx_log_missing`](collectors/nginx/inquisitor_nginx_log_missing.md) |
| `InquisitorNginxWorkerCrash` | critical | `inquisitor_nginx_worker_crashes_recent > 0` | — | [`nginx_worker_crashes_recent`](collectors/nginx/inquisitor_nginx_worker_crashes_recent.md) |
| `InquisitorNginxAccessLoggingDisabled` | warning | `inquisitor_nginx_access_log_disabled > 0` | 1h | [`nginx_access_log_disabled`](collectors/nginx/inquisitor_nginx_access_log_disabled.md) |
| `InquisitorNginxServiceInactive` | warning | `inquisitor_nginx_service_active == 0` avec `inquisitor_nginx_installed == 1` | 10m | [`nginx_service_active`](collectors/nginx/inquisitor_nginx_service_active.md) |
| `InquisitorNginxDirectoryListing` | warning | `inquisitor_nginx_autoindex_directives > 0` | 1h | [`nginx_autoindex_directives`](collectors/nginx/inquisitor_nginx_autoindex_directives.md) |
| `InquisitorNginxWeakTlsProtocol` | warning | `inquisitor_nginx_weak_tls_protocols > 0` | 1h | [`nginx_weak_tls_protocols`](collectors/nginx/inquisitor_nginx_weak_tls_protocols.md) |
| `InquisitorNginxLogFormatUnreadable` | warning | Plus d'un cinquième des lignes en `inquisitor_nginx_parse_failures_recent` | 30m | [`nginx_parse_failures_recent`](collectors/nginx/inquisitor_nginx_parse_failures_recent.md) |
| `InquisitorNginxScannerUserAgent` | warning | `inquisitor_nginx_suspicious_agents_recent > 0` | 5m | [`nginx_suspicious_agents_recent`](collectors/nginx/inquisitor_nginx_suspicious_agents_recent.md) |
| `InquisitorNginxSuspiciousMethod` | warning | `inquisitor_nginx_suspicious_methods_recent > 0` | 5m | [`nginx_suspicious_methods_recent`](collectors/nginx/inquisitor_nginx_suspicious_methods_recent.md) |
| `InquisitorNginxPathScan` | warning | `inquisitor_nginx_suspicious_paths_recent > 50` | 10m | [`nginx_suspicious_paths_recent`](collectors/nginx/inquisitor_nginx_suspicious_paths_recent.md) |
| `InquisitorNginxNotFoundFlood` | warning | `not_found_recent / requests_recent > 0.5` au-delà de 100 requêtes | 15m | [`nginx_not_found_recent`](collectors/nginx/inquisitor_nginx_not_found_recent.md) |
| `InquisitorNginxServerErrors` | warning | `inquisitor_nginx_server_errors_recent > 25` | 15m | [`nginx_server_errors_recent`](collectors/nginx/inquisitor_nginx_server_errors_recent.md) |
| `InquisitorNginxUpstreamFailures` | warning | `inquisitor_nginx_upstream_failures_recent > 10` | 15m | [`nginx_upstream_failures_recent`](collectors/nginx/inquisitor_nginx_upstream_failures_recent.md) |
| `InquisitorNginxVersionExposed` | info | `inquisitor_nginx_server_tokens_on > 0` | 6h | [`nginx_server_tokens_on`](collectors/nginx/inquisitor_nginx_server_tokens_on.md) |
| `InquisitorNginxWindowTruncated` | info | `inquisitor_nginx_window_truncated > 0` | 30m | [`nginx_window_truncated`](collectors/nginx/inquisitor_nginx_window_truncated.md) |
| `InquisitorNginxSingleClientDominates` | info | `top_client_requests_recent / requests_recent > 0.8` au-delà de 200 requêtes | 15m | [`nginx_top_client_requests_recent`](collectors/nginx/inquisitor_nginx_top_client_requests_recent.md) |
| `InquisitorNginxLargeResponses` | info | `inquisitor_nginx_large_responses_recent > 10` | 15m | [`nginx_large_responses_recent`](collectors/nginx/inquisitor_nginx_large_responses_recent.md) |
| `InquisitorNginxTlsErrors` | info | `inquisitor_nginx_tls_errors_recent > 50` | 15m | [`nginx_tls_errors_recent`](collectors/nginx/inquisitor_nginx_tls_errors_recent.md) |
| `InquisitorNginxRateLimitSaturated` | info | `inquisitor_nginx_limit_req_recent > 100` | 15m | [`nginx_limit_req_recent`](collectors/nginx/inquisitor_nginx_limit_req_recent.md) |

Ces règles ont une raison d'être particulière : **le filet `InquisitorAnomalyReported` ne les couvre pas**. Les constats volumétriques du collecteur `nginx` ne portent délibérément pas le drapeau d'anomalie, un serveur exposé voyant du scan en permanence, donc sans ce fichier de règles un scan en cours ne déclenche strictement rien. C'est l'inverse du reste de l'agent, où une règle dédiée ne fait qu'affiner la sévérité d'un constat déjà vu par le filet. Les cinq constats bornés — journal disparu, version annoncée, listing ouvert, `access_log off`, protocole faible — restent eux dans le filet.

Les seuils sont calibrés pour un serveur exposé à internet et une fenêtre d'une heure. Derrière un VPN, où le bruit de fond n'existe pas, divisez-les par dix. Et si `event_window` change, c'est la valeur du label `window` qui change : les seuils ne veulent alors plus dire la même chose.

Deux règles ne parlent pas de l'hôte mais de l'agent, comme `InquisitorFail2banDatabaseUnreadable` ailleurs dans ce fichier. `InquisitorNginxLogFormatUnreadable` dit que le `log_format` du serveur n'est ni `combined` ni du JSON : les comptes sont alors faux et un serveur très sollicité ressemble à un serveur que personne ne visite. `InquisitorNginxWindowTruncated` dit que la queue lue n'a pas atteint le début de la fenêtre : les comptes sont un minorant, et un seuil franchi pour de bon peut rester sous la barre.

## Trouver l'origine d'un constat

Une alerte traverse une chaîne fixe : un collecteur écrit un fichier `.prom`, `node_exporter` le sert, Prometheus le scrape, la règle se déclenche. Le triage consiste à remonter cette chaîne à l'envers, maillon par maillon, jusqu'à l'endroit où le fait brut est lisible. Ne sautez pas d'étape : chacune élimine une cause.

### 1. Dans Prometheus : quoi, où, depuis quand

Commencez par savoir quelles instances sont concernées et depuis combien de temps l'alerte est en vol :

```promql
ALERTS{alertname="InquisitorUnexpectedListener"}
ALERTS_FOR_STATE{alertname="InquisitorUnexpectedListener"}
```

La métrique déclenchante de chaque règle figure dans les tableaux de la section « Les règles », et la colonne « Fiche » de ces tableaux mène directement à sa fiche. Interrogez-la directement : les labels `instance`, `collector` et `tier` sont portés par toutes les métriques de l'agent, les labels propres à une métrique sont listés dans l'en-tête de sa fiche. Les conventions de nommage et les règles de cardinalité sont dans [l'index](README.md).

Une série absente et une série à zéro ne se diagnostiquent pas de la même façon. `absent()` fait la différence entre « l'hôte n'envoie plus rien » et « l'hôte envoie zéro anomalie » :

```promql
absent(inquisitor_collector_success{instance="host:9100", collector="network"})
```

Si c'est la règle elle-même qui semble fausse, revalidez le fichier avant d'aller plus loin :

```bash
promtool check rules /etc/prometheus/rules/inquisitor.rules.yml
```

### 2. Sur l'hôte : le fichier `.prom`

L'agent écrit un fichier par collecteur dans le répertoire textfile, `/var/lib/prometheus/node-exporter` par défaut (option `textfile_dir` de la section `[main]`) : `inquisitor_<collecteur>.prom`, plus `inquisitor_meta.prom` pour les métriques du runner.

La fraîcheur du fichier est le premier signal, avant même son contenu. Un `.prom` vieux de plusieurs heures sur un tier `fast` dit que l'agent ne tourne plus, pas que l'hôte va bien.

```bash
ls -l /var/lib/prometheus/node-exporter/
grep inquisitor_network_listen_unexpected \
    /var/lib/prometheus/node-exporter/inquisitor_network.prom
```

### 3. Le journal du tier : c'est là qu'est le détail

Les métriques sont des compteurs agrégés. Elles ne portent jamais de label contenant un chemin, un port ou un nom de module : c'est un choix de cardinalité, assumé. Le détail — quels fichiers ont changé, quels ports écoutent, quels modules sont apparus — n'existe que dans le journal, en clair, limité à 20 entrées nommées par constat.

**Une alerte se lit donc toujours en deux temps : la métrique donne le compte et l'hôte, le journal donne les noms.** Reste à savoir quel journal lire, ce que décide la répartition des collecteurs par tier :

| Tier | Unité | Déclenchement | Collecteurs |
|---|---|---|---|
| fast | `inquisitor@fast.service` | `inquisitor-fast.timer`, toutes les minutes | kernel, network, process |
| slow | `inquisitor@slow.service` | `inquisitor-slow.timer`, toutes les 5 minutes | accounts, fail2ban, logs, persistence |
| daily | `inquisitor@daily.service` | `inquisitor-daily.timer`, `OnCalendar=daily`, `Persistent=true` | fim, packages |

```bash
systemctl list-timers 'inquisitor-*'
systemctl status inquisitor@fast.service
journalctl -u inquisitor@slow.service --since -1h
```

Les constats sont journalisés au niveau `warning` : ils sont donc toujours présents. Les lignes informationnelles, elles, demandent `--verbose`, que le wrapper `/usr/libexec/inquisitor/inquisitor-run` ne passe pas volontairement.

Pour voir si le constat se reproduit maintenant, rejouez le collecteur à la main. `show` n'écrit aucun fichier `.prom` et ne touche pas à la baseline ; `list` rappelle les collecteurs disponibles et leur tier :

```bash
inquisitor list
inquisitor --verbose show --collector network
```

Le code de retour est non nul si un collecteur a échoué.

### 4. Comparer à la baseline

Un constat de type « unexpected » est toujours la différence entre l'état courant et une baseline : un fichier JSON par collecteur dans `/var/lib/inquisitor/baseline/`, répertoire en mode 0700 (`StateDirectory` de l'unité). Lire ce fichier, c'est lire ce que l'hôte considère comme normal.

```bash
ls -l /var/lib/inquisitor/baseline/
python3 -m json.tool /var/lib/inquisitor/baseline/network.json
```

La date de modification du fichier est la date de capture, donc l'origine de `inquisitor_baseline_age_seconds`. Tant qu'aucune baseline n'est capturée, les comparaisons restent muettes par conception — c'est tout le sens d'`InquisitorNoBaseline`.

### 5. Confirmer avec l'outil d'origine

Dernier maillon : refaire exactement la lecture qu'a faite l'agent, pour confirmer le constat sans lui faire confiance.

| Constat ou alerte | Collecteur (tier) | Ce que l'agent a lu |
|---|---|---|
| Module noyau inattendu, `ld.so.preload`, dérive sysctl ou LSM | kernel (fast) | `/proc/modules`, `/etc/ld.so.preload`, `/proc/sys` pour les sysctl, `/sys/kernel/security/lsm`, `/sys/kernel/security/lockdown`, `/sys/kernel/security/apparmor/profiles`, `/sys/fs/selinux/enforce` |
| Binaire supprimé ou `memfd:` en cours d'exécution | process (fast) | `/proc/<pid>/exe` ; un `ls -l /proc/<pid>/exe` montre le ` (deleted)` ou le `memfd:` qui a déclenché l'alerte |
| Port en écoute inattendu, empreinte de ruleset modifiée | network (fast) | `ss -H -lntup` pour les sockets en écoute, `nft -j list ruleset` pour l'empreinte, `/proc/net/tcp`, `/proc/net/tcp6`, `/proc/net/udp`, `/proc/net/udp6` pour les connexions établies, `/proc/net/route`, `/proc/net/arp`, `/sys/class/net` |
| Compte UID 0, mot de passe vide, clé SSH, règle sudo, échecs d'authentification | accounts (slow) | `/etc/passwd`, `/etc/group`, `/etc/shadow`, les `~/.ssh/authorized_keys`, les règles sudo, et `journalctl --since=-<fenetre> --no-pager -o cat` |
| Audit désactivé, oops noyau, log tronqué | logs (slow) | `auditctl -s`, `auditctl -l`, `systemctl is-active auditd`, `journalctl -k --since=-<fenetre>`, `journalctl --disk-usage`, `journalctl --list-boots`, tailles et inodes des fichiers de `/var/log` |
| Unité, tâche cron, hook de boot, conteneur privilégié | persistence (slow) | les unités systemd via `systemctl`, `systemctl list-timers --all`, cron, `/var/spool/cron/atjobs`, les fichiers d'init de shell, les hooks de boot, `/var/lib/systemd/linger`, et `podman` |
| Jail désactivée, serveur mort, base de bannissements effacée | fail2ban (slow) | `systemctl is-active fail2ban`, le fichier pid du serveur avec `/proc/<pid>/comm`, et la base de bannissements sqlite ouverte en lecture seule |
| Fichier critique modifié ou absent, nouveau setuid | fim (daily) | hachage SHA-256 des fichiers surveillés, inventaire setuid/setgid, `lsattr -d`, et `dpkg -S` pour rattacher un chemin à un paquet |
| Fichier de paquet modifié, mises à jour en attente | packages (daily) | `dpkg -V`, `dpkg-query -W -f '${Package}\n'`, `apt-get -s -q upgrade` |

Ce que signifie le constat et les faux positifs déjà connus sont dans la fiche de la métrique déclenchante, sous `collectors/<collecteur>/`. Les options, les outils lus et les limites du collecteur sont dans son `README.md`, dans le même répertoire. Une fois l'origine identifiée et le constat jugé légitime, l'action est décrite dans « Calmer un faux positif », juste après.

### Quand le problème vient de l'agent, pas de l'hôte

Les alertes du groupe `inquisitor-health` ne disent rien de la sécurité de l'hôte : elles disent que la mesure est perdue. Les pistes, dans cet ordre :

1. Un timer désactivé ou en échec (`systemctl list-timers 'inquisitor-*'`, puis `systemctl status` sur le service du tier).
2. Un collecteur désactivé en configuration. L'agent supprime alors son `.prom`, donc la série disparaît au lieu de passer à zéro. La configuration lue est `/etc/inquisitor/inquisitor.conf`, puis les fragments `/etc/inquisitor/conf.d/*.conf` dans l'ordre alphabétique ; `inquisitor --config PATH` permet d'en tester un autre sans toucher à l'installation.
3. Un répertoire textfile différent de celui que scrute `node_exporter` : comparez l'option `textfile_dir` avec le `--collector.textfile.directory` de `node_exporter`.
4. Un run qui dépasse le `TimeoutStartSec=1800` de l'unité.
5. Une dégradation de visibilité : un outil absent se lit dans les métriques `*_tool_unavailable`, une source présente que l'agent n'arrive pas à lire dans `inquisitor_fail2ban_database_unreadable` et `inquisitor_logs_audit_unreadable`. La requête d'inventaire complète est dans « Requêtes PromQL utiles ».

`InquisitorProcessVisibilityDegraded` et `InquisitorAuditUnreadable` sont les deux cas particuliers : l'agent tourne sans les capacités dont il a besoin. L'unité accorde `CAP_DAC_READ_SEARCH`, `CAP_SYS_PTRACE`, `CAP_NET_ADMIN`, `CAP_AUDIT_CONTROL` et `CAP_SYSLOG` ; la première alerte met en cause `CAP_SYS_PTRACE`, la seconde `CAP_AUDIT_CONTROL`. Vérifiez ce que l'unité installée accorde réellement, sur le tier concerné :

```bash
systemctl show inquisitor@fast.service -p CapabilityBoundingSet
systemctl show inquisitor@slow.service -p CapabilityBoundingSet
```

## Calmer un faux positif

Dans la grande majorité des cas, **ajustez l'option du collecteur, pas le seuil de la règle**. Les règles sont écrites sur `> 0` parce que la question « est-ce normal ici ? » appartient à la configuration de l'hôte, pas au moteur d'alerting. Monter un seuil à 3 rend l'alerte muette pour les trois premiers événements, alors que déclarer l'exception rend l'alerte exacte.

L'option à régler dépend de la métrique, pas de l'alerte. Reprenez la colonne « Fiche » du tableau de la règle : chaque fiche porte une section « Faux positif » qui nomme l'option, la valeur à y mettre et le cas où recapturer la baseline est la bonne réponse. Le `README.md` du collecteur, dans le même répertoire, liste toutes ses options et leurs valeurs par défaut.

`InquisitorBruteForce` et `InquisitorFail2banJailDeaf` sont les deux seuls cas où le seuil de la règle est la bonne poignée : 100 échecs par fenêtre est du bruit de fond sur un hôte exposé, et le couple « 50 échecs sur un jour » de `JailDeaf` dépend entièrement du trafic de l'hôte. Ajustez-les, ou alignez `auth_window`.

Accepter un changement légitime revient toujours à la même action : revoir le constat, puis relancer `inquisitor baseline` (éventuellement avec `--collector <nom>`). Tant que ce n'est pas fait, l'écart reste signalé, ce qui est l'intérêt du dispositif.

Attention aux métriques portant un label `window` (`auth_*_recent` de `accounts`, `*_recent` de `logs`) : changer `auth_window` ou `event_window` change la valeur du label. Une requête qui filtre sur `window="1h"` cesse silencieusement de renvoyer des séries. Gardez ces valeurs alignées sur tout le parc.

## Requêtes PromQL utiles

Anomalies par hôte, toutes catégories confondues :

```promql
sum by (instance) (inquisitor_collector_anomalies)
```

Anomalies par hôte et par collecteur, pour savoir où regarder :

```promql
sum by (instance, collector) (inquisitor_collector_anomalies) > 0
```

Collecteurs en échec :

```promql
inquisitor_collector_success == 0
```

Fraîcheur de la collecte, par tier :

```promql
time() - inquisitor_collector_last_run_timestamp_seconds
```

Âge des baselines, en jours, pour repérer celles qui n'ont jamais été revues :

```promql
max by (instance, collector) (inquisitor_baseline_age_seconds) / 86400
```

Hôtes sans aucune baseline :

```promql
count by (instance) (inquisitor_baseline_present == 0)
```

Collecteurs dégradés, c'est-à-dire ceux dont un outil manque :

```promql
sum by (instance, collector, tool) ({__name__=~"inquisitor_.+_tool_unavailable"}) > 0
```

Cette requête ne couvre qu'une partie des angles morts de l'agent. Trois collecteurs signalent une dégradation sous un autre nom (`inquisitor_fim_lsattr_unavailable`, `inquisitor_packages_dpkg_verify_unavailable`, `inquisitor_packages_updates_unavailable`), et une source présente que l'agent n'arrive pas à lire est une perte de visibilité tout aussi réelle qu'un outil absent (`inquisitor_fail2ban_database_unreadable`, `inquisitor_logs_audit_unreadable`). Pour l'inventaire complet :

```promql
sum by (instance, collector, tool) (
  {__name__=~"inquisitor_.+_(.*unavailable|database_unreadable|audit_unreadable)"}
) > 0
```

Versions déployées sur le parc :

```promql
count by (version) (inquisitor_build_info)
```

Durée de collecte la plus élevée par hôte, pour repérer un `daily` qui dérive :

```promql
max by (instance, collector) (inquisitor_collector_duration_seconds)
```

## Le filet de sécurité

`InquisitorAnomalyReported`, sur `inquisitor_collector_anomalies > 0`, est volontairement maintenue en sévérité `info`. Son rôle n'est pas d'alerter mais de garantir qu'aucun constat n'est silencieux : toute métrique portant le drapeau d'anomalie, drapeau expliqué dans [l'index](README.md), est sommée dans cette série, y compris celle d'un collecteur ajouté plus tard pour lequel personne n'a encore écrit de règle dédiée.

Deux conséquences pratiques :

- ne lui donnez pas une sévérité plus élevée : elle doublerait chaque règle spécifique, qui porte déjà la bonne sévérité et le bon délai ;
- ne la supprimez pas non plus : c'est elle qui transforme « nous n'avons pas de règle pour ça » en « nous avons une ligne info à trier ».

Quand elle se déclenche sans qu'aucune règle spécifique ne l'accompagne, le détail est dans les métriques individuelles du collecteur nommé par le label `collector`, et dans le journal de son tier :

```bash
journalctl -u inquisitor@slow.service --since -1h
```

Les constats sont journalisés au niveau `warning` et atteignent donc toujours le journal ; les lignes informationnelles demandent `inquisitor --verbose run`.

Pour savoir ce qu'un constat signifie, c'est-à-dire ce que le collecteur a lu et pourquoi il le juge anormal, ouvrez le `README.md` du collecteur nommé par le label `collector`, sous `collectors/<collecteur>/README.md`, puis la fiche de la métrique en cause dans le même répertoire.
