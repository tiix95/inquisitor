# Collecteur fail2ban

Ce collecteur surveille la santé de la contre-mesure anti-force-brute, jamais
les attaques elles-mêmes. Il ne lit aucun journal d'authentification : il
vérifie que la défense est encore armée, c'est-à-dire que le service tourne,
que le processus serveur est vivant, que les jails attendues sont activées et
que la base de bannissements est là et exploitable. Les échecs
d'authentification appartiennent au collecteur `accounts`, les empreintes des
fichiers de `/etc/fail2ban` au collecteur `fim`.

Tier : `slow`, unité `inquisitor@slow.service`. Section de configuration :
`[fail2ban]`.

L'état vient de deux sources, et de deux seulement : la base de bannissements
sqlite, ouverte en lecture seule, et systemd. Le collecteur ne lance qu'une
commande externe, `systemctl is-active fail2ban`.

Tant que `fail2ban_expected` reste à `false`, un fail2ban absent ou mort ne
lève aucune anomalie : seule `inquisitor_fail2ban_tool_unavailable` en
témoigne, et les séries `service_inactive` et `server_dead` ne sont pas émises
du tout. Activez l'option sur les hôtes où fail2ban fait réellement partie de
la défense.

Sur un hôte où `/etc/fail2ban` n'existe pas, le collecteur n'émet rien d'autre
que `tool_unavailable{tool="fail2ban"}`, pas même le contrôle de service. Les
hôtes sans fail2ban, c'est-à-dire la plupart, restent donc silencieux.

Les adresses bannies ne sont jamais exposées en métrique : un label par
adresse serait une cardinalité non bornée. Elles ne vont qu'au journal, au
plus 20 par jail. Le label `jail`, lui, est borné par `max_jails`.

## Pourquoi la base de données et pas la socket de contrôle

Depuis fail2ban 1.x, le paquet Debian fait tourner le serveur sous un compte
dédié et laisse sa socket de contrôle en mode 0700, propriétaire
`fail2ban:fail2ban`. Or se connecter à une socket unix exige le droit
d'**écriture** sur l'inode. L'agent aurait donc besoin de `CAP_DAC_OVERRIDE`,
c'est-à-dire du droit d'écrire sur n'importe quel fichier de l'hôte, pour un
collecteur optionnel. La base de bannissements, elle, s'ouvre en lecture seule
avec `CAP_DAC_READ_SEARCH`, que l'agent possède déjà pour `/etc/shadow`. Le
choix est entre une capacité en lecture dont l'agent dispose et une capacité
en écriture sur tout le système : il n'y a pas d'arbitrage à faire.

Une explication souvent reprise est fausse et vaut d'être écartée : non, ce
n'est pas le montage en lecture seule de `ProtectSystem=strict` qui bloquait
l'accès. Le noyau ne refuse jamais l'accès en écriture à un fichier spécial
sur un montage en lecture seule — `do_faccessat` saute ce contrôle pour les
sockets. Le blocage est bien un problème de droits sur l'inode, pas de
montage.

Ce qu'on perd en renonçant à la socket : savoir si le serveur **répond**. Un
serveur vivant mais bloqué, avec un processus présent et une base que
personne n'écrit, paraît sain ici. `service_active` et `server_running`
attrapent un serveur mort, pas un serveur sourd. Les compteurs d'échecs par
filtre disparaissent pour la même raison : ils n'ont jamais existé ailleurs
que dans la mémoire du serveur en cours d'exécution.

Le hash de la configuration effective disparaît aussi, puisqu'il venait de
`fail2ban-client -d`. La façon de le remplacer est d'ajouter
`/etc/fail2ban/jail.local` et `/etc/fail2ban/jail.d/*` à `watch_paths` du
collecteur [`fim`](../fim/README.md), qui est le collecteur propriétaire des
empreintes de fichiers.

## Options

| Option | Défaut | Effet |
|---|---|---|
| `fail2ban_expected` | `false` | À `true`, un service inactif ou un serveur mort devient une anomalie, via `service_inactive` et `server_dead`. À `false`, ces deux séries ne sont pas émises du tout. |
| `config_dir` | `/etc/fail2ban` | Test de présence de l'installation. Tant que ce répertoire est absent, le collecteur n'émet que `tool_unavailable`. |
| `database_path` | `/var/lib/fail2ban/fail2ban.sqlite3` | Base de bannissements, ouverte en lecture seule. C'est la source de toutes les séries de jails. |
| `pid_path` | `/run/fail2ban/fail2ban.pid` | Fichier pid du serveur, lu avec `/proc/<pid>/comm` pour distinguer un serveur vivant d'un fichier pid laissé derrière lui. |
| `ban_window` | `1h` | Largeur de la fenêtre de `jail_bans_recent`, en forme `journalctl --since` (`s`, `m`, `h`, `d`, `w`). Reprise telle quelle dans le label `window`. |
| `max_jails` | `32` | Plafond du nombre de jails inspectées individuellement, pour qu'un hôte mal configuré ne transforme pas une collecte en centaines de requêtes. Au-delà, les jails restantes sont ignorées et le fait est journalisé en `warning`. |
| `command_timeout` | `5` | Secondes accordées à l'appel `systemctl is-active fail2ban`, la seule commande externe du collecteur. |

