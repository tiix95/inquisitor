# Collecteur `fim`

Intégrité des fichiers. Ce collecteur répond à deux questions une fois par jour : un des fichiers de configuration critiques a-t-il changé depuis que l'hôte a été déclaré de confiance, et le système de fichiers porte-t-il une permission qui ne devrait pas s'y trouver (setuid, setgid, inscriptible par tous, propriétaire inexistant, exécutable déposé dans un répertoire temporaire).

Les points d'entrée d'exécution (unités systemd, cron, rc.local, udev, grub, profile.d) appartiennent à `persistence`, les comptes et clés SSH à `accounts`, les modules et sysctl à `kernel` : rien de tout cela n'est haché ici.

Le parcours du système de fichiers est borné de trois façons : il ne suit jamais un lien symbolique, ne traverse jamais un point de montage et s'arrête à `max_walk_entries`. Les contrôles setuid, inscriptible par tous et orphelins partagent ce parcours unique, les racines imbriquées étant fusionnées, de sorte que `/usr` n'est jamais traversé deux fois.

Tier : `daily`. Section de configuration : `[fim]`.

## Options

| Option | Défaut | Effet |
|---|---|---|
| `watch_paths` | `/etc/passwd,/etc/group,/etc/shadow,/etc/gshadow,/etc/sudoers,/etc/sudoers.d/*,/etc/ssh/sshd_config,/etc/ssh/sshd_config.d/*,/etc/pam.d/*,/etc/nsswitch.conf,/etc/hosts,/etc/hosts.allow,/etc/hosts.deny,/etc/resolv.conf,/etc/fstab,/etc/login.defs,/etc/ld.so.preload,/etc/ld.so.conf,/etc/securetty,/etc/machine-id` | Chemins littéraux et globs hachés à chaque run. Un chemin littéral est conservé même absent, pour que sa disparition reste observable. Seules les entrées littérales reçoivent un label `path`. |
| `expected_modes` | `/etc/shadow=0640,/etc/gshadow=0640,/etc/sudoers=0440,/etc/passwd=0644,/etc/group=0644,/etc/ssh/sshd_config=0600,/etc/ld.so.preload=0644` | Entrées `chemin=octal`. Un fichier dont les bits débordent des bits attendus est compté dans `file_mode_unexpected`. |
| `suid_search_paths` | `/usr,/bin,/sbin,/lib,/opt,/srv,/home,/var` | Racines parcourues à la recherche des fichiers setuid et setgid. |
| `suid_chroot_paths` | vide | Racines de chroot dont les fichiers setuid et setgid sont des copies de binaires de l'hôte. Le préfixe du chroot est retiré et le chemin restant cherché sur l'hôte : la copie n'est exemptée que si l'original existe, est un fichier régulier et porte déjà les mêmes bits spéciaux. Un fichier setuid qui n'existe nulle part ailleurs reste signalé. Les exemptés sont comptés dans `suid_chroot_exempt` et restent hors de l'inventaire de la baseline. |
| `world_writable_paths` | `/etc,/usr/bin,/usr/sbin,/usr/local/bin,/usr/local/sbin,/usr/lib,/lib` | Racines parcourues à la recherche des entrées inscriptibles par tous. Le sticky bit exclut une entrée. |
| `temp_dirs` | `/tmp,/dev/shm,/var/tmp` | Répertoires temporaires où tout exécutable est suspect. |
| `exclude_paths` | `/proc,/sys,/dev,/run` | Répertoires dans lesquels le parcours ne descend jamais, comparés comme chemins exacts, de sorte qu'une racine comme `/dev/shm` reste atteignable alors que `/dev` est ignoré. |
| `max_walk_entries` | `400000` | Plafond du nombre d'entrées visitées par le parcours unique. L'atteindre met `walk_truncated` à 1. |
| `max_orphan_files` | `10000` | Plafond du compteur d'orphelins, pour qu'un hôte dont la base utilisateurs est servie ailleurs que par `/etc/passwd` ne produise pas un compte non borné. |
| `check_orphans` | `true` | À `false`, le contrôle des propriétaires est désactivé et le compteur reste à 0. |
| `command_timeout` | `120` | Secondes accordées aux appels optionnels à `lsattr`. |

## Métriques

