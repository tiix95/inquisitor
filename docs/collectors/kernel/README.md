# Collecteur `kernel`

Le collecteur `kernel` lit de quoi le noyau est fait en ce moment : les modules chargés, le taint accumulé, les sysctl de sécurité appliqués, les LSM actifs, et les quelques crochets userland qu'un rootkit doit toucher pour survivre à un redémarrage. Tout est lu dans `/proc` et `/sys` : aucun binaire externe, aucun parcours de système de fichiers, aucun hachage volumineux, donc le run tient largement sous la seconde.

Les sysctl de sécurité listés dans `sysctl_expected` appartiennent à ce collecteur et à lui seul, y compris les `net.*` : le collecteur `network` ne les duplique pas.

Tier : `fast`, exécuté par `inquisitor@fast.service` toutes les minutes. Section de configuration : `[kernel]`.

Les séries BPF, kprobes, lockdown et AppArmor ne sont émises que si la source correspondante existe sur l'hôte.

## Options

| Option | Défaut | Effet |
|---|---|---|
| `sysctl_expected` | `kernel.yama.ptrace_scope>=1, kernel.kptr_restrict>=1, kernel.dmesg_restrict=1, kernel.unprivileged_bpf_disabled>=1, kernel.kexec_load_disabled=1, net.ipv4.ip_forward=0, net.ipv4.conf.all.rp_filter=1, net.ipv4.conf.all.accept_redirects=0, net.ipv4.conf.all.send_redirects=0, fs.protected_hardlinks=1, fs.protected_symlinks=1, fs.suid_dumpable=0` | Entrées séparées par des virgules, écrites `clé=valeur`, `clé>=valeur` ou `clé<=valeur`. Chaque clé est lue dans `/proc/sys` ; une valeur qui ne satisfait pas son entrée alimente `sysctl_unexpected`, une valeur qui la dépasse dans la direction déclarée par l'opérateur alimente `sysctl_stricter` et part en journal au niveau info. La direction se déclare par clé parce que la rigueur n'est pas déductible du nombre : sur `rp_filter` 1 est plus strict que 2, sur `ip_forward` 0 est la valeur dure, sur `suid_dumpable` 1 est la laxiste. Seules les clés ayant une valeur réellement plus dure au-dessus de l'attendu utilisent `>=` ; un bouton booléen garde `=`. |
| `expected_lsm` | `apparmor` | Liste des LSM qui doivent apparaître dans `/sys/kernel/security/lsm`. Un manquant alimente `lsm_missing`. |
| `bpf_pin_dir` | `/sys/fs/bpf` | Point de montage du pseudo-système de fichiers BPF, parcouru en largeur pour compter les objets épinglés. |
| `bpf_max_entries` | `2000` | Plafond strict du nombre de pins comptés, pour qu'un bpffs hostile ou énorme ne transforme jamais ce collecteur en parcours de système de fichiers. |
| `preload_path` | `/etc/ld.so.preload` | Chemin du fichier de préchargement du chargeur dynamique. |
| `kprobes_path` | `/sys/kernel/debug/kprobes/list` | Chemin de la liste des kprobes actives, lisible seulement en root et seulement si debugfs est monté. |

## Métriques

