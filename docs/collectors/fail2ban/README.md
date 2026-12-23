# Collecteur fail2ban

Ce collecteur surveille la santé de la contre-mesure anti-force-brute, jamais
les attaques elles-mêmes. Il ne lit aucun journal d'authentification : il
vérifie que la défense est encore armée, c'est-à-dire que le service tourne,
que son serveur répond, que les jails attendues sont là, que les filtres
surveillent un fichier et que la base de bannissements existe. Les échecs
d'authentification appartiennent au collecteur `accounts`, les empreintes des
fichiers de `/etc/fail2ban` au collecteur `fim`.

Tier : `slow`, unité `inquisitor@slow.service`. Section de configuration :
`[fail2ban]`.

Tant que `fail2ban_expected` reste à `false`, un fail2ban absent ou mort ne
lève aucune anomalie : seule `inquisitor_fail2ban_tool_unavailable` en
témoigne, et les séries `service_inactive` et `server_unresponsive` ne sont
pas émises du tout. Activez l'option sur les hôtes où fail2ban fait
réellement partie de la défense.

Les adresses bannies ne sont jamais exposées en métrique : un label par
adresse serait une cardinalité non bornée. Elles ne vont qu'au journal, au
plus 20 par jail. Le label `jail`, lui, est borné par `max_jails`.

## Options

| Option | Défaut | Effet |
|---|---|---|
| `fail2ban_expected` | `false` | À `true`, un service inactif ou un serveur qui ne répond pas devient une anomalie, via `service_inactive` et `server_unresponsive`. À `false`, ces deux séries ne sont pas émises du tout. |
| `command_timeout` | `20` | Secondes accordées à chaque appel de `fail2ban-client`. Le défaut est de 20 et non de 5 parce que `-d` rend toutes les définitions de jails, de filtres et d'actions d'un coup. |
| `max_jails` | `32` | Plafond du nombre de jails interrogées individuellement, pour qu'un hôte mal configuré ne transforme pas une collecte en centaines d'invocations. Au-delà, les jails restantes sont ignorées et le fait est journalisé en `warning`. |
| `database_path` | `/var/lib/fail2ban/fail2ban.sqlite3` | Base de bannissements dont la présence et l'âge sont relevés par `stat`. |

## Métriques

