# Alerting

Comment exploiter les règles Prometheus livrées avec Inquisitor.

## Installation

Le paquet installe le fichier de règles dans `/usr/share/inquisitor/alerts/inquisitor.rules.yml`. Copiez-le dans le répertoire de règles de votre Prometheus et rechargez :

```bash
install -m 0644 /usr/share/inquisitor/alerts/inquisitor.rules.yml \
    /etc/prometheus/rules/inquisitor.rules.yml
promtool check rules /etc/prometheus/rules/inquisitor.rules.yml
systemctl reload prometheus
```

Les règles supposent que les métriques sont scrapées via le collecteur textfile de `node_exporter`, donc que le label `instance` identifie l'hôte. Rien d'autre n'est requis : aucune règle ne dépend d'un `job` ou d'un label de parc particulier.

## Santé avant constats

Un fichier `.prom` est servi par `node_exporter` jusqu'à ce que quelque chose l'écrase. Un agent mort continue donc de publier ses dernières valeurs, rassurantes, indéfiniment : un Inquisitor silencieux et un hôte sain produisent exactement le même tableau de bord.

La seule série qui révèle la panne est la fraîcheur de `inquisitor_collector_last_run_timestamp_seconds`. D'où une règle de péremption **par tier** : le label `tier` est porté par toutes les métriques de santé précisément pour qu'un seuil différent s'applique à chaque cadence. Un collecteur `fast` muet depuis cinq minutes est un incident ; un collecteur `daily` muet depuis cinq minutes est un mardi.

Ordre de triage : vérifier le groupe `inquisitor-health` avant de lire quoi que ce soit du groupe `inquisitor-findings`. Un « zéro anomalie » ne veut rien dire tant que l'agent n'est pas connu vivant.

## Les règles

### Groupe `inquisitor-health`

| Alerte | Sévérité | Condition | `for` |
|---|---|---|---|
| `InquisitorFastCollectorStale` | critical | Dernier run du tier `fast` > 300 s | — |
| `InquisitorSlowCollectorStale` | warning | Dernier run du tier `slow` > 1800 s | — |
| `InquisitorDailyCollectorStale` | warning | Dernier run du tier `daily` > 172800 s (2 jours) | — |
| `InquisitorCollectorFailing` | warning | `inquisitor_collector_success == 0` | 15m |
| `InquisitorNoBaseline` | warning | `inquisitor_baseline_present == 0` | 1h |
| `InquisitorProcessVisibilityDegraded` | warning | Plus de la moitié des processus ont un lien `exe` illisible | 15m |

Les trois règles de péremption n'ont pas de clause `for` : leur expression croît mécaniquement avec `time()`, donc elle ne peut pas osciller. Un `for` ne ferait que retarder l'alerte au-delà du seuil qu'elle annonce — un collecteur qui tourne chaque minute et dont le seuil est à 300 s a déjà manqué cinq exécutions.

`InquisitorNoBaseline` n'est pas cosmétique : sans baseline, chaque comparaison reste muette par conception, donc l'hôte n'est surveillé qu'à moitié. `InquisitorProcessVisibilityDegraded` signale presque toujours un agent qui ne tourne pas avec les capacités dont il a besoin.

### Groupe `inquisitor-findings`