| Métrique | Anomalie | Alerte | Ce qu'elle mesure |
|---|---|---|---|
| [`inquisitor_kernel_modules_loaded`](inquisitor_kernel_modules_loaded.md) | non | aucune | Modules noyau actuellement chargés. |
| [`inquisitor_kernel_modules_unexpected`](inquisitor_kernel_modules_unexpected.md) | **oui** | `InquisitorKernelModuleUnexpected` | Modules chargés absents de la baseline. |
| [`inquisitor_kernel_modules_missing`](inquisitor_kernel_modules_missing.md) | non | aucune | Modules de la baseline qui ne sont plus chargés. |
| [`inquisitor_kernel_modules_disabled`](inquisitor_kernel_modules_disabled.md) | non | aucune | 1 quand le chargement de nouveaux modules est désactivé. |
| [`inquisitor_kernel_taint`](inquisitor_kernel_taint.md) | non | aucune | Valeur brute de `/proc/sys/kernel/tainted`. |
| [`inquisitor_kernel_taint_bit`](inquisitor_kernel_taint_bit.md) | non | aucune | 1 par bit de taint documenté positionné. |
| [`inquisitor_kernel_taint_dangerous`](inquisitor_kernel_taint_dangerous.md) | **oui** | `InquisitorSecurityHardeningDrift` | Bits de taint de code forcé, hors arbre ou non signé. |
| [`inquisitor_kernel_sysctl_value`](inquisitor_kernel_sysctl_value.md) | non | aucune | Valeur actuelle d'un sysctl de sécurité surveillé. |
| [`inquisitor_kernel_sysctl_unexpected`](inquisitor_kernel_sysctl_unexpected.md) | **oui** | `InquisitorSecurityHardeningDrift` | Sysctl surveillés dont la valeur diffère de l'attendue. |
| [`inquisitor_kernel_sysctl_stricter`](inquisitor_kernel_sysctl_stricter.md) | non | aucune | Sysctl surveillés dont la valeur est plus stricte que l'attendue. |
| [`inquisitor_kernel_sysctl_unavailable`](inquisitor_kernel_sysctl_unavailable.md) | non | aucune | Sysctl surveillés qui n'ont pas pu être lus. |
| [`inquisitor_kernel_lsm_enabled`](inquisitor_kernel_lsm_enabled.md) | non | aucune | 1 par Linux Security Module actif. |
| [`inquisitor_kernel_lsm_missing`](inquisitor_kernel_lsm_missing.md) | **oui** | `InquisitorSecurityHardeningDrift` | LSM attendus absents du noyau en cours. |
| [`inquisitor_kernel_lsm_unavailable`](inquisitor_kernel_lsm_unavailable.md) | non | aucune | 1 quand la liste des LSM actifs est illisible. |
| [`inquisitor_kernel_apparmor_profiles`](inquisitor_kernel_apparmor_profiles.md) | non | aucune | Profils AppArmor connus du noyau. |
| [`inquisitor_kernel_apparmor_profiles_enforce`](inquisitor_kernel_apparmor_profiles_enforce.md) | non | aucune | Profils AppArmor en mode enforce. |
| [`inquisitor_kernel_apparmor_unavailable`](inquisitor_kernel_apparmor_unavailable.md) | non | aucune | 1 quand la liste des profils AppArmor est illisible. |
| [`inquisitor_kernel_selinux_enforce`](inquisitor_kernel_selinux_enforce.md) | non | aucune | Drapeau enforcing de SELinux. |
| [`inquisitor_kernel_lockdown_mode`](inquisitor_kernel_lockdown_mode.md) | non | aucune | 1 pour le mode de lockdown noyau actif. |
| [`inquisitor_kernel_lockdown_unavailable`](inquisitor_kernel_lockdown_unavailable.md) | non | aucune | 1 quand l'état du lockdown noyau est illisible. |
| [`inquisitor_kernel_preload_present`](inquisitor_kernel_preload_present.md) | non | aucune | 1 quand le fichier de préchargement existe. |
| [`inquisitor_kernel_preload_entries`](inquisitor_kernel_preload_entries.md) | **oui** | `InquisitorLoaderPreloadSet` | Bibliothèques forcées dans tous les processus. |
| [`inquisitor_kernel_bpf_pinned`](inquisitor_kernel_bpf_pinned.md) | non | aucune | Objets BPF épinglés dans le système de fichiers BPF. |
| [`inquisitor_kernel_bpf_pinned_truncated`](inquisitor_kernel_bpf_pinned_truncated.md) | non | aucune | 1 quand le comptage a atteint le plafond de parcours. |
| [`inquisitor_kernel_bpf_unexpected`](inquisitor_kernel_bpf_unexpected.md) | **oui** | `InquisitorAnomalyReported` | Objets BPF épinglés absents de la baseline. |
| [`inquisitor_kernel_bpf_missing`](inquisitor_kernel_bpf_missing.md) | non | aucune | Objets BPF épinglés de la baseline qui ont disparu. |
| [`inquisitor_kernel_kprobes_active`](inquisitor_kernel_kprobes_active.md) | non | aucune | Kprobes actuellement installées. |
| [`inquisitor_kernel_kprobes_unexpected`](inquisitor_kernel_kprobes_unexpected.md) | **oui** | `InquisitorAnomalyReported` | Kprobes installées absentes de la baseline. |
| [`inquisitor_kernel_kprobes_missing`](inquisitor_kernel_kprobes_missing.md) | non | aucune | Kprobes de la baseline qui ne sont plus installées. |
| [`inquisitor_kernel_kprobes_unavailable`](inquisitor_kernel_kprobes_unavailable.md) | non | aucune | 1 quand la liste des kprobes existe mais est illisible. |
| [`inquisitor_kernel_boot_id_changed`](inquisitor_kernel_boot_id_changed.md) | non | aucune | 1 quand l'identifiant de boot diffère de celui de la baseline. |
| [`inquisitor_kernel_uptime_seconds`](inquisitor_kernel_uptime_seconds.md) | non | aucune | Secondes écoulées depuis le démarrage du noyau. |

## Faux positifs connus

- **Un hôte qui route ou forwarde légitimement du trafic** fait échouer `net.ipv4.ip_forward=0` à chaque run. Réduisez `sysctl_expected` plutôt que de laisser une anomalie permanente.
- **Un hôte durci au-delà de la politique par défaut** ne produit plus d'anomalie sur les clés déclarées avec un opérateur : `kernel.yama.ptrace_scope=2` ou `kernel.kptr_restrict=2` satisfont `>=1` en étant plus durs, et sont comptés dans `sysctl_stricter`. Sur une clé déclarée en égalité stricte, en revanche, toute valeur différente reste un écart, y compris plus dure : c'est voulu, la rigueur n'étant pas monotone (`rp_filter` 1 est plus strict que 2, `suid_dumpable` 1 est plus laxiste que 2).
- **Un pilote tiers (DKMS, GPU propriétaire, VirtualBox)** positionne `proprietary_module` et souvent `out_of_tree_module` ou `unsigned_module`, donc `taint_dangerous` reste non nul en permanence. Le bit ne redescend jamais : il n'y a pas d'option pour le taire, c'est le seuil de la règle d'alerting qui doit en tenir compte.
- **Une mise à jour du noyau ou le chargement à la demande d'un module** (montage d'un système de fichiers exotique, branchement d'un périphérique) fait apparaître des modules absents de la baseline. Recapturez la baseline après l'opération : `inquisitor baseline --collector kernel`.
- **Un hôte sans AppArmor ni SELinux**, par exemple un conteneur, fait de `lsm_missing` une anomalie permanente : videz `expected_lsm`.
- **Un hôte qui utilise Cilium, systemd-oomd ou tout autre consommateur de BPF** voit ses pins varier au gré des redémarrages de service. `bpf_unexpected` reste alors bruyant tant que la baseline n'est pas recapturée.

## Voir aussi

- [Le guide d'alerting](../../ALERTING.md) : les règles, leur sévérité et la méthode de triage.
- [L'index de la documentation](../../README.md) : les autres collecteurs et le reste de l'agent.