| Métrique | Anomalie | Alerte | Ce qu'elle mesure |
|---|---|---|---|
| [`inquisitor_fail2ban_tool_unavailable`](inquisitor_fail2ban_tool_unavailable.md) | non | aucune | 1 quand `systemctl` ou `fail2ban-client` n'est pas installé. |
| [`inquisitor_fail2ban_query_refused`](inquisitor_fail2ban_query_refused.md) | **oui** | `InquisitorFail2banQueryRefused` | 1 quand `fail2ban-client` est installé mais a refusé cette requête. |
| [`inquisitor_fail2ban_service_active`](inquisitor_fail2ban_service_active.md) | non | aucune | 1 quand l'unité fail2ban est active. |
| [`inquisitor_fail2ban_service_inactive`](inquisitor_fail2ban_service_inactive.md) | **oui** | `InquisitorFail2banDown` | 1 quand fail2ban est attendu mais inactif. |
| [`inquisitor_fail2ban_server_responsive`](inquisitor_fail2ban_server_responsive.md) | non | aucune | 1 quand le serveur répond à un ping sur sa socket. |
| [`inquisitor_fail2ban_server_unresponsive`](inquisitor_fail2ban_server_unresponsive.md) | **oui** | `InquisitorFail2banDown` | 1 quand fail2ban est attendu mais que son serveur ne répond pas. |
| [`inquisitor_fail2ban_jails_configured`](inquisitor_fail2ban_jails_configured.md) | non | aucune | Nombre de jails configurées dans le serveur en cours d'exécution. |
| [`inquisitor_fail2ban_jails_unexpected`](inquisitor_fail2ban_jails_unexpected.md) | **oui** | `InquisitorAnomalyReported` | Jails absentes de la baseline. |
| [`inquisitor_fail2ban_jails_missing`](inquisitor_fail2ban_jails_missing.md) | non | `InquisitorFail2banJailDisappeared` | Jails de la baseline qui ne sont plus configurées. |
| [`inquisitor_fail2ban_jail_banned`](inquisitor_fail2ban_jail_banned.md) | non | aucune | Adresses actuellement bannies par la jail. |
| [`inquisitor_fail2ban_jail_banned_total`](inquisitor_fail2ban_jail_banned_total.md) | non | `InquisitorFail2banJailDeaf`, `InquisitorFail2banBanSurge` | Counter des bannissements de la jail depuis le démarrage du serveur. |
| [`inquisitor_fail2ban_jail_failed`](inquisitor_fail2ban_jail_failed.md) | non | aucune | Échecs actuellement suivis par le filtre de la jail. |
| [`inquisitor_fail2ban_jail_failed_total`](inquisitor_fail2ban_jail_failed_total.md) | non | `InquisitorFail2banJailDeaf` | Counter des échecs matchés par le filtre depuis le démarrage du serveur. |
| [`inquisitor_fail2ban_jail_file_list_missing`](inquisitor_fail2ban_jail_file_list_missing.md) | **oui** | `InquisitorFail2banJailWatchesNothing` | 1 quand le filtre d'une jail en backend fichier ne surveille aucun fichier. |
| [`inquisitor_fail2ban_config_changed`](inquisitor_fail2ban_config_changed.md) | **oui** | `InquisitorFail2banConfigChanged` | 1 quand la configuration effective diffère de la baseline. |
| [`inquisitor_fail2ban_database_present`](inquisitor_fail2ban_database_present.md) | non | `InquisitorFail2banDatabaseGone` | 1 quand la base de bannissements est présente. |
| [`inquisitor_fail2ban_database_age_seconds`](inquisitor_fail2ban_database_age_seconds.md) | non | aucune | Secondes depuis la dernière écriture de la base de bannissements. |

## Faux positifs connus

- **Les deux séries `*_total` repartent de zéro au redémarrage de fail2ban.**
  Ce sont des counters : interrogez-les par `increase()` ou `rate()`, jamais
  par leur valeur brute, qu'une requête naïve lira comme une chute.
- **`config_changed` se déclenche à chaque ajout de jail par l'administrateur**,
  l'opération la plus banale sur cet hôte. Accepter le changement, c'est
  recapturer la baseline : `inquisitor baseline --collector fail2ban`.
- **`database_age_seconds` croît sans limite sur un hôte qui ne bannit jamais
  personne**, ce qui est le cas normal d'un hôte bien filtré en amont. Un
  seuil absolu sur cette série alerterait sur une bonne nouvelle.
- **`jails_missing` ne porte pas de drapeau d'anomalie**, donc le filet
  `InquisitorAnomalyReported` ne l'attrape pas. C'est pourquoi la règle
  `InquisitorFail2banJailDisappeared` existe.
- **Un hôte sans fail2ban** remonte `tool_unavailable{tool="fail2ban-client"}`
  à 1 et rien d'autre. Tant que `fail2ban_expected` reste à `false`, un
  fail2ban qui vient de mourir est indiscernable d'un fail2ban jamais
  installé.
- **Une socket fail2ban hors de `/run/fail2ban`** fait remonter
  `query_refused` avec un `stderr` qui parle de droits root alors que l'agent
  est déjà root : `fail2ban-client` teste la socket par un `access(W_OK)`
  avant de s'y connecter, et ce test échoue sur un montage en lecture seule
  quel que soit l'uid. L'unit rend `/run/fail2ban` inscriptible pour cette
  seule raison ; un autre emplacement demande un drop-in qui l'ajoute à
  `ReadWritePaths`.

## Pour aller plus loin

- [Le guide d'alerting](../../ALERTING.md), pour le triage d'une alerte de
  bout en bout.
- [L'index de la documentation](../../README.md).
