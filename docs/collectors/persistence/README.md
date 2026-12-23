# Collecteur `persistence`

Ce collecteur inventorie tous les endroits depuis lesquels du code peut
redémarrer : unités et timers systemd, contenu des fichiers d'unité, unités
utilisateur et marqueurs de linger, entrées cron et travaux `at`, fichiers
d'initialisation de shell, hooks `rc.local`, motd, udev et `ld.so.conf.d`,
configuration et images de boot, conteneurs privilégiés. Chaque famille est
comparée à la baseline de confiance. Les fichiers de configuration ordinaires
ne sont pas de son ressort : leurs empreintes appartiennent à `fim`, les
comptes et clés SSH à `accounts`.

Tier : `slow` (`inquisitor@slow.service`, toutes les 5 minutes). Section de
configuration : `[persistence]`.

## Options

| Option | Défaut | Effet |
|---|---|---|
| `unit_dirs` | `/etc/systemd/system, /run/systemd/system` | Répertoires contenant les fichiers d'unité système, parcourus récursivement et hachés. |
| `transient_unit_dir` | `/run/systemd/system` | Répertoire d'unités dont le contenu est transitoire ; ses fichiers sont comptés dans `units_transient`. |
| `allow_transient_units` | `false` | À `true`, `units_transient` perd son drapeau d'anomalie. |
| `user_unit_dirs` | `/home/*/.config/systemd/user, /root/.config/systemd/user` | Répertoires d'unités par utilisateur, globs acceptés. |
| `linger_dir` | `/var/lib/systemd/linger` | Répertoire contenant les marqueurs de linger. |
| `cron_paths` | `/etc/crontab, /etc/cron.d/*, /etc/cron.hourly/*, /etc/cron.daily/*, /etc/cron.weekly/*, /etc/cron.monthly/*, /var/spool/cron/crontabs/*` | Fichiers et répertoires cron, globs acceptés. |
| `at_dir` | `/var/spool/cron/atjobs` | Répertoire contenant les travaux `at` en attente. |
| `shell_init_paths` | `/etc/profile, /etc/profile.d/*, /etc/bash.bashrc, /etc/zsh/*, /root/.bashrc, /root/.bash_profile, /root/.profile, /root/.zshrc, /home/*/.bashrc, /home/*/.bash_profile, /home/*/.profile, /home/*/.zshrc` | Fichiers d'initialisation de shell, globs acceptés. |
| `boot_hook_paths` | `/etc/rc.local, /etc/update-motd.d/*, /etc/udev/rules.d/*, /etc/ld.so.conf.d/*` | Fichiers de hook rc.local, motd, udev et chargeur. |
| `boot_config_paths` | `/etc/default/grub, /boot/grub/grub.cfg` | Petits fichiers de configuration de boot, hachés. |
| `boot_image_paths` | `/boot/vmlinuz-*, /boot/initrd.img-*` | Noyaux et initramfs, suivis par taille et mtime parce que les hacher serait trop lent dans ce tier. |
| `container_runtime` | `podman` | Binaire du runtime de conteneurs. Vide, le contrôle est entièrement sauté. |
| `max_hash_bytes` | `4194304` | Plus grand fichier que ce collecteur accepte de hacher ; au-delà, l'entrée devient `chemin:taille:mtime`. |

## Métriques

