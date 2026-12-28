# Collecteur `process`

Le collecteur `process` attrape l'exécution suspecte pendant qu'elle tourne encore : un binaire déposé puis effacé, un ELF exécuté depuis un descripteur mémoire anonyme, un implant qui se renomme `kworker/0:3` pour se fondre dans `ps`, un débogueur attaché à un démon pour en voler les secrets. Chaque processus de `/proc` est lu une seule fois (`/proc/PID/status`, plus les liens `exe` et, pour les processus root, `cwd`), puis les enregistrements sont évalués. Seuls des compteurs agrégés en sortent : un label par PID ferait exploser la base de séries temporelles à la première fork bomb, donc le détail (PID, `comm`, cible du lien `exe`) part dans le journal au niveau `warning`, ou au niveau `info` quand la ligne décrit un fait d'exploitation et non un constat, comme pour `exe_replaced`. Ce collecteur ne tient aucune baseline : tout ce qu'il signale est évalué à partir de la configuration.

Tier : `fast`, unité `inquisitor@fast.service`, toutes les minutes. Section de configuration : `[process]`.

## Options

| Option | Défaut | Effet |
|---|---|---|
| `temp_dirs` | `/tmp, /dev/shm, /var/tmp` | Répertoires considérés comme temporaires. Utilisés pour `exe_in_temp`, où chaque entrée devient une valeur bornée du label `dir`, et pour le contrôle du répertoire de travail des processus root. |
| `temp_exec_allowed` | vide | Motifs glob désignant des exécutables situés dans un répertoire temporaire qu'un outil connu produit légitimement. Un chemin qui correspond est compté dans `exe_in_temp_allowed` au lieu de `exe_in_temp`. La comparaison est un `fnmatch`, donc `*` traverse aussi les séparateurs de répertoire : `/var/tmp/ansible-tmp-*/*` couvre n'importe quelle profondeur sous le répertoire. Les motifs sont plus larges qu'ils n'en ont l'air ; gardez-les spécifiques. |
| `allowed_exe_prefixes` | `/usr, /bin, /sbin, /opt, /snap, /srv` | Préfixes sous lesquels un binaire légitime est censé vivre. Tout le reste alimente `exe_unexpected_path`. |
| `home_prefixes` | `/home` | Préfixes des répertoires personnels, suspects comme répertoire de travail d'un processus root. |
| `exempt_admin_homes` | `true` | Le répertoire personnel d'un membre d'un groupe administratif cesse d'être suspect comme répertoire de travail d'un processus root : il est compté dans `root_cwd_allowed` au lieu de `root_cwd_suspicious`. Les groupes sont lus dans `sudo_groups`, section `[accounts]`, jamais recopiée ici : les deux collecteurs ne peuvent pas diverger sur qui est administrateur. Un répertoire temporaire étant jugé en premier, cette exemption ne désarme jamais `temp_dirs`. Sans effet si `home_prefixes` est vide. |
| `kernel_thread_names` | `kworker, ksoftirqd, kthreadd, migration, rcu_, kdevtmpfs, kcompactd, khugepaged, kswapd, kauditd, kblockd, irq/` | Préfixes de `comm` utilisés par de vrais threads noyau. |
| `ignore_tracers` | `gdb, strace, ltrace, lldb, perf, systemd-coredump` | Noms de `comm` des débogueurs et superviseurs autorisés à tracer un processus. |

## Métriques

