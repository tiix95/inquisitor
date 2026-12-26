# Collecteur `logs`

Ce collecteur surveille la machinerie qui enregistre les preuves, jamais les preuves elles-mêmes. Un hôte dont un fichier de journalisation a rétréci, dont le journal a été vacuumé ou dont auditd a été réduit au silence a perdu sa capacité à témoigner. L'attaque visée est l'effacement de traces : troncature d'un journal, `journalctl --vacuum-time`, arrêt de `rsyslog` ou d'auditd avant d'agir, fichier de `/var/log` ouvert en écriture à tous.

Le contenu des journaux appartient à d'autres collecteurs : les échecs d'authentification à `accounts`, les empreintes de fichiers de configuration à `fim`.

Ce collecteur ne tient aucune baseline. La troncature n'est pas calculée ici : la taille et l'inode bruts de chaque fichier surveillé sont exposés, et c'est la règle d'alerting qui fait la détection.

Tier : `slow` (`inquisitor@slow.service`, toutes les 5 minutes). Section de configuration : `[logs]`.

## Options

| Option | Défaut | Effet |
|---|---|---|
| `watch_logs` | `/var/log/wtmp, /var/log/btmp` | Fichiers de journal dont la taille et l'inode sont suivis. |
| `journal_dir` | `/var/log/journal` | Répertoire contenant les fichiers de journal persistants. |
| `event_window` | `1h` | Fenêtre glissante des gauges `*_recent`, en durée systemd (`1h`, `30m`, `2d`). Une valeur qui n'est pas un `<chiffres><unite>` simple est refusée et remplacée par `1h` : la fenêtre atteint à la fois une ligne de commande et une valeur de label. |
| `logging_services` | `systemd-journald, rsyslog` | Liste finie des services censés être actifs. |
| `audit_expected` | `false` | À `true`, un auditd absent devient une anomalie plutôt qu'un silence. |
| `log_dir` | `/var/log` | Répertoire parcouru à la recherche de fichiers inscriptibles par tous. |
| `max_scan_entries` | `20000` | Plafond du nombre de fichiers visités par ce parcours. |

## Métriques

| Métrique | Anomalie | Alerte | Ce qu'elle mesure |
|---|---|---|---|
| [`inquisitor_logs_file_size_bytes`](inquisitor_logs_file_size_bytes.md) | non | `InquisitorLogTruncated` | Taille en octets d'un fichier de journalisation surveillé. |
| [`inquisitor_logs_file_inode`](inquisitor_logs_file_inode.md) | non | `InquisitorLogTruncated` | Inode du fichier surveillé, qui change à la rotation. |
| [`inquisitor_logs_file_missing`](inquisitor_logs_file_missing.md) | **oui** | `InquisitorAnomalyReported` | Fichiers surveillés absents ou illisibles. |
| [`inquisitor_logs_tool_unavailable`](inquisitor_logs_tool_unavailable.md) | non | aucune | 1 quand un outil n'est pas installé : la section correspondante est sautée. |
| [`inquisitor_logs_journal_files`](inquisitor_logs_journal_files.md) | non | aucune | Fichiers de journal stockés sur disque. |
| [`inquisitor_logs_journal_disk_usage_bytes`](inquisitor_logs_journal_disk_usage_bytes.md) | non | aucune | Espace disque occupé par le journal systemd. |
| [`inquisitor_logs_journal_boots`](inquisitor_logs_journal_boots.md) | non | aucune | Démarrages encore enregistrés dans le journal. |
| [`inquisitor_logs_journal_oldest_entry_timestamp_seconds`](inquisitor_logs_journal_oldest_entry_timestamp_seconds.md) | non | aucune | Horodatage Unix de la plus ancienne entrée conservée. |
| [`inquisitor_logs_journal_vacuum_recent`](inquisitor_logs_journal_vacuum_recent.md) | non | aucune | Purges, vacuum ou rotations du journal sur la fenêtre. |
| [`inquisitor_logs_kernel_segfaults_recent`](inquisitor_logs_kernel_segfaults_recent.md) | non | aucune | Messages noyau de segfault sur la fenêtre. |
| [`inquisitor_logs_kernel_oom_recent`](inquisitor_logs_kernel_oom_recent.md) | non | aucune | Messages noyau de manque de mémoire sur la fenêtre. |
| [`inquisitor_logs_kernel_oops_recent`](inquisitor_logs_kernel_oops_recent.md) | **oui** | `InquisitorKernelOops` | Messages noyau d'oops, BUG ou panic sur la fenêtre. |
| [`inquisitor_logs_kernel_audit_denials_recent`](inquisitor_logs_kernel_audit_denials_recent.md) | non | aucune | Refus AppArmor ou SELinux sur la fenêtre. |
| [`inquisitor_logs_audit_unreadable`](inquisitor_logs_audit_unreadable.md) | non | `InquisitorAuditUnreadable` | 1 quand `auditctl` répond mais refuse la lecture de l'état d'audit. |
| [`inquisitor_logs_audit_enabled`](inquisitor_logs_audit_enabled.md) | non | aucune | Drapeau `enabled` rapporté par `auditctl` (2 signifie verrouillé). |
| [`inquisitor_logs_audit_disabled`](inquisitor_logs_audit_disabled.md) | **oui** | `InquisitorAuditDisabled` | 1 quand auditd est installé mais se déclare désactivé. |
| [`inquisitor_logs_audit_missing`](inquisitor_logs_audit_missing.md) | **oui** | `InquisitorAuditDisabled` | 1 quand auditd est attendu sur cet hôte mais absent. |
| [`inquisitor_logs_audit_lost`](inquisitor_logs_audit_lost.md) | non | aucune | Événements d'audit perdus par le noyau depuis le démarrage. |
| [`inquisitor_logs_audit_backlog`](inquisitor_logs_audit_backlog.md) | non | aucune | Événements d'audit en attente dans la file du noyau. |
| [`inquisitor_logs_audit_rules`](inquisitor_logs_audit_rules.md) | non | aucune | Règles d'audit actuellement chargées. |
| [`inquisitor_logs_audit_service_active`](inquisitor_logs_audit_service_active.md) | non | aucune | 1 quand le service `auditd` est actif. |
| [`inquisitor_logs_logging_service_active`](inquisitor_logs_logging_service_active.md) | non | aucune | 1 quand un service de journalisation attendu est actif. |
| [`inquisitor_logs_logging_services_inactive`](inquisitor_logs_logging_services_inactive.md) | **oui** | `InquisitorLoggingServiceInactive` | Services de journalisation attendus qui ne sont pas actifs. |
| [`inquisitor_logs_world_writable_logs`](inquisitor_logs_world_writable_logs.md) | **oui** | `InquisitorAnomalyReported` | Fichiers sous le répertoire de logs réinscriptibles par n'importe qui. |