| Métrique | Anomalie | Alerte | Ce qu'elle mesure |
|---|---|---|---|
| [`inquisitor_persistence_tool_unavailable`](inquisitor_persistence_tool_unavailable.md) | non | aucune | 1 quand un outil est inutilisable : l'inventaire concerné est sauté. |
| [`inquisitor_persistence_units_enabled`](inquisitor_persistence_units_enabled.md) | non | aucune | Fichiers d'unité systemd activés sur cet hôte. |
| [`inquisitor_persistence_units_unexpected`](inquisitor_persistence_units_unexpected.md) | **oui** | `InquisitorPersistenceChanged` | Unités activées absentes de la baseline. |
| [`inquisitor_persistence_units_missing`](inquisitor_persistence_units_missing.md) | non | aucune | Unités activées dans la baseline qui ne le sont plus. |
| [`inquisitor_persistence_timers_active`](inquisitor_persistence_timers_active.md) | non | aucune | Timers systemd actuellement chargés. |
| [`inquisitor_persistence_unit_files_total`](inquisitor_persistence_unit_files_total.md) | non | aucune | Fichiers d'unité système installés. |
| [`inquisitor_persistence_unit_files_changed`](inquisitor_persistence_unit_files_changed.md) | **oui** | `InquisitorAnomalyReported` | Fichiers d'unité système ajoutés ou modifiés depuis la baseline. |
| [`inquisitor_persistence_units_transient`](inquisitor_persistence_units_transient.md) | **oui** si `allow_transient_units` est faux | `InquisitorAnomalyReported` | Fichiers d'unité vivant dans le répertoire d'exécution transitoire. |
| [`inquisitor_persistence_user_units_total`](inquisitor_persistence_user_units_total.md) | non | aucune | Unités par utilisateur plus marqueurs de linger. |
| [`inquisitor_persistence_user_units_unexpected`](inquisitor_persistence_user_units_unexpected.md) | **oui** | `InquisitorPersistenceChanged` | Unités utilisateur ou marqueurs de linger ajoutés depuis la baseline. |
| [`inquisitor_persistence_linger_users`](inquisitor_persistence_linger_users.md) | non | aucune | Utilisateurs autorisés à garder des unités en vie sans session. |
| [`inquisitor_persistence_cron_jobs_total`](inquisitor_persistence_cron_jobs_total.md) | non | aucune | Entrées cron installées sur cet hôte. |
| [`inquisitor_persistence_cron_unexpected`](inquisitor_persistence_cron_unexpected.md) | **oui** | `InquisitorPersistenceChanged` | Entrées cron ajoutées ou modifiées depuis la baseline. |
| [`inquisitor_persistence_cron_missing`](inquisitor_persistence_cron_missing.md) | non | aucune | Entrées cron présentes dans la baseline et disparues. |
| [`inquisitor_persistence_at_jobs`](inquisitor_persistence_at_jobs.md) | non | aucune | Travaux en file dans le spool `at`. |
| [`inquisitor_persistence_shell_init_files`](inquisitor_persistence_shell_init_files.md) | non | aucune | Fichiers d'initialisation de shell suivis. |
| [`inquisitor_persistence_shell_init_changed`](inquisitor_persistence_shell_init_changed.md) | **oui** | `InquisitorPersistenceChanged` | Fichiers d'initialisation de shell ajoutés ou modifiés. |
| [`inquisitor_persistence_boot_hooks_total`](inquisitor_persistence_boot_hooks_total.md) | non | aucune | Fichiers de hook de boot et de périphérique suivis. |
| [`inquisitor_persistence_boot_hooks_changed`](inquisitor_persistence_boot_hooks_changed.md) | **oui** | `InquisitorPersistenceChanged` | Fichiers de hook de boot ou de périphérique ajoutés ou modifiés. |
| [`inquisitor_persistence_boot_files_total`](inquisitor_persistence_boot_files_total.md) | non | aucune | Fichiers de configuration de boot et images suivis. |
| [`inquisitor_persistence_boot_image_changed`](inquisitor_persistence_boot_image_changed.md) | **oui** | `InquisitorAnomalyReported` | Entrées de configuration de boot ou d'image qui ont changé. |
| [`inquisitor_persistence_containers_running`](inquisitor_persistence_containers_running.md) | non | aucune | Conteneurs en cours d'exécution. |
| [`inquisitor_persistence_containers_privileged`](inquisitor_persistence_containers_privileged.md) | **oui** | `InquisitorPrivilegedContainer` | Conteneurs en cours démarrés en mode privilégié. |
| [`inquisitor_persistence_containers_runtime_socket_mounted`](inquisitor_persistence_containers_runtime_socket_mounted.md) | **oui** | `InquisitorAnomalyReported` | Conteneurs en cours montant une socket de runtime de conteneurs. |

Les comparaisons à la baseline (`*_unexpected`, `*_changed`, `*_missing`) ne
sont émises qu'une fois la baseline capturée. Les métriques de conteneurs ne
sont pas émises quand `container_runtime` est vide ou que le binaire n'est pas
installé.

## Faux positifs connus

- **Toute administration ordinaire** — installer un paquet qui active une
  unité, ajouter une tâche cron, régénérer l'initramfs après une mise à jour
  du noyau — fait monter les compteurs `*_unexpected` et `*_changed` de la
  famille concernée. Accepter le changement, c'est recapturer la baseline
  (`inquisitor baseline --collector persistence`).
- **Un hôte qui utilise `systemd-run`** ou des unités générées à la volée
  garde `units_transient` non nul. Mettez `allow_transient_units = true` :
  le drapeau d'anomalie tombe, le compteur reste visible.
- **Une mise à jour du noyau** change `/boot/vmlinuz-*`, `/boot/initrd.img-*`
  et `grub.cfg` : `boot_image_changed` se déclenche à chaque fois.
- **Un hôte sans `podman`** ne produit aucune métrique de conteneur, et aucun
  `tool_unavailable` non plus. Mettez `container_runtime` à vide pour
  expliciter l'intention, ou au nom du runtime réellement installé (`docker`).
- **Le linger sur un hôte multi-utilisateur** est souvent légitime
  (`loginctl enable-linger` pour un service utilisateur). Il entre alors dans
  la baseline et n'alimente plus `user_units_unexpected`.

## Voir aussi

- [Le guide d'alerting](../../ALERTING.md), section
  [« Trouver l'origine d'un constat »](../../ALERTING.md#trouver-lorigine-dun-constat).
- [L'index de la documentation](../../README.md).