| Alerte | Sévérité | Métrique déclenchante | `for` |
|---|---|---|---|
| `InquisitorKernelModuleUnexpected` | critical | `inquisitor_kernel_modules_unexpected > 0` | — |
| `InquisitorMemfdExecution` | critical | `inquisitor_process_memfd_exec > 0` | — |
| `InquisitorDeletedBinaryRunning` | critical | `inquisitor_process_exe_deleted > 0` | 10m |
| `InquisitorLoaderPreloadSet` | critical | `inquisitor_kernel_preload_entries > 0` | — |
| `InquisitorNewSuidBinary` | critical | `inquisitor_fim_suid_unexpected > 0` | — |
| `InquisitorRootAccountAdded` | critical | `inquisitor_accounts_uid0_extra > 0` | — |
| `InquisitorEmptyPasswordAccount` | critical | `inquisitor_accounts_empty_password_accounts > 0` | — |
| `InquisitorLogTruncated` | critical | Delta négatif de `inquisitor_logs_file_size_bytes` à `inquisitor_logs_file_inode` constant sur 15 min | — |
| `InquisitorCriticalFileChanged` | warning | `inquisitor_fim_files_mismatch_total > 0` | — |
| `InquisitorCriticalFileMissing` | warning | `inquisitor_fim_files_missing > 0` | — |
| `InquisitorSshKeyAdded` | warning | `inquisitor_accounts_ssh_authorized_keys_unexpected > 0` | — |
| `InquisitorSudoRulesChanged` | warning | `inquisitor_accounts_sudo_nopasswd_rules_changed` ou `inquisitor_accounts_sudoers_unexpected` | — |
| `InquisitorUnexpectedListener` | warning | `inquisitor_network_listen_unexpected > 0` | 5m |
| `InquisitorFirewallRulesetChanged` | warning | `inquisitor_network_firewall_ruleset_changed > 0` | — |
| `InquisitorPersistenceChanged` | warning | `units_unexpected`, `cron_unexpected`, `shell_init_changed`, `boot_hooks_changed` ou `user_units_unexpected` de `persistence` | — |
| `InquisitorPackagedFileModified` | warning | `inquisitor_packages_dpkg_modified_files > 0` | — |
| `InquisitorPrivilegedContainer` | warning | `inquisitor_persistence_containers_privileged > 0` | — |
| `InquisitorAuditDisabled` | warning | `inquisitor_logs_audit_disabled` ou `inquisitor_logs_audit_missing` | — |
| `InquisitorLoggingServiceInactive` | warning | `inquisitor_logs_logging_services_inactive > 0` | 10m |
| `InquisitorKernelOops` | warning | `inquisitor_logs_kernel_oops_recent > 0` | — |
| `InquisitorSecurityHardeningDrift` | warning | `sysctl_unexpected`, `lsm_missing` ou `taint_dangerous` de `kernel` | 30m |
| `InquisitorFail2banJailDisappeared` | warning | `inquisitor_fail2ban_jails_missing > 0` | — |
| `InquisitorFail2banQueryRefused` | warning | `inquisitor_fail2ban_query_refused > 0` | 15m |
| `InquisitorFail2banDown` | warning | `inquisitor_fail2ban_service_inactive > 0` ou `inquisitor_fail2ban_server_unresponsive > 0` | 10m |
| `InquisitorFail2banJailDeaf` | warning | `increase(inquisitor_fail2ban_jail_failed_total[1d]) > 50` et `increase(inquisitor_fail2ban_jail_banned_total[1d]) == 0` | — |
| `InquisitorFail2banJailWatchesNothing` | warning | `inquisitor_fail2ban_jail_file_list_missing > 0` | — |
| `InquisitorFail2banConfigChanged` | warning | `inquisitor_fail2ban_config_changed > 0` | — |
| `InquisitorFail2banDatabaseGone` | warning | `inquisitor_fail2ban_database_present == 0` | 15m |
| `InquisitorBruteForce` | info | `inquisitor_accounts_auth_failures_recent > 100` | — |
| `InquisitorFail2banBanSurge` | info | `increase(inquisitor_fail2ban_jail_banned_total[10m]) > 20` | — |
| `InquisitorAnomalyReported` | info | `inquisitor_collector_anomalies > 0` | 30m |

Les `for` ne sont pas arbitraires. `InquisitorDeletedBinaryRunning` attend dix minutes parce qu'un processus tournant sur un binaire supprimé est attendu brièvement après une mise à jour de paquet ; au-delà, c'est un binaire qui s'est effacé lui-même. `InquisitorSecurityHardeningDrift` attend trente minutes pour ne pas déclencher pendant une application de configuration. `InquisitorFail2banDown` attend dix minutes pour absorber un redémarrage ordinaire du service, et `InquisitorFail2banDatabaseGone` quinze pour laisser une mise à jour de paquet recréer le fichier.

### Les trois règles fail2ban qui demandent une explication

Les huit règles `fail2ban` suivent la logique du reste du fichier, à trois exceptions près qui ne se devinent pas.

`InquisitorFail2banJailDisappeared` **existe parce que `inquisitor_fail2ban_jails_missing` ne porte pas de drapeau d'anomalie**, le helper de comparaison ne marquant que la direction `unexpected`. Le filet de sécurité `InquisitorAnomalyReported` ne l'attraperait donc pas, et désactiver la jail qui surveille un service est précisément l'étape qui précède sa force brute. C'est la seule règle du fichier dont c'est la raison d'être : partout ailleurs, une règle dédiée ne fait qu'affiner la sévérité d'un constat que le filet voit déjà.

`InquisitorFail2banJailDeaf` est la règle qui détecte la **panne silencieuse** : le format d'un log change après une mise à jour, le filtre ne matche plus, fail2ban tourne et ne bannit plus personne. Aucune anomalie ne peut la signaler, puisque les deux séries concernées sont des counters et qu'un counter ne porte jamais le drapeau. Elle est écrite comme « le filtre matche mais l'action ne part pas » — un `increase()` non nul sur `jail_failed_total` face à un `increase()` nul sur `jail_banned_total` — et non comme « aucun bannissement », qui est l'état normal d'un hôte tranquille. Les causes habituelles sont une action cassée, un backend de pare-feu injoignable ou un temps de bannissement à zéro. Les seuils (50 échecs, sur un jour) sont à ajuster par hôte.