## Métriques

| Métrique | Anomalie | Alerte | Ce qu'elle mesure |
|---|---|---|---|
| [`inquisitor_fail2ban_tool_unavailable`](inquisitor_fail2ban_tool_unavailable.md) | non | aucune | 1 quand `/etc/fail2ban` ou `systemctl` est absent. |
| [`inquisitor_fail2ban_service_active`](inquisitor_fail2ban_service_active.md) | non | aucune | 1 quand l'unité fail2ban est active. |
| [`inquisitor_fail2ban_service_inactive`](inquisitor_fail2ban_service_inactive.md) | **oui** | `InquisitorFail2banDown` | 1 quand fail2ban est attendu mais inactif. |
| [`inquisitor_fail2ban_server_running`](inquisitor_fail2ban_server_running.md) | non | aucune | 1 quand le processus serveur désigné par le fichier pid est vivant. |
| [`inquisitor_fail2ban_server_dead`](inquisitor_fail2ban_server_dead.md) | **oui** | `InquisitorFail2banDown` | 1 quand fail2ban est attendu mais que son serveur n'est pas vivant. |
| [`inquisitor_fail2ban_jails_configured`](inquisitor_fail2ban_jails_configured.md) | non | aucune | Nombre de jails que le serveur a enregistrées comme activées. |
| [`inquisitor_fail2ban_jails_unexpected`](inquisitor_fail2ban_jails_unexpected.md) | **oui** | `InquisitorAnomalyReported` | Jails absentes de la baseline. |
| [`inquisitor_fail2ban_jails_missing`](inquisitor_fail2ban_jails_missing.md) | non | `InquisitorFail2banJailDisappeared` | Jails de la baseline qui ne sont plus activées. |
| [`inquisitor_fail2ban_jail_banned`](inquisitor_fail2ban_jail_banned.md) | non | aucune | Adresses actuellement bannies par la jail. |
| [`inquisitor_fail2ban_jail_bans_recent`](inquisitor_fail2ban_jail_bans_recent.md) | non | `InquisitorFail2banBanSurge` | Bannissements prononcés par la jail dans la fenêtre. |
| [`inquisitor_fail2ban_jail_log_files`](inquisitor_fail2ban_jail_log_files.md) | non | aucune | Fichiers de log que le filtre de la jail suit. |
| [`inquisitor_fail2ban_database_present`](inquisitor_fail2ban_database_present.md) | non | `InquisitorFail2banDatabaseGone` | 1 quand la base de bannissements est présente. |
| [`inquisitor_fail2ban_database_age_seconds`](inquisitor_fail2ban_database_age_seconds.md) | non | aucune | Secondes depuis la dernière écriture de la base de bannissements. |
| [`inquisitor_fail2ban_database_unreadable`](inquisitor_fail2ban_database_unreadable.md) | **oui** | `InquisitorFail2banDatabaseUnreadable` | 1 quand la base est présente mais ne s'ouvre pas, ou qu'une table attendue manque. |
| [`inquisitor_fail2ban_database_version`](inquisitor_fail2ban_database_version.md) | non | aucune | Version de schéma que fail2ban déclare dans sa base. |

## Faux positifs connus

- **`jail_log_files` à 0 est normal sur une jail en backend `systemd`**, qui
  lit le journal et ne suit aucun fichier par conception. C'est le cas de la
  jail `sshd` livrée par Debian. La base ne dit pas quel backend une jail
  utilise, donc ce 0 est indiscernable d'un `logpath` cassé : c'est pourquoi
  cette métrique ne porte aucune alerte.
- **`database_age_seconds` croît sans limite sur un hôte qui ne bannit jamais
  personne**, ce qui est le cas normal d'un hôte bien filtré en amont. La base
  n'est écrite qu'à un bannissement ou à un débannissement : plusieurs jours
  d'âge ne sont pas un signe de panne. Un seuil absolu sur cette série
  alerterait sur une bonne nouvelle.
- **`jails_missing` ne porte pas de drapeau d'anomalie**, donc le filet
  `InquisitorAnomalyReported` ne l'attrape pas. C'est pourquoi la règle
  `InquisitorFail2banJailDisappeared` existe.
- **Un hôte sans fail2ban** remonte `tool_unavailable{tool="fail2ban"}` à 1 et
  rien d'autre. Tant que `fail2ban_expected` reste à `false`, un fail2ban qui
  vient de mourir est indiscernable d'un fail2ban jamais installé.
- **`database_unreadable` à 1 après une montée de version de fail2ban** n'est
  pas un faux positif : une table attendue a disparu et les requêtes de ce
  collecteur sont à revoir. Comparez `database_version` avant et après.
- **Un serveur vivant mais sourd passe inaperçu.** Aucune série de ce
  collecteur ne distingue un serveur qui répond d'un serveur bloqué, par choix
  de privilège, voir plus haut. Le faisceau à lire est
  `database_age_seconds` élevé sur un hôte exposé, avec `jail_bans_recent` à
  zéro.