Les événements noyau sont lus via journald et non via `dmesg` : `kernel.dmesg_restrict` masque `dmesg` à un agent non root, alors que le journal reste lisible au groupe `adm`.

Tout le bloc audit dépend de `CAP_AUDIT_CONTROL`. Le noyau garde `auditctl -s` et `auditctl -l` derrière cette capacité et n'offre aucune variante en lecture seule, donc sans elle `auditctl` refuse : `audit_unreadable` passe à 1 et les six séries `audit_enabled`, `audit_disabled`, `audit_missing`, `audit_lost`, `audit_backlog` et `audit_rules` ne sont pas émises. Seule `audit_service_active` subsiste, puisqu'elle vient de `systemctl`. L'unité `inquisitor@.service` accorde cette capacité ; le diagnostic est dans [`inquisitor_logs_audit_unreadable`](inquisitor_logs_audit_unreadable.md).

## Faux positifs connus

- **Un hôte sans `rsyslog`**, donc en journald seul, ferait de `auth.log`, `syslog`, `kern.log` et `daemon.log` des fichiers « manquants » en permanence. C'est pourquoi ils ne sont pas dans `watch_logs` par défaut : sans baseline, le collecteur ne peut pas distinguer « n'a jamais existé » de « supprimé ». Ajoutez-les via `watch_logs` sur les hôtes qui font réellement tourner rsyslog, et retirez `rsyslog` de `logging_services` sur ceux qui ne l'ont pas, sinon `logging_services_inactive` reste à 1.
- **Le motif `rotated`** de la détection de purge est cherché dans toutes les lignes du journal, pas seulement dans celles de journald : n'importe quel service qui écrit « rotated » incrémente `journal_vacuum_recent`. La série ne porte pas le drapeau d'anomalie, ce qui limite la portée du bruit.
- **Le motif `oops`** est cherché comme sous-chaîne dans les messages noyau : un message applicatif relayé au noyau et contenant ce mot compte. Il n'y a pas d'option de filtre ; le détail est dans `journalctl -k`.
- **Une rotation logrotate ordinaire** remet la taille d'un fichier surveillé à zéro. Ce n'est pas un faux positif du collecteur, qui n'expose que des valeurs brutes, mais c'en est un pour une règle qui ne vérifierait pas l'inode en même temps.
- **Un parcours de `/var/log` tronqué** (plafond `max_scan_entries` atteint) rend `world_writable_logs` partiel ; le fait est journalisé en `warning`, mais aucune métrique ne le signale.

## Pour aller plus loin

- [Le guide d'alerting](../../ALERTING.md), et sa méthode de triage « [Trouver l'origine d'un constat](../../ALERTING.md#trouver-lorigine-dun-constat) ».
- [L'index de la documentation](../../README.md).