`InquisitorFail2banQueryRefused` couvre le cas où le client est installé mais où l'agent ne peut pas lire le serveur. Sans elle, les métriques de jails cesseraient simplement d'être émises, ce qui ressemble en tout point à un hôte qui n'a jamais fait tourner fail2ban.

## Calmer un faux positif

Dans la grande majorité des cas, **ajustez l'option du collecteur, pas le seuil de la règle**. Les règles sont écrites sur `> 0` parce que la question « est-ce normal ici ? » appartient à la configuration de l'hôte, pas au moteur d'alerting. Monter un seuil à 3 rend l'alerte muette pour les trois premiers événements, alors que déclarer l'exception rend l'alerte exacte.

| Alerte qui crie à tort | Ce qu'il faut régler |
|---|---|
| `InquisitorUnexpectedListener` | `allowed_listen_ports` dans `[network]`, ou recapturer la baseline. |
| `InquisitorSecurityHardeningDrift` | `sysctl_expected` dans `[kernel]` : retirer la ligne qui ne s'applique pas (`net.ipv4.ip_forward=0` sur un routeur, par exemple). `expected_lsm` sur un hôte sans AppArmor. |
| `InquisitorPackagedFileModified` | `include_conffiles` et `include_missing` dans `[packages]` ; voir aussi la limite sur `path-exclude` dans le README. |
| `InquisitorCriticalFileChanged` | Relire le changement puis l'accepter avec `inquisitor baseline --collector fim`. Les chemins sont dans le journal du tier `daily`. |
| `InquisitorPersistenceChanged` | `allow_transient_units` dans `[persistence]` pour un hôte où les unités transitoires sont normales ; sinon recapturer la baseline après revue. |
| `InquisitorNewSuidBinary` | Recapturer la baseline après revue, ou restreindre `suid_search_paths` dans `[fim]`. |
| Trop d'`orphan_files` (via `InquisitorAnomalyReported`) | `check_orphans = false` dans `[fim]` sur un hôte LDAP/SSSD. |
| `exe_unexpected_path` (via `InquisitorAnomalyReported`) | Ajouter le préfixe d'installation dans `allowed_exe_prefixes` de `[process]`. |
| `InquisitorFail2banConfigChanged` | Ajouter une jail est de l'administration ordinaire : revoir le changement puis `inquisitor baseline --collector fail2ban`. |
| `InquisitorFail2banDown` sur un hôte sans fail2ban | L'alerte suppose `fail2ban_expected = true` dans `[fail2ban]` ; repassez l'option à `false` là où fail2ban ne fait pas partie de la défense. |
| `InquisitorBruteForce` et `InquisitorFail2banJailDeaf` | Les deux seuls cas où le seuil est la bonne poignée : 100 échecs par fenêtre est du bruit de fond sur un hôte exposé, et le couple « 50 échecs sur un jour » de `JailDeaf` dépend entièrement du trafic de l'hôte. Ajustez-les, ou alignez `auth_window`. |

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

Cette requête ne couvre qu'une partie des angles morts de l'agent. Trois collecteurs signalent une dégradation sous un autre nom (`inquisitor_fim_lsattr_unavailable`, `inquisitor_packages_dpkg_verify_unavailable`, `inquisitor_packages_updates_unavailable`), et un outil présent mais qui refuse de répondre est une perte de visibilité tout aussi réelle qu'un outil absent. Pour l'inventaire complet :

```promql
sum by (instance, collector, tool, query) (
  {__name__=~"inquisitor_.+_(.*unavailable|query_refused)"}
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

`InquisitorAnomalyReported`, sur `inquisitor_collector_anomalies > 0`, est volontairement maintenue en sévérité `info`. Son rôle n'est pas d'alerter mais de garantir qu'aucun constat n'est silencieux : toute métrique marquée anomalie dans [METRICS.md](METRICS.md) est sommée dans cette série, y compris celle d'un collecteur ajouté plus tard pour lequel personne n'a encore écrit de règle dédiée.

Deux conséquences pratiques :

- ne lui donnez pas une sévérité plus élevée : elle doublerait chaque règle spécifique, qui porte déjà la bonne sévérité et le bon délai ;
- ne la supprimez pas non plus : c'est elle qui transforme « nous n'avons pas de règle pour ça » en « nous avons une ligne info à trier ».

Quand elle se déclenche sans qu'aucune règle spécifique ne l'accompagne, le détail est dans les métriques individuelles du collecteur nommé par le label `collector`, et dans le journal de son tier :

```bash
journalctl -u inquisitor@slow.service --since -1h
```

Les constats sont journalisés au niveau `warning` et atteignent donc toujours le journal ; les lignes informationnelles demandent `inquisitor --verbose run`.

Pour savoir ce qu'un constat signifie, c'est-à-dire ce que le collecteur a lu et pourquoi il le juge anormal, voir [COLLECTORS.md](COLLECTORS.md).