| Métrique | Anomalie | Alerte | Ce qu'elle mesure |
|---|---|---|---|
| [`inquisitor_fim_files_watched`](inquisitor_fim_files_watched.md) | non | aucune | Fichiers critiques surveillés actuellement présents. |
| [`inquisitor_fim_files_unreadable`](inquisitor_fim_files_unreadable.md) | non | aucune | Fichiers surveillés qui existent mais n'ont pas pu être hachés. |
| [`inquisitor_fim_files_mismatch_total`](inquisitor_fim_files_mismatch_total.md) | oui | `InquisitorCriticalFileChanged` (warning) | Fichiers surveillés dont le contenu diffère de la baseline. |
| [`inquisitor_fim_files_missing`](inquisitor_fim_files_missing.md) | oui | `InquisitorCriticalFileMissing` (warning) | Fichiers surveillés enregistrés dans la baseline et disparus. |
| [`inquisitor_fim_file_mismatch`](inquisitor_fim_file_mismatch.md) | oui | `InquisitorAnomalyReported` (info) | 1 quand ce fichier surveillé ne correspond plus au hachage de la baseline. |
| [`inquisitor_fim_file_mode_unexpected`](inquisitor_fim_file_mode_unexpected.md) | oui | `InquisitorAnomalyReported` (info) | Fichiers surveillés dont les permissions débordent de celles attendues. |
| [`inquisitor_fim_suid_total`](inquisitor_fim_suid_total.md) | non | aucune | Fichiers setuid trouvés dans les racines parcourues. |
| [`inquisitor_fim_sgid_total`](inquisitor_fim_sgid_total.md) | non | aucune | Fichiers setgid trouvés dans les racines parcourues. |
| [`inquisitor_fim_suid_unexpected`](inquisitor_fim_suid_unexpected.md) | oui | `InquisitorNewSuidBinary` (critical) | Fichiers setuid ou setgid absents de la baseline. |
| [`inquisitor_fim_suid_missing`](inquisitor_fim_suid_missing.md) | non | aucune | Fichiers setuid ou setgid de la baseline qui ne sont plus présents. |
| [`inquisitor_fim_suid_chroot_exempt`](inquisitor_fim_suid_chroot_exempt.md) | non | aucune | Fichiers setuid ou setgid exemptés parce qu'ils copient un binaire de l'hôte dans un chroot déclaré. |
| [`inquisitor_fim_world_writable`](inquisitor_fim_world_writable.md) | oui | `InquisitorAnomalyReported` (info) | Entrées inscriptibles par tous sans sticky bit. |
| [`inquisitor_fim_orphan_files`](inquisitor_fim_orphan_files.md) | oui | `InquisitorAnomalyReported` (info) | Fichiers appartenant à un utilisateur ou un groupe qui n'existe plus. |
| [`inquisitor_fim_executable_in_tmp`](inquisitor_fim_executable_in_tmp.md) | oui | `InquisitorAnomalyReported` (info) | Fichiers exécutables trouvés dans les répertoires temporaires. |
| [`inquisitor_fim_walk_entries`](inquisitor_fim_walk_entries.md) | non | aucune | Entrées du système de fichiers visitées par le dernier parcours. |
| [`inquisitor_fim_walk_truncated`](inquisitor_fim_walk_truncated.md) | non | aucune | 1 quand le parcours s'est arrêté sur `max_walk_entries` : l'inventaire est partiel. |
| [`inquisitor_fim_lsattr_unavailable`](inquisitor_fim_lsattr_unavailable.md) | non | aucune | 1 quand `lsattr` est absent, donc les attributs immuables ne sont pas vérifiés. |
| [`inquisitor_fim_immutable_changed`](inquisitor_fim_immutable_changed.md) | oui | `InquisitorAnomalyReported` (info) | Chemins surveillés dont l'attribut immuable a changé. |

Le seul label par chemin est `path`, et uniquement pour les entrées littérales de `watch_paths` : les globs en sont exclus parce qu'ils sont la seule partie de l'option dont un attaquant contrôle l'expansion. Tout le reste est agrégé en compteurs, les chemins fautifs partant dans le journal, au plus 20 par constat.

Au-delà de 4 Mio, un fichier est suivi par taille et mtime plutôt que par hachage, afin qu'un collecteur ne lise jamais une image noyau jusqu'au dernier octet.

## Faux positifs connus

- **Baseline capturée en non-root.** Les fichiers illisibles pour un compte ordinaire sont enregistrés avec le marqueur `unreadable`, puis remontent avec une vraie empreinte au premier run privilégié, et apparaissent donc comme modifiés. Capturez la baseline dans les mêmes conditions de privilège que les runs.
- **Hôte LDAP ou SSSD.** La détection d'orphelins ne connaît que `/etc/passwd` et `/etc/group` : chaque fichier appartenant à un compte annuaire paraît orphelin. Mettez `check_orphans = false`, le compteur reste alors à 0 plutôt que de signaler un faux positif permanent.
- **`/etc/resolv.conf`, `/etc/hosts` et `/etc/machine-id`** changent légitimement (DHCP, `systemd-resolved`, clonage d'image). Retirez de `watch_paths` ce qui bouge par conception sur l'hôte, plutôt que de recapturer la baseline chaque semaine.
- **Un paquet qui installe un nouveau binaire setuid** fait monter `suid_unexpected` jusqu'à la recapture de la baseline.
- **Un chroot de service**, `/srv/dnsmasq` par exemple, embarque ses propres copies de `dbus-daemon-launch-helper`, `ssh-keysign` ou `polkit-agent-helper-1`, et chaque reconstruction de l'image fait monter `suid_unexpected`. Déclarez la racine dans `suid_chroot_paths` : les copies dont l'original existe sur l'hôte avec les mêmes bits spéciaux passent dans `suid_chroot_exempt`, tandis qu'un binaire setuid propre au chroot reste signalé.
- **`/home` dans `suid_search_paths`** rend le parcours dépendant de la taille des répertoires personnels : sur un serveur de fichiers, `walk_truncated` peut passer à 1, auquel cas la couverture est partielle et les compteurs sont des minorants. Réduisez les racines ou augmentez `max_walk_entries`.

## Voir aussi

- [Le guide d'alerting](../../ALERTING.md), section [« Trouver l'origine d'un constat »](../../ALERTING.md#trouver-lorigine-dun-constat).
- [L'index de la documentation](../../README.md).
