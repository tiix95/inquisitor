# Catalogue des métriques

Référence complète des séries exposées par Inquisitor. Toutes portent le préfixe `inquisitor_`. Le nom exposé par un collecteur est `inquisitor_<collecteur>_<nom>` ; les métriques du runner (section [Meta](#meta-runner)) n'ont pas de segment de collecteur.

Toutes sont des gauges, à deux exceptions signalées comme telles dans le catalogue : `inquisitor_fail2ban_jail_banned_total` et `inquisitor_fail2ban_jail_failed_total` sont des counters, à interroger avec `increase()` ou `rate()`. Un counter ne peut pas porter le drapeau d'anomalie.

Le détail de ce que chaque collecteur inspecte, contrôle par contrôle, est dans [COLLECTORS.md](COLLECTORS.md).

## Comment lire ce catalogue

### La colonne Anomalie

Une métrique marquée `oui` porte le drapeau d'anomalie dans le code. La valeur de toutes les métriques marquées d'un collecteur est **sommée** dans `inquisitor_collector_anomalies{collector,tier}`. C'est la porte d'entrée de l'alerting de premier niveau : une règle sur cette seule série suffit à ne jamais rester aveugle, les règles dédiées ne faisant qu'affiner la sévérité et le délai.

Une anomalie signale un constat sur l'hôte, pas une panne de l'agent. Un collecteur dégradé (outil absent, fichier illisible) l'annonce par une métrique dédiée, sans drapeau d'anomalie.

### Convention de nommage

| Forme | Sens |
|---|---|
| `<sujet>_unexpected`, `<sujet>_changed` | Apparu ou modifié depuis la baseline. Marqué anomalie, sauf `inquisitor_packages_packages_unexpected` : installer un paquet est un acte d'administration ordinaire, donc cette série est de la dérive d'inventaire. |
| `<sujet>_missing` | Disparu depuis la baseline. En règle générale pas une anomalie : un retrait est le plus souvent une opération d'administration, et sa place est dans la corrélation. Une exception, `inquisitor_fim_files_missing`, où la disparition d'un fichier de configuration critique est un constat à part entière. |
| `<sujet>_total`, `<sujet>_<pluriel>` | Inventaire courant, sans jugement. |
| `<sujet>_unavailable`, `tool_unavailable{tool=...}`, `<sujet>_unreadable` | **Le collecteur est dégradé, pas l'hôte.** La valeur 1 veut dire « je n'ai pas pu regarder », jamais « j'ai trouvé quelque chose ». |

### Silence tant qu'il n'y a pas de baseline

Les métriques comparées à la baseline ne sont **pas émises du tout** tant qu'aucune baseline n'a été capturée pour le collecteur, et `inquisitor_baseline_present` vaut alors 0. Une série absente dans ce catalogue sur un hôte neuf est donc normale ; voir la section baseline du [README](../README.md).

### Cardinalité

Les labels utilisés sont fermés par construction (`tool`, `proto`, `bit`, `mode`, `lsm`, `tier`, `collector`) ou bornés par une option de configuration (`path`, `file`, `dir`, `key`, `service`, `window`, `user`). Aucun détail par PID, par paquet ou par chemin découvert au cours d'un parcours ne devient un label : il part dans le journal, et seul le compteur agrégé est exposé.

---

## Meta (runner)

Le runner exécute chaque collecteur dans son propre `try`/`except` et publie sa santé à côté de ses constats. Les sept premières métriques sont écrites dans le `.prom` du collecteur concerné et portent les labels `collector` et `tier` ; les quatre dernières sont écrites dans `inquisitor_meta.prom`, réécrit à chaque invocation de l'agent.

Pas d'options : ces métriques sont toujours présentes.

| Métrique | Labels | Anomalie | Signification |
|---|---|---|---|
| `inquisitor_collector_success` | `collector`, `tier` | non | 1 quand le collecteur a terminé son dernier run sans erreur. À 0, ses constats sont absents, pas à zéro. |
| `inquisitor_collector_duration_seconds` | `collector`, `tier` | non | Durée du dernier run, en secondes. |
| `inquisitor_collector_last_run_timestamp_seconds` | `collector`, `tier` | non | Horodatage Unix du dernier run. Seule série qui révèle un agent mort. |
| `inquisitor_collector_anomalies` | `collector`, `tier` | non | Somme des métriques marquées anomalie de ce collecteur. |
| `inquisitor_collector_samples` | `collector`, `tier` | non | Nombre d'échantillons produits par le collecteur. |
| `inquisitor_baseline_present` | `collector`, `tier` | non | 1 quand une baseline a été capturée pour ce collecteur. Émise seulement quand le collecteur gère une baseline. |
| `inquisitor_baseline_age_seconds` | `collector`, `tier` | non | Secondes écoulées depuis la capture de la baseline du collecteur. |
| `inquisitor_up` | — | non | 1 quand l'agent a terminé un run. |
| `inquisitor_build_info` | `version` | non | Toujours 1 ; la version est dans le label. |
| `inquisitor_collectors_registered` | — | non | Nombre de collecteurs intégrés à l'agent. |
| `inquisitor_collectors_enabled` | — | non | Nombre de collecteurs activés sur cet hôte. |

---

## accounts

Surface d'identité de l'hôte : la base des comptes, les clés et les règles sudo qui transforment un compte en porte d'entrée, plus une fenêtre glissante des résultats d'authentification SSH. Les bases comptes et groupes sont lues via `getent`, afin que les comptes LDAP et SSSD soient vus aussi, avec une lecture directe de `/etc/passwd` et `/etc/group` en repli. Le hachage de `/etc/sudoers` ou `/etc/ssh/sshd_config` appartient à `fim` : ici, seul le contenu interprété est lu.

Tier : `slow`. Section de configuration : `[accounts]`.

| Option | Défaut | Rôle |
|---|---|---|
| `system_uid_max` | `1000` | Premier UID considéré comme un compte humain. En dessous, un compte système n'est pas censé posséder un shell de login. |
| `allowed_system_shell_accounts` | `root, sync` | Comptes système autorisés à posséder un shell de login. |
| `watch_users` | (vide) | Comptes dont les `authorized_keys` sont lues. Vide signifie root plus tout compte d'UID supérieur ou égal à `system_uid_max` possédant un répertoire personnel existant. |
| `per_user_key_counts` | `false` | Expose aussi le compte de clés par compte. Désactivé par défaut : le label est non borné sur un hôte à nombreux comptes. |
| `sudo_groups` | `sudo, admin` | Groupes dont l'appartenance donne des droits administratifs. |
| `sudoers_files` | `/etc/sudoers, /etc/sudoers.d/*` | Fichiers analysés à la recherche de règles NOPASSWD. |
| `auth_window` | `1h` | Largeur de la fenêtre d'authentification, passée telle quelle à `journalctl --since` et reprise comme valeur du label `window`. |
| `auth_log` | `/var/log/auth.log` | Fichier lu quand `journalctl` est indisponible. |
| `command_timeout` | `20` | Secondes accordées à chaque commande externe. |

| Métrique | Labels | Anomalie | Signification |
|---|---|---|---|
| `inquisitor_accounts_tool_unavailable` | `tool` (`getent`, `journalctl`, `who`) | non | 1 quand l'outil est absent ou a refusé : le collecteur est dégradé sur cette partie. |
| `inquisitor_accounts_total` | — | non | Comptes présents dans la base des comptes. |
| `inquisitor_accounts_uid0` | — | non | Comptes dont l'UID vaut 0. |
| `inquisitor_accounts_uid0_extra` | — | **oui** | Comptes d'UID 0 au-delà de root lui-même. |
| `inquisitor_accounts_with_login_shell` | — | non | Comptes possédant un shell interactif. |
| `inquisitor_accounts_duplicate_uid` | — | **oui** | Entrées de comptes partageant un UID avec une autre entrée. |
| `inquisitor_accounts_system_accounts_with_shell` | — | **oui** | Comptes système possédant un shell de login sans y être autorisés. |
| `inquisitor_accounts_unexpected` | — | **oui** | Comptes absents de la baseline, ou dont l'UID ou le shell a changé. |
| `inquisitor_accounts_missing` | — | non | Comptes de la baseline qui ont disparu. |
| `inquisitor_accounts_shadow_unreadable` | — | non | 1 quand `/etc/shadow` est illisible, donc l'état des mots de passe est inconnu. |
| `inquisitor_accounts_empty_password_accounts` | — | **oui** | Comptes dont le champ mot de passe est vide. |
| `inquisitor_accounts_locked_accounts` | — | non | Comptes dont le mot de passe est verrouillé. |
| `inquisitor_accounts_ssh_authorized_keys` | `user` | non | Clés SSH autorisées détenues par le compte. Émise seulement si `per_user_key_counts` est vrai. |
| `inquisitor_accounts_ssh_authorized_keys_total` | — | non | Clés SSH autorisées, tous comptes surveillés confondus. |
| `inquisitor_accounts_ssh_authorized_keys_unexpected` | — | **oui** | Clés SSH autorisées absentes de la baseline. |
| `inquisitor_accounts_ssh_authorized_keys_missing` | — | non | Clés SSH autorisées de la baseline qui ont disparu. |
| `inquisitor_accounts_sudoers_unreadable` | — | non | 1 quand aucun fichier sudoers n'a pu être lu, donc les règles sudo sont inconnues. |
| `inquisitor_accounts_sudo_nopasswd_rules` | — | non | Règles sudo accordant une commande sans mot de passe. |
| `inquisitor_accounts_sudo_nopasswd_rules_changed` | — | **oui** | 1 quand l'ensemble des règles NOPASSWD diffère de la baseline. |
| `inquisitor_accounts_sudoers_total` | — | non | Comptes membres d'un groupe administratif. |
| `inquisitor_accounts_sudoers_unexpected` | — | **oui** | Membres de groupe administratif absents de la baseline. |
| `inquisitor_accounts_sudoers_missing` | — | non | Membres administratifs de la baseline qui ont disparu. |
| `inquisitor_accounts_auth_failures_recent` | `window` | non | Échecs d'authentification SSH observés sur la fenêtre. |
| `inquisitor_accounts_auth_accepted_recent` | `window` | non | Authentifications SSH acceptées sur la fenêtre. |
| `inquisitor_accounts_auth_invalid_user_recent` | `window` | non | Tentatives SSH contre un compte inexistant sur la fenêtre. |
| `inquisitor_accounts_sessions_active` | — | non | Sessions interactives actuellement ouvertes. |
| `inquisitor_accounts_sessions_root` | — | non | Sessions interactives actuellement ouvertes en root. |

Aucune clé publique n'atteint jamais une métrique, un label ou la baseline : seul le blob base64 est haché, et c'est l'empreinte qui est comparée.

---

## fim

Intégrité des fichiers. Ce collecteur répond à deux questions une fois par jour : un des fichiers de configuration critiques a-t-il changé depuis que l'hôte a été déclaré de confiance, et le système de fichiers porte-t-il une permission qui ne devrait pas s'y trouver (setuid, setgid, inscriptible par tous, propriétaire inexistant, exécutable déposé dans un répertoire temporaire).

Les points d'entrée d'exécution (unités systemd, cron, rc.local, udev, grub, profile.d) appartiennent à `persistence`, les comptes et clés SSH à `accounts`, les modules et sysctl à `kernel` : rien de tout cela n'est haché ici.

Le parcours du système de fichiers est borné de trois façons : il ne suit jamais un lien symbolique, ne traverse jamais un point de montage et s'arrête à `max_walk_entries`. Les contrôles setuid, inscriptible par tous et orphelins partagent ce parcours unique, les racines imbriquées étant fusionnées, de sorte que `/usr` n'est jamais traversé deux fois.

Tier : `daily`. Section de configuration : `[fim]`.

| Option | Défaut | Rôle |
|---|---|---|
| `watch_paths` | `/etc/passwd,/etc/group,/etc/shadow,/etc/gshadow,/etc/sudoers,/etc/sudoers.d/*,/etc/ssh/sshd_config,/etc/ssh/sshd_config.d/*,/etc/pam.d/*,/etc/nsswitch.conf,/etc/hosts,/etc/hosts.allow,/etc/hosts.deny,/etc/resolv.conf,/etc/fstab,/etc/login.defs,/etc/ld.so.preload,/etc/ld.so.conf,/etc/securetty,/etc/machine-id` | Chemins littéraux et globs hachés à chaque run. Un chemin littéral est conservé même absent, pour que sa disparition reste observable. Seules les entrées littérales reçoivent un label `path`. |
| `expected_modes` | `/etc/shadow=0640,/etc/gshadow=0640,/etc/sudoers=0440,/etc/passwd=0644,/etc/group=0644,/etc/ssh/sshd_config=0600,/etc/ld.so.preload=0644` | Entrées `chemin=octal`. Un fichier dont les bits de permission débordent des bits attendus est compté dans `file_mode_unexpected`. |
| `suid_search_paths` | `/usr,/bin,/sbin,/lib,/opt,/srv,/home,/var` | Racines parcourues à la recherche des fichiers setuid et setgid. |
| `world_writable_paths` | `/etc,/usr/bin,/usr/sbin,/usr/local/bin,/usr/local/sbin,/usr/lib,/lib` | Racines parcourues à la recherche des entrées inscriptibles par tous. Le sticky bit exclut une entrée, donc un répertoire partagé n'est pas signalé. |
| `temp_dirs` | `/tmp,/dev/shm,/var/tmp` | Répertoires temporaires où tout exécutable est suspect. |
| `exclude_paths` | `/proc,/sys,/dev,/run` | Répertoires jamais descendus, comparés en chemins exacts, de sorte qu'une racine comme `/dev/shm` reste atteignable alors que `/dev` est ignoré. |
| `max_walk_entries` | `400000` | Plafond du nombre d'entrées visitées par le parcours unique. L'atteindre met `walk_truncated` à 1. |
| `max_orphan_files` | `10000` | Plafond du compteur d'orphelins. |
| `check_orphans` | `true` | Mettre à `false` sur un hôte LDAP/SSSD : le contrôle ne compare qu'à `/etc/passwd` et `/etc/group`. |
| `command_timeout` | `120` | Délai, en secondes, des appels optionnels à `lsattr`. |

| Métrique | Labels | Anomalie | Signification |
|---|---|---|---|
| `inquisitor_fim_files_watched` | — | non | Fichiers critiques surveillés actuellement présents. |
| `inquisitor_fim_files_unreadable` | — | non | Fichiers surveillés qui existent mais n'ont pas pu être hachés. |
| `inquisitor_fim_files_mismatch_total` | — | **oui** | Fichiers surveillés dont le contenu diffère de la baseline. |
| `inquisitor_fim_files_missing` | — | **oui** | Fichiers surveillés enregistrés dans la baseline et disparus. |
| `inquisitor_fim_file_mismatch` | `path` | **oui** | 1 quand ce fichier surveillé ne correspond plus au hachage de la baseline. Émise uniquement pour les entrées littérales de `watch_paths`, jamais pour les globs, dont l'expansion est sous le contrôle d'un attaquant. |
| `inquisitor_fim_file_mode_unexpected` | — | **oui** | Fichiers surveillés dont les permissions débordent de celles attendues. |
| `inquisitor_fim_suid_total` | — | non | Fichiers setuid trouvés dans les racines parcourues. |
| `inquisitor_fim_sgid_total` | — | non | Fichiers setgid trouvés dans les racines parcourues. |
| `inquisitor_fim_suid_unexpected` | — | **oui** | Fichiers setuid ou setgid absents de la baseline. |
| `inquisitor_fim_suid_missing` | — | non | Fichiers setuid ou setgid de la baseline qui ne sont plus présents. |
| `inquisitor_fim_world_writable` | — | **oui** | Entrées inscriptibles par tous sans sticky bit. |
| `inquisitor_fim_orphan_files` | — | **oui** | Fichiers appartenant à un utilisateur ou un groupe qui n'existe plus. |
| `inquisitor_fim_executable_in_tmp` | — | **oui** | Fichiers exécutables trouvés dans les répertoires temporaires. |
| `inquisitor_fim_walk_entries` | — | non | Entrées du système de fichiers visitées par le dernier parcours. |
| `inquisitor_fim_walk_truncated` | — | non | 1 quand le parcours s'est arrêté sur `max_walk_entries` : l'inventaire est partiel. |
| `inquisitor_fim_lsattr_unavailable` | — | non | 1 quand `lsattr` est absent, donc les attributs immuables ne sont pas vérifiés. |
| `inquisitor_fim_immutable_changed` | — | **oui** | Chemins surveillés dont l'attribut immuable a changé. |

Au-delà de 4 Mio, un fichier est suivi par taille et mtime plutôt que par hachage, afin qu'un collecteur ne lise jamais une image noyau jusqu'au dernier octet.

---

## fail2ban

Santé de la défense anti-force-brute. Ce collecteur ne lit pas les journaux, il vérifie que la contre-mesure est encore armée : une jail désactivée, une socket serveur qui ne répond plus, un filtre qui ne surveille aucun fichier et une base de bannissements effacée sont autant de préconditions à une force brute que plus rien ne ralentirait. Les échecs d'authentification eux-mêmes appartiennent à `accounts`, les empreintes des fichiers de `/etc/fail2ban` à `fim`.

Les adresses bannies ne sont délibérément jamais exposées : un label par adresse serait une cardinalité non bornée, un seul scanner créant des milliers de séries qui ne meurent jamais. Le détail par adresse ne va que dans le journal, plafonné à 20 par jail. Le label `jail`, lui, est borné par `max_jails`.

Tier : `slow`. Section de configuration : `[fail2ban]`.

| Option | Défaut | Rôle |
|---|---|---|
| `fail2ban_expected` | `false` | À `true`, un service inactif ou un serveur qui ne répond pas devient une anomalie. À `false`, `service_inactive` et `server_unresponsive` ne sont pas émises du tout. |
| `command_timeout` | `20` | Secondes accordées à chaque appel de `fail2ban-client`. Le défaut est généreux parce que `-d` rend toutes les jails, tous les filtres et toutes les actions en une fois. |
| `max_jails` | `32` | Plafond des jails interrogées individuellement, pour qu'un hôte mal configuré ne transforme pas une collecte en centaines d'invocations. |
| `database_path` | `/var/lib/fail2ban/fail2ban.sqlite3` | Base de bannissements dont la présence et l'âge sont relevés par `stat`. |

| Métrique | Labels | Anomalie | Signification |
|---|---|---|---|
| `inquisitor_fail2ban_tool_unavailable` | `tool` (`systemctl`, `fail2ban-client`) | non | 1 quand l'outil n'est pas installé : la section correspondante est sautée. |
| `inquisitor_fail2ban_query_refused` | `query` (`status`, `config`) | **oui** | 1 quand `fail2ban-client` est installé mais a refusé cette requête. Toujours émise, à 0 quand tout va bien, pour qu'un refus soit une transition et non une série qui apparaît. Non conditionnée à `fail2ban_expected` : ne pas pouvoir interroger un fail2ban installé est un problème de l'agent, pas de politique d'hôte. |
| `inquisitor_fail2ban_service_active` | — | non | 1 quand le service fail2ban est actif. Gauge d'état, sans drapeau : un hôte sain remonterait sinon une anomalie permanente. |
| `inquisitor_fail2ban_service_inactive` | — | **oui** | 1 quand fail2ban est attendu sur cet hôte mais n'est pas actif. Émise uniquement si `fail2ban_expected` est vrai. |
| `inquisitor_fail2ban_server_responsive` | — | non | 1 quand le serveur fail2ban répond à un ping sur sa socket. Le service peut être `active` pendant que la socket est bloquée, d'où ce second contrôle. |
| `inquisitor_fail2ban_server_unresponsive` | — | **oui** | 1 quand fail2ban est attendu mais que son serveur ne répond pas. Émise uniquement si `fail2ban_expected` est vrai, y compris quand `fail2ban-client` est absent. |
| `inquisitor_fail2ban_jails_configured` | — | non | Jails actuellement configurées dans le serveur en cours d'exécution. |
| `inquisitor_fail2ban_jails_unexpected` | — | **oui** | Jails absentes de la baseline. |
| `inquisitor_fail2ban_jails_missing` | — | non | Jails présentes dans la baseline et qui ne sont plus configurées. Pas de drapeau d'anomalie : à alerter explicitement, c'est le signal d'une jail désactivée. |
| `inquisitor_fail2ban_jail_banned` | `jail` | non | Adresses actuellement bannies par la jail. |
| `inquisitor_fail2ban_jail_banned_total` | `jail` | non | **Counter.** Adresses bannies par la jail depuis le démarrage du serveur. |
| `inquisitor_fail2ban_jail_failed` | `jail` | non | Échecs actuellement suivis par le filtre de la jail. |
| `inquisitor_fail2ban_jail_failed_total` | `jail` | non | **Counter.** Échecs matchés par le filtre de la jail depuis le démarrage du serveur. Un `increase()` figé sur cette série dénonce un filtre qui ne reconnaît plus le format du log. |
| `inquisitor_fail2ban_jail_file_list_missing` | `jail` | **oui** | 1 quand le filtre d'une jail en backend fichier ne surveille aucun fichier. Émise seulement si la sortie porte une clé `File list` : une jail en backend systemd n'en produit aucune. |
| `inquisitor_fail2ban_config_changed` | — | **oui** | 1 quand la configuration effective diffère de la baseline. Seule l'empreinte de `fail2ban-client -d` est conservée : le dump contient des secrets (destinataires de mail, lignes de commande d'action) et n'est ni journalisé, ni mis en baseline, ni exposé. |
| `inquisitor_fail2ban_database_present` | — | non | 1 quand le fichier de base de bannissements est présent. |
| `inquisitor_fail2ban_database_age_seconds` | — | non | Secondes depuis la dernière écriture de la base de bannissements. La base n'est jamais ouverte, seulement `stat`-ée. |

Les deux séries `*_total` repartent de zéro au redémarrage du serveur : interrogez-les par `increase()`, jamais par leur valeur brute.

---

## kernel

État du noyau et de son durcissement : les modules chargés, les bits de taint accumulés, les sysctl de sécurité appliqués, les LSM actifs, et les quelques crochets userland qu'un rootkit doit toucher pour survivre à un redémarrage. Tout est lu dans `/proc` et `/sys` : aucun binaire externe, aucun parcours de système de fichiers, aucun hachage volumineux, donc le run tient largement sous la seconde.

Les sysctl de sécurité listés dans `sysctl_expected` appartiennent à ce collecteur et à lui seul, y compris les `net.*` : le collecteur `network` ne les duplique pas.

Tier : `fast`. Section de configuration : `[kernel]`.

| Option | Défaut | Rôle |
|---|---|---|
| `sysctl_expected` | `kernel.yama.ptrace_scope=1, kernel.kptr_restrict=1, kernel.dmesg_restrict=1, kernel.unprivileged_bpf_disabled=1, kernel.kexec_load_disabled=1, net.ipv4.ip_forward=0, net.ipv4.conf.all.rp_filter=1, net.ipv4.conf.all.accept_redirects=0, net.ipv4.conf.all.send_redirects=0, fs.protected_hardlinks=1, fs.protected_symlinks=1, fs.suid_dumpable=0` | Paires `clé=valeur`. Chaque clé est lue sous `/proc/sys`, le binaire `sysctl` n'est jamais invoqué. |
| `expected_lsm` | `apparmor` | LSM qui doivent apparaître dans `/sys/kernel/security/lsm`. |
| `bpf_pin_dir` | `/sys/fs/bpf` | Point de montage du pseudo-système de fichiers BPF, parcouru en largeur de façon bornée. |
| `bpf_max_entries` | `2000` | Plafond du nombre de pins BPF comptés. |
| `preload_path` | `/etc/ld.so.preload` | Fichier de préchargement du chargeur dynamique, vide sur un hôte sain et vecteur classique de rootkit userland quand il ne l'est pas. |
| `kprobes_path` | `/sys/kernel/debug/kprobes/list` | Liste des kprobes actives, lisible seulement en root et seulement si debugfs est monté. |

| Métrique | Labels | Anomalie | Signification |
|---|---|---|---|
| `inquisitor_kernel_modules_loaded` | — | non | Modules noyau actuellement chargés. |
| `inquisitor_kernel_modules_unexpected` | — | **oui** | Modules chargés absents de la baseline. |
| `inquisitor_kernel_modules_missing` | — | non | Modules de la baseline qui ne sont plus chargés. |
| `inquisitor_kernel_modules_disabled` | — | non | 1 quand le chargement de nouveaux modules est désactivé. |
| `inquisitor_kernel_taint` | — | non | Valeur brute de `/proc/sys/kernel/tainted`. |
| `inquisitor_kernel_taint_bit` | `bit` | non | 1 quand un bit de taint documenté est positionné. Le jeu de valeurs du label est fermé (19 bits, de `proprietary_module` à `test`). |
| `inquisitor_kernel_taint_dangerous` | — | **oui** | Bits de taint indiquant du code forcé, hors arbre ou non signé (bits 1, 12, 13). |
| `inquisitor_kernel_sysctl_value` | `key` | non | Valeur actuelle d'un sysctl de sécurité surveillé, quand elle est numérique. |
| `inquisitor_kernel_sysctl_unexpected` | — | **oui** | Sysctl surveillés dont la valeur diffère de celle attendue. |
| `inquisitor_kernel_sysctl_unavailable` | — | non | Sysctl surveillés qui n'ont pas pu être lus. |
| `inquisitor_kernel_lsm_enabled` | `lsm` | non | 1 pour chaque Linux Security Module actif dans le noyau en cours. |
| `inquisitor_kernel_lsm_missing` | — | **oui** | LSM attendus absents du noyau en cours. |
| `inquisitor_kernel_lsm_unavailable` | — | non | 1 quand la liste des LSM actifs est illisible. |
| `inquisitor_kernel_apparmor_profiles` | — | non | Profils AppArmor connus du noyau. |
| `inquisitor_kernel_apparmor_profiles_enforce` | — | non | Profils AppArmor en mode enforce. |
| `inquisitor_kernel_apparmor_unavailable` | — | non | 1 quand la liste des profils AppArmor est illisible. |
| `inquisitor_kernel_selinux_enforce` | — | non | Drapeau enforcing de SELinux tel que rapporté par selinuxfs. |
| `inquisitor_kernel_lockdown_mode` | `mode` (`none`, `integrity`, `confidentiality`) | non | 1 pour le mode de lockdown noyau actif. |
| `inquisitor_kernel_lockdown_unavailable` | — | non | 1 quand l'état du lockdown noyau est illisible. |
| `inquisitor_kernel_preload_present` | — | non | 1 quand le fichier de préchargement du chargeur dynamique existe. |
| `inquisitor_kernel_preload_entries` | — | **oui** | Bibliothèques forcées dans tous les processus via ce fichier. |
| `inquisitor_kernel_bpf_pinned` | — | non | Objets BPF épinglés dans le système de fichiers BPF. |
| `inquisitor_kernel_bpf_pinned_truncated` | — | non | 1 quand le comptage a atteint le plafond de parcours. |
| `inquisitor_kernel_bpf_unexpected` | — | **oui** | Objets BPF épinglés absents de la baseline. |
| `inquisitor_kernel_bpf_missing` | — | non | Objets BPF épinglés de la baseline qui ont disparu. |
| `inquisitor_kernel_kprobes_active` | — | non | Kprobes actuellement installées. |
| `inquisitor_kernel_kprobes_unexpected` | — | **oui** | Kprobes installées absentes de la baseline. |
| `inquisitor_kernel_kprobes_missing` | — | non | Kprobes de la baseline qui ne sont plus installées. |
| `inquisitor_kernel_kprobes_unavailable` | — | non | 1 quand la liste des kprobes existe mais est illisible. |
| `inquisitor_kernel_boot_id_changed` | — | non | 1 quand l'identifiant de boot diffère de celui de la baseline. Un redémarrage n'est pas une anomalie en soi : l'alerting corrèle cette série avec `uptime_seconds` et la fenêtre de changement. |
| `inquisitor_kernel_uptime_seconds` | — | non | Secondes écoulées depuis le démarrage du noyau. |

Les séries BPF, kprobes, lockdown et AppArmor ne sont émises que si la source correspondante existe sur l'hôte.

---

## logs

Intégrité de la chaîne de journalisation et d'audit. Ce collecteur surveille la machinerie qui enregistre les preuves, jamais les preuves elles-mêmes : un hôte dont l'`auth.log` a rétréci, dont le journal a été purgé ou dont `auditd` a été réduit au silence a perdu sa capacité à témoigner. Les échecs d'authentification appartiennent à `accounts`, les hachages de configuration à `fim`.

Le rétrécissement n'est volontairement pas calculé ici. Un collecteur ne conserve aucun état entre deux runs (la baseline enregistre à quoi ressemblait un hôte de confiance, pas une valeur qui bouge à chaque écriture) : la taille brute et l'inode de chaque fichier surveillé sont exposés, et c'est la règle d'alerting qui fait la détection.

Tier : `slow`. Section de configuration : `[logs]`.

| Option | Défaut | Rôle |
|---|---|---|
| `watch_logs` | `/var/log/wtmp, /var/log/btmp` | Fichiers de journalisation dont la taille et l'inode sont suivis. Seuls les fichiers de comptabilité des connexions sont surveillés par défaut : ils existent sur tout hôte Debian. Les fichiers rsyslog ne sont pas dans la liste, car sur un hôte journald-only ils n'existent jamais et `file_missing` resterait en permanence non nul. |
| `journal_dir` | `/var/log/journal` | Répertoire contenant les fichiers de journal persistants. |
| `event_window` | `1h` | Fenêtre glissante des gauges `*_recent`, comme empan de temps systemd (`1h`, `30m`, `2d`). Reprise comme valeur du label `window`. |
| `logging_services` | `systemd-journald, rsyslog` | Liste finie des services censés être actifs. |
| `audit_expected` | `false` | Mettre à `true` quand `auditd` est requis sur cet hôte, pour que son absence compte comme une anomalie. |
| `log_dir` | `/var/log` | Répertoire balayé à la recherche de fichiers de log inscriptibles par tous. |
| `max_scan_entries` | `20000` | Borne supérieure du nombre de fichiers visités par ce balayage. |

| Métrique | Labels | Anomalie | Signification |
|---|---|---|---|
| `inquisitor_logs_file_size_bytes` | `file` | non | Taille en octets d'un fichier de journalisation surveillé. |
| `inquisitor_logs_file_inode` | `file` | non | Inode du fichier surveillé, qui change à la rotation. |
| `inquisitor_logs_file_missing` | — | **oui** | Fichiers surveillés absents ou illisibles. |
| `inquisitor_logs_tool_unavailable` | `tool` (`journalctl`, `auditctl`, `systemctl`) | non | 1 quand l'outil n'est pas installé : la section correspondante est sautée. |
| `inquisitor_logs_journal_files` | — | non | Fichiers de journal stockés sur disque. |
| `inquisitor_logs_journal_disk_usage_bytes` | — | non | Espace disque occupé par le journal systemd. |
| `inquisitor_logs_journal_boots` | — | non | Démarrages encore enregistrés dans le journal. |
| `inquisitor_logs_journal_oldest_entry_timestamp_seconds` | — | non | Horodatage Unix de la plus ancienne entrée conservée. |
| `inquisitor_logs_journal_vacuum_recent` | `window` | non | Purges, vacuum ou rotations du journal sur la fenêtre. |
| `inquisitor_logs_kernel_segfaults_recent` | `window` | non | Messages noyau de segfault sur la fenêtre. |
| `inquisitor_logs_kernel_oom_recent` | `window` | non | Messages noyau de manque de mémoire sur la fenêtre. |
| `inquisitor_logs_kernel_oops_recent` | `window` | **oui** | Messages noyau d'oops, BUG ou panic sur la fenêtre. |
| `inquisitor_logs_kernel_audit_denials_recent` | `window` | non | Refus AppArmor ou SELinux sur la fenêtre. |
| `inquisitor_logs_audit_enabled` | — | non | Drapeau `enabled` rapporté par `auditctl` (2 signifie verrouillé). |
| `inquisitor_logs_audit_disabled` | — | **oui** | 1 quand `auditd` est installé mais se déclare désactivé. |
| `inquisitor_logs_audit_missing` | — | **oui** | 1 quand `auditd` est attendu sur cet hôte mais absent. Émise seulement si `audit_expected` est vrai. |
| `inquisitor_logs_audit_lost` | — | non | Événements d'audit perdus par le noyau depuis le démarrage. |
| `inquisitor_logs_audit_backlog` | — | non | Événements d'audit en attente dans la file du noyau. |
| `inquisitor_logs_audit_rules` | — | non | Règles d'audit actuellement chargées. |
| `inquisitor_logs_audit_service_active` | — | non | 1 quand le service `auditd` est actif. |
| `inquisitor_logs_logging_service_active` | `service` | non | 1 quand un service de journalisation attendu est actif. |
| `inquisitor_logs_logging_services_inactive` | — | **oui** | Services de journalisation attendus qui ne sont pas actifs. |
| `inquisitor_logs_world_writable_logs` | — | **oui** | Fichiers sous le répertoire de logs réinscriptibles par n'importe qui. |

Les événements noyau sont lus via journald et non via `dmesg` : `kernel.dmesg_restrict` masque `dmesg`, alors que le journal reste lisible.

---

## network

Surface joignable de l'hôte et chemin que prennent les paquets pour en sortir. Les paramètres noyau (`ip_forward`, `rp_filter`...) appartiennent au collecteur `kernel` et les hachages de fichiers de configuration à `fim` ; le seul état lu ici qui ne soit ni une socket ni un lien est le ruleset nftables, qui vit dans le noyau et non dans un fichier.

Tier : `fast`. Section de configuration : `[network]`.

| Option | Défaut | Rôle |
|---|---|---|
| `allowed_listen_ports` | (vide) | Liste des endpoints sur lesquels cet hôte est censé écouter, écrits `proto/port` (`tcp/22`) ou en port nu correspondant à tout protocole. Quand l'option est renseignée, c'est elle qui sert de référence à `listen_unexpected` et `listen_missing` ; quand elle est vide, c'est la baseline committée. |
| `command_timeout` | `5` | Secondes accordées à `ss` et `nft`. Ce collecteur tourne chaque minute avec un budget sous la seconde, donc il n'hérite pas du délai généreux par défaut. |

| Métrique | Labels | Anomalie | Signification |
|---|---|---|---|
| `inquisitor_network_tool_unavailable` | `tool` (`ss`, `nft`) | non | 1 quand l'outil est absent ou a refusé. Pour `ss`, le repli est la lecture des tables `/proc/net` ; pour `nft`, les métriques de pare-feu sont absentes. |
| `inquisitor_network_listen_sockets` | `proto` (`tcp`, `udp`) | non | Endpoints distincts en écoute. |
| `inquisitor_network_listen_wildcard` | — | non | Endpoints en écoute liés à toutes les adresses locales. |
| `inquisitor_network_listen_unexpected` | — | **oui** | Endpoints en écoute qui ne sont ni autorisés ni dans la baseline. |
| `inquisitor_network_listen_missing` | — | non | Endpoints attendus qui n'écoutent plus. |
| `inquisitor_network_established_total` | — | non | Connexions TCP établies. |
| `inquisitor_network_established_public` | — | non | Connexions TCP établies dont le pair est une adresse publique. |
| `inquisitor_network_interfaces_total` | — | non | Interfaces réseau présentes sur l'hôte. |
| `inquisitor_network_promiscuous_interfaces` | — | **oui** | Interfaces réseau en mode promiscuous. |
| `inquisitor_network_interfaces_unexpected` | — | **oui** | Interfaces réseau absentes de la baseline. |
| `inquisitor_network_interfaces_missing` | — | non | Interfaces réseau de la baseline qui ont disparu. |
| `inquisitor_network_firewall_rules` | — | non | Règles du ruleset nftables. |
| `inquisitor_network_firewall_input_policy_accept` | — | non | Chaînes filter accrochées au hook input dont la politique est accept. |
| `inquisitor_network_firewall_set_elements` | — | non | Entrées de tous les sets nftables alimentés à l'exécution (`flags dynamic`, `flags timeout`), bannissements fail2ban compris. Sans drapeau : un bannissement est la contre-mesure qui fonctionne, pas un incident. À suivre par taux de variation. |
| `inquisitor_network_firewall_ruleset_changed` | — | **oui** | 1 quand le ruleset nftables diffère de la baseline. L'empreinte est calculée sur un JSON normalisé : `metainfo` (version de `nft`), `counter.packets`, `counter.bytes`, `quota.used`, les `handle` de règles, tables et sets, et les `elem` des sets runtime en sont exclus. Les éléments d'un set statique, eux, restent dans l'empreinte : en retirer un est un changement de politique. |
| `inquisitor_network_arp_entries` | — | non | Entrées de la table ARP du noyau. |
| `inquisitor_network_default_route_present` | — | non | 1 quand l'hôte a une route par défaut. |
| `inquisitor_network_default_route_changed` | — | **oui** | 1 quand la route par défaut (interface et passerelle) diffère de la baseline. |
| `inquisitor_network_gateway_mac_changed` | — | **oui** | 1 quand la MAC de la passerelle par défaut diffère de celle de la baseline. |

---

## packages

Provenance des fichiers : ce que dpkg sait, ce qu'il ignore, et ce qui est en attente. Ce collecteur demande à dpkg si les fichiers qu'il a livrés correspondent toujours à ce qu'il a enregistré, si un binaire posé dans un répertoire du PATH appartient à un paquet, quels paquets sont installés, quel retard l'hôte a pris sur les mises à jour, et si les dépôts de confiance ont changé.

Il ne modifie jamais rien : chaque invocation d'apt se fait en mode simulation, donc aucun verrou en écriture n'est pris et aucune base de paquets n'est touchée.

Installer un paquet est un acte d'administration légitime et fréquent, donc `packages_unexpected` et `packages_removed` ne portent pas de drapeau d'anomalie : c'est de la dérive d'inventaire, faite pour un tableau de bord et pour la corrélation. Ce qui porte une anomalie ici, c'est l'altération d'un fichier livré par dpkg, un binaire n'appartenant à aucun paquet, et un changement de dépôt.

Tier : `daily`. Section de configuration : `[packages]`.

| Option | Défaut | Rôle |
|---|---|---|
| `path_dirs` | `/bin,/sbin,/usr/bin,/usr/sbin,/usr/local/bin,/usr/local/sbin` | Répertoires dont les binaires doivent appartenir à un paquet. |
| `unpackaged_allowed_prefixes` | `/usr/local` | Préfixes exemptés de cette règle. Les liens d'`update-alternatives`, qui pointent dans `/etc/alternatives`, sont toujours exemptés : dpkg possède la cible, jamais le lien. |
| `include_conffiles` | `false` | Quand c'est faux, les fichiers de configuration marqués `c` par dpkg sont exclus de `dpkg_modified_files` et comptés à part : ils changent légitimement sur tout hôte. |
| `include_missing` | `false` | Quand c'est vrai, les fichiers signalés absents par dpkg sont comptés dans `dpkg_modified_files`. Voir les caveats du README. |
| `sources_files` | `/etc/apt/sources.list,/etc/apt/sources.list.d/*` | Fichiers de définition de dépôts hachés ensemble, format une-ligne comme deb822 `.sources`. |
| `apt_update_stamp` | `/var/lib/apt/periodic/update-success-stamp` | Fichier dont la mtime date le dernier rafraîchissement d'index réussi. |
| `apt_lists_dir` | `/var/lib/apt/lists` | Repli pour cette date. |
| `unattended_upgrades_dir` | `/var/log/unattended-upgrades` | Répertoire de logs datant la dernière exécution d'unattended-upgrades. Rien n'est exposé quand il n'existe pas. |
| `verify_timeout` | `600` | Délai, en secondes, de `dpkg -V`. Généreux par nécessité : une vérification complète relit tous les fichiers empaquetés. |
| `command_timeout` | `120` | Délai, en secondes, des autres commandes. |
| `query_batch` | `200` | Nombre de chemins par invocation de `dpkg -S`. La recherche est groupée à dessein : une invocation par fichier prendrait des minutes. |

| Métrique | Labels | Anomalie | Signification |
|---|---|---|---|
| `inquisitor_packages_tool_unavailable` | `tool` (`dpkg`) | non | 1 quand dpkg est absent : tous les contrôles de provenance sont sautés. |
| `inquisitor_packages_dpkg_verify_unavailable` | — | non | 1 quand `dpkg -V` n'a pas pu s'exécuter ou a expiré, donc aucun fichier n'a été vérifié. |
| `inquisitor_packages_dpkg_modified_files` | — | **oui** | Fichiers empaquetés dont le contenu ne correspond plus à dpkg. |
| `inquisitor_packages_dpkg_modified_packages` | — | non | Paquets possédant au moins un fichier modifié. Au-delà de 2000 chemins résolus, la valeur est un minorant, ce qui est dit dans le journal. |
| `inquisitor_packages_dpkg_modified_conffiles` | — | non | Fichiers de configuration modifiés, qui changent légitimement. |
| `inquisitor_packages_dpkg_missing_files` | — | non | Fichiers empaquetés que dpkg signale comme absents. |
| `inquisitor_packages_binaries_scanned` | — | non | Binaires dont l'appartenance à un paquet a été vérifiée. |
| `inquisitor_packages_unpackaged_binaries` | — | **oui** | Binaires des répertoires du PATH n'appartenant à aucun paquet. |
| `inquisitor_packages_packages_installed` | — | non | Paquets installés. |
| `inquisitor_packages_packages_unexpected` | — | non | Paquets installés absents de la baseline. Dérive d'inventaire, pas une anomalie. |
| `inquisitor_packages_packages_removed` | — | non | Paquets de la baseline qui ne sont plus installés. |
| `inquisitor_packages_packages_held` | — | non | Paquets bloqués en mise à jour (`apt-mark showhold`). |
| `inquisitor_packages_updates_unavailable` | — | non | 1 quand les mises à jour en attente n'ont pas pu être simulées. |
| `inquisitor_packages_updates_pending` | — | non | Paquets qu'une mise à jour installerait. |
| `inquisitor_packages_security_updates_pending` | — | non | Mises à jour en attente provenant d'un dépôt de sécurité. |
| `inquisitor_packages_sources_changed` | — | **oui** | 1 quand les définitions de dépôts diffèrent de la baseline. |
| `inquisitor_packages_untrusted_repositories` | — | **oui** | Dépôts déclarés `trusted` ou autorisés à être non signés. |
| `inquisitor_packages_apt_update_age_seconds` | — | non | Secondes depuis le dernier rafraîchissement des index de paquets. |
| `inquisitor_packages_unattended_upgrades_age_seconds` | — | non | Secondes depuis la dernière exécution d'unattended-upgrades. Émise seulement si le répertoire existe. |

---

## persistence

Points d'entrée d'exécution : tout endroit depuis lequel du code peut repartir. Un intrus qui se contente d'éditer un fichier ne laisse aucun processus derrière lui ; un intrus qui veut survivre à un redémarrage doit s'enregistrer quelque part. Ce collecteur inventorie ces endroits (unités et timers systemd, unités utilisateur et linger, cron et at, initialisation de shell, hooks udev et du chargeur, images de boot, conteneurs privilégiés) et compare chaque famille à la baseline. Les fichiers de configuration ordinaires ne le concernent pas : leurs hachages sont dans `fim`.

Chaque famille expose un compteur d'inventaire puis, une fois la baseline capturée, le nombre d'entrées apparues depuis. Le contenu est suivi par une entrée `chemin:hachage`, de sorte que l'édition d'un fichier apparaît comme une entrée inattendue ; les fichiers trop gros pour être hachés dans un run du tier slow, comme les images noyau et les initramfs, sont suivis par `chemin:taille:mtime`.

Tier : `slow`. Section de configuration : `[persistence]`.

| Option | Défaut | Rôle |
|---|---|---|
| `unit_dirs` | `/etc/systemd/system, /run/systemd/system` | Répertoires contenant les fichiers d'unité système. |
| `transient_unit_dir` | `/run/systemd/system` | Répertoire d'unités dont le contenu est transitoire. |
| `allow_transient_units` | `false` | Mettre à `true` quand les unités transitoires sont normales sur cet hôte. Le drapeau d'anomalie de `units_transient` suit cette option. |
| `user_unit_dirs` | `/home/*/.config/systemd/user, /root/.config/systemd/user` | Répertoires d'unités par utilisateur, globs autorisés. |
| `linger_dir` | `/var/lib/systemd/linger` | Répertoire des marqueurs de linger. |
| `cron_paths` | `/etc/crontab, /etc/cron.d/*, /etc/cron.hourly/*, /etc/cron.daily/*, /etc/cron.weekly/*, /etc/cron.monthly/*, /var/spool/cron/crontabs/*` | Fichiers et répertoires cron, globs autorisés. |
| `at_dir` | `/var/spool/cron/atjobs` | Répertoire de la file des travaux `at`. |
| `shell_init_paths` | `/etc/profile, /etc/profile.d/*, /etc/bash.bashrc, /etc/zsh/*, /root/.bashrc, /root/.bash_profile, /root/.profile, /root/.zshrc, /home/*/.bashrc, /home/*/.bash_profile, /home/*/.profile, /home/*/.zshrc` | Fichiers d'initialisation de shell, globs autorisés. |
| `boot_hook_paths` | `/etc/rc.local, /etc/update-motd.d/*, /etc/udev/rules.d/*, /etc/ld.so.conf.d/*` | rc.local, motd, règles udev et hooks du chargeur. |
| `boot_config_paths` | `/etc/default/grub, /boot/grub/grub.cfg` | Petits fichiers de configuration de boot, hachés. |
| `boot_image_paths` | `/boot/vmlinuz-*, /boot/initrd.img-*` | Images noyau et initramfs, suivies par taille et mtime. |
| `container_runtime` | `podman` | Binaire du runtime de conteneurs. Laisser vide pour désactiver complètement le contrôle. |
| `max_hash_bytes` | `4194304` | Plus gros fichier que ce collecteur accepte de hacher. |

| Métrique | Labels | Anomalie | Signification |
|---|---|---|---|
| `inquisitor_persistence_tool_unavailable` | `tool` (`systemctl`, nom du runtime) | non | 1 quand l'outil est inutilisable : l'inventaire concerné est sauté. |
| `inquisitor_persistence_units_enabled` | — | non | Fichiers d'unité systemd activés sur cet hôte. |
| `inquisitor_persistence_units_unexpected` | — | **oui** | Unités activées absentes de la baseline. |
| `inquisitor_persistence_units_missing` | — | non | Unités activées dans la baseline qui ne le sont plus. |
| `inquisitor_persistence_timers_active` | — | non | Timers systemd actuellement chargés. |
| `inquisitor_persistence_unit_files_total` | — | non | Fichiers d'unité système installés. |
| `inquisitor_persistence_unit_files_changed` | — | **oui** | Fichiers d'unité système ajoutés ou modifiés depuis la baseline. |
| `inquisitor_persistence_units_transient` | — | **oui** si `allow_transient_units` est faux | Fichiers d'unité vivant dans le répertoire d'exécution transitoire. |
| `inquisitor_persistence_user_units_total` | — | non | Unités par utilisateur plus marqueurs de linger. |
| `inquisitor_persistence_user_units_unexpected` | — | **oui** | Unités utilisateur ou marqueurs de linger ajoutés depuis la baseline. |
| `inquisitor_persistence_linger_users` | — | non | Utilisateurs autorisés à garder des unités en vie sans session. |
| `inquisitor_persistence_cron_jobs_total` | — | non | Entrées cron installées sur cet hôte. |
| `inquisitor_persistence_cron_unexpected` | — | **oui** | Entrées cron ajoutées ou modifiées depuis la baseline. |
| `inquisitor_persistence_cron_missing` | — | non | Entrées cron présentes dans la baseline et disparues. |
| `inquisitor_persistence_at_jobs` | — | non | Travaux en file dans le spool `at`. |
| `inquisitor_persistence_shell_init_files` | — | non | Fichiers d'initialisation de shell suivis. |
| `inquisitor_persistence_shell_init_changed` | — | **oui** | Fichiers d'initialisation de shell ajoutés ou modifiés. |
| `inquisitor_persistence_boot_hooks_total` | — | non | Fichiers de hook de boot et de périphérique suivis. |
| `inquisitor_persistence_boot_hooks_changed` | — | **oui** | Fichiers de hook de boot ou de périphérique ajoutés ou modifiés. |
| `inquisitor_persistence_boot_files_total` | — | non | Fichiers de configuration de boot et images suivis. |
| `inquisitor_persistence_boot_image_changed` | — | **oui** | Entrées de configuration de boot ou d'image qui ont changé. |
| `inquisitor_persistence_containers_running` | — | non | Conteneurs en cours d'exécution. |
| `inquisitor_persistence_containers_privileged` | — | **oui** | Conteneurs en cours démarrés en mode privilégié. |
| `inquisitor_persistence_containers_runtime_socket_mounted` | — | **oui** | Conteneurs en cours montant une socket de runtime de conteneurs. |

Les métriques de conteneurs ne sont pas émises quand `container_runtime` est vide ou que le binaire n'est pas installé.

---

## process

Exécution suspecte pendant qu'elle tourne encore. Chaque processus de `/proc` est lu une seule fois dans un petit enregistrement, puis les enregistrements sont évalués : un binaire supprimé ou n'ayant jamais existé sur disque, un binaire exécuté depuis un répertoire temporaire ou hors de l'arborescence empaquetée, un processus portant un nom de thread noyau, un shell root travaillant dans `/tmp`, un traceur inattendu.

Seuls des compteurs agrégés sortent de ce collecteur : un label par PID ferait exploser la base de séries temporelles à la première fork bomb, donc chaque détail part dans le journal. Un processus peut mourir entre deux lectures : une entrée `/proc` disparue est attendue et silencieusement ignorée.

Tier : `fast`. Section de configuration : `[process]`.

| Option | Défaut | Rôle |
|---|---|---|
| `temp_dirs` | `/tmp, /dev/shm, /var/tmp` | Répertoires considérés comme temporaires. Utilisés pour `exe_in_temp`, où chaque entrée devient une valeur bornée du label `dir`, et pour le contrôle du répertoire de travail des processus root. |
| `temp_exec_allowed` | vide | Motifs glob désignant des exécutables situés dans un répertoire temporaire qu'un outil connu produit légitimement. Un chemin qui correspond est compté dans `exe_in_temp_allowed` au lieu de `exe_in_temp`. La comparaison est un `fnmatch`, donc `*` traverse aussi les séparateurs de répertoire. |
| `allowed_exe_prefixes` | `/usr, /bin, /sbin, /opt, /snap, /srv` | Préfixes sous lesquels un binaire légitime est censé vivre. Tout le reste alimente `exe_unexpected_path`. |
| `home_prefixes` | `/home` | Préfixes des répertoires personnels, suspects comme répertoire de travail d'un processus root. |
| `kernel_thread_names` | `kworker, ksoftirqd, kthreadd, migration, rcu_, kdevtmpfs, kcompactd, khugepaged, kswapd, kauditd, kblockd, irq/` | Préfixes de `comm` utilisés par de vrais threads noyau. Un processus qui en porte un tout en ayant un lien `exe` lisible, ou sans descendre du PID 2, est un imposteur. |
| `ignore_tracers` | `gdb, strace, ltrace, lldb, perf, systemd-coredump` | Noms de `comm` des débogueurs et superviseurs autorisés à tracer un processus. Tout autre traceur alimente `traced_processes`. |

| Métrique | Labels | Anomalie | Signification |
|---|---|---|---|
| `inquisitor_process_exe_deleted` | — | **oui** | Processus dont l'exécutable a été supprimé du disque. |
| `inquisitor_process_memfd_exec` | — | **oui** | Processus exécutés depuis un descripteur de fichier mémoire anonyme. |
| `inquisitor_process_exe_in_temp` | `dir` | **oui** | Processus dont l'exécutable vit dans ce répertoire temporaire. Une série par entrée de `temp_dirs`. |
| `inquisitor_process_exe_in_temp_allowed` | `dir` | non | Processus dont l'exécutable vit dans ce répertoire temporaire et correspond à un motif de `temp_exec_allowed`. Une série par entrée de `temp_dirs`, émise même à zéro : l'exécution exemptée reste observable au lieu de disparaître. |
| `inquisitor_process_exe_unexpected_path` | — | **oui** | Processus dont l'exécutable vit hors des préfixes autorisés. |
| `inquisitor_process_kernel_thread_impostor` | — | **oui** | Processus se faisant passer pour un thread noyau. |
| `inquisitor_process_root_cwd_suspicious` | — | **oui** | Processus root travaillant depuis un répertoire temporaire ou personnel. |
| `inquisitor_process_traced_processes` | — | **oui** | Processus tracés par un traceur inattendu. |
| `inquisitor_process_setuid_escalated` | — | non | Processus dont l'UID réel diffère d'un UID effectif de 0. |
| `inquisitor_process_exe_unreadable` | — | non | Processus dont le lien `exe` n'a pas pu être résolu. Indicateur de capacités insuffisantes, pas de compromission. |
| `inquisitor_process_processes_total` | — | non | Processus en cours d'exécution. |
| `inquisitor_process_processes_root` | — | non | Processus dont l'UID effectif vaut 0. |
| `inquisitor_process_processes_zombie` | — | non | Processus à l'état zombie. |
| `inquisitor_process_threads_total` | — | non | Threads, tous processus confondus. |

Ce collecteur ne tient aucune baseline : tout ce qu'il signale est évalué à partir de la configuration, pas d'une capture antérieure.