| Métrique | Anomalie | Alerte | Ce qu'elle mesure |
|---|---|---|---|
| [`inquisitor_process_exe_deleted`](inquisitor_process_exe_deleted.md) | oui | `InquisitorDeletedBinaryRunning` (critical) | Processus dont l'exécutable a été supprimé du disque. |
| [`inquisitor_process_exe_replaced`](inquisitor_process_exe_replaced.md) | non | aucune | Processus tournant sur un ancien inode dont le chemin de l'exécutable existe encore. |
| [`inquisitor_process_memfd_exec`](inquisitor_process_memfd_exec.md) | oui | `InquisitorMemfdExecution` (critical) | Processus exécutés depuis un descripteur de fichier mémoire anonyme. |
| [`inquisitor_process_exe_in_temp`](inquisitor_process_exe_in_temp.md) | oui | `InquisitorAnomalyReported` (info) | Processus dont l'exécutable vit dans un répertoire temporaire, label `dir`. |
| [`inquisitor_process_exe_in_temp_allowed`](inquisitor_process_exe_in_temp_allowed.md) | non | aucune | Exécutions en répertoire temporaire exemptées par `temp_exec_allowed`, label `dir`. |
| [`inquisitor_process_exe_unexpected_path`](inquisitor_process_exe_unexpected_path.md) | oui | `InquisitorAnomalyReported` (info) | Processus dont l'exécutable vit hors des préfixes autorisés. |
| [`inquisitor_process_kernel_thread_impostor`](inquisitor_process_kernel_thread_impostor.md) | oui | `InquisitorAnomalyReported` (info) | Processus se faisant passer pour un thread noyau. |
| [`inquisitor_process_root_cwd_suspicious`](inquisitor_process_root_cwd_suspicious.md) | oui | `InquisitorAnomalyReported` (info) | Processus root travaillant depuis un répertoire temporaire ou personnel. |
| [`inquisitor_process_root_cwd_allowed`](inquisitor_process_root_cwd_allowed.md) | non | aucune | Processus root travaillant depuis le répertoire personnel d'un membre d'un groupe administratif. |
| [`inquisitor_process_traced_processes`](inquisitor_process_traced_processes.md) | oui | `InquisitorAnomalyReported` (info) | Processus tracés par un traceur inattendu. |
| [`inquisitor_process_setuid_escalated`](inquisitor_process_setuid_escalated.md) | non | aucune | Processus dont l'UID réel diffère d'un UID effectif de 0. |
| [`inquisitor_process_exe_unreadable`](inquisitor_process_exe_unreadable.md) | non | `InquisitorProcessVisibilityDegraded` (warning) | Processus dont le lien `exe` n'a pas pu être résolu. |
| [`inquisitor_process_processes_total`](inquisitor_process_processes_total.md) | non | `InquisitorProcessVisibilityDegraded` (warning), comme dénominateur | Processus en cours d'exécution. |
| [`inquisitor_process_processes_root`](inquisitor_process_processes_root.md) | non | aucune | Processus dont l'UID effectif vaut 0. |
| [`inquisitor_process_processes_zombie`](inquisitor_process_processes_zombie.md) | non | aucune | Processus à l'état zombie. |
| [`inquisitor_process_threads_total`](inquisitor_process_threads_total.md) | non | aucune | Threads, tous processus confondus. |

## Faux positifs connus

- **Une application installée hors gestionnaire de paquets** (typiquement `/data`, `/app`, un venv Python ou un binaire Go déployé à la main) est comptée dans `exe_unexpected_path` à chaque run. Ajoutez son préfixe à `allowed_exe_prefixes`.
- **Une mise à jour de paquet pendant qu'un démon tourne** laisse l'ancien inode délié : le processus est compté dans `exe_replaced`, qui ne porte ni drapeau d'anomalie ni alerte, puisque dpkg a reposé un fichier au même chemin. C'est un redémarrage à planifier, pas un constat. Redémarrez le service concerné, la série redescend. `exe_deleted`, lui, ne compte que les processus dont le chemin a entièrement disparu.
- **Un lanceur d'application qui utilise `memfd`** (certains runtimes et empaqueteurs auto-extractibles) alimente `memfd_exec` légitimement. Il n'y a pas d'option d'exclusion : le détail est dans le journal, à corréler avec le nom du processus.
- **Ansible avec un `become` vers un compte non privilégié** alimente `exe_in_temp` en permanence : faute de pouvoir utiliser son `remote_tmp` par défaut, Ansible repousse sa charge utile de module vers `/var/tmp`. Le premier correctif est côté Ansible, en pointant `remote_tmp` hors de `temp_dirs`. En dernier recours seulement, ajoutez le motif à `temp_exec_allowed`, par exemple `/var/tmp/ansible-tmp-*/*` : rétrécir l'outil vaut mieux qu'élargir la détection, car chaque motif ajouté est aussi un endroit où un attaquant peut choisir d'atterrir.
- **Un administrateur qui laisse un `sudo` ou un shell root ouvert dans son répertoire personnel** est exempté par défaut : son home est compté dans `root_cwd_allowed`. Si la série `root_cwd_suspicious` monte quand même, le compte n'est membre d'aucun groupe de `sudo_groups`, ou `exempt_admin_homes` vaut `false`. Sur un hôte où aucun compte administratif n'a de home sous `/home`, videz `home_prefixes`. Ne touchez pas à `temp_dirs` pour ce cas : la même option borne `exe_in_temp`, et un shell root dans `/tmp` reste un constat à expliquer.
- **Un agent sans `CAP_SYS_PTRACE`** fait monter `exe_unreadable` au lieu de produire des constats : la règle `InquisitorProcessVisibilityDegraded` existe précisément pour distinguer les deux.

## Voir aussi

- [Le guide d'alerting](../../ALERTING.md), section [« Trouver l'origine d'un constat »](../../ALERTING.md#trouver-lorigine-dun-constat)
- [L'index de la documentation](../../README.md)
