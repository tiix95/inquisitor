# Ce que chaque collecteur vérifie

Référence détaillée des contrôles effectués par les neuf collecteurs d'Inquisitor : ce qui est lu, ce qui est considéré comme anormal, et pourquoi un attaquant déclencherait le signal.

Ce document est le complément de [METRICS.md](METRICS.md), qui est le catalogue métrique par métrique (noms, labels, drapeau d'anomalie). Les noms de métriques cités ici le sont pour relier un contrôle à sa série ; le tableau complet d'une métrique reste dans METRICS.md.

## Ce qu'est un collecteur

Un collecteur est une sonde autonome : elle déclare un nom, qui est à la fois son espace de noms métrique et le nom de son fichier `.prom`, le tier auquel elle appartient, les valeurs par défaut de ses options, et elle produit des échantillons. Elle n'écrit aucun fichier, ne modifie jamais la baseline sur disque et ne formate jamais le texte Prometheus. Les métriques sont nommées `inquisitor_<collecteur>_<métrique>` : une métrique produite dans `kernel.py` sous le nom `modules_loaded` est exposée comme `inquisitor_kernel_modules_loaded`. Presque toutes sont des gauges ; les deux seuls counters sont `inquisitor_fail2ban_jail_banned_total` et `inquisitor_fail2ban_jail_failed_total`.

### Les trois cadences

| Tier | Intervalle | Collecteurs | Ce que la cadence autorise |
|---|---|---|---|
| `fast` | 1 minute | `kernel`, `network`, `process` | Lectures de `/proc` et `/sys`, deux commandes au plus, run sous la seconde |
| `slow` | 5 minutes | `accounts`, `fail2ban`, `logs`, `persistence` | Commandes externes (`getent`, `journalctl`, `systemctl`, `fail2ban-client`) et hachage de quelques centaines de fichiers |
| `daily` | quotidien | `fim`, `packages` | Parcours du système de fichiers et `dpkg -V`, qui se comptent en minutes de lecture disque |

Le découpage suit le coût du collecteur, pas l'importance du signal.

### Le principe de baseline

La baseline est ce à quoi l'hôte ressemblait quand il était digne de confiance. Un contrôle qui a besoin d'elle reste **muet** tant que `inquisitor baseline` n'a pas été exécuté : au premier run, chaque entrée paraîtrait nouvelle. Pendant un run de collecte, un collecteur ne fait que *préparer* ses observations (`diff_set` et `diff_value` les mettent de côté) ; seule la sous-commande `baseline` les écrit sur disque.

Deux formes de comparaison :

- `diff_set(clé, entrées)` compare un ensemble courant à l'ensemble enregistré et renvoie `added`, `removed` et `known`. Quand `known` est faux, le collecteur n'émet rien.
- `diff_value(clé, valeur)` compare un scalaire, le plus souvent une empreinte SHA-256, et renvoie `None` tant que rien n'a été enregistré.

Le contenu d'un fichier est suivi par une entrée `chemin:empreinte`, de sorte qu'une modification apparaît comme une entrée nouvelle. Au-delà d'une taille limite (`max_hash_bytes`, 4 Mio par défaut), l'entrée devient `chemin:taille:mtime` : un noyau de plusieurs dizaines de mégaoctets n'est jamais lu jusqu'au dernier octet dans un tier `slow`.

Deux collecteurs s'écartent de la règle du silence et publient `0` au lieu de ne rien émettre tant qu'aucune baseline n'existe : `fim` (`files_mismatch_total`, `files_missing`, `suid_unexpected`, `suid_missing`, `immutable_changed`) et `packages` (`packages_unexpected`, `packages_removed`, `sources_changed`). C'est le comportement du code, signalé ici parce qu'il diffère des six autres.

### Le drapeau d'anomalie

Une métrique marquée anomalie dans le code voit sa valeur sommée dans `inquisitor_collector_anomalies{collector,tier}`. C'est la porte d'entrée de l'alerting de premier niveau : une règle sur cette seule série suffit à ne jamais rester aveugle. Une anomalie est un constat sur l'hôte, jamais une panne de l'agent : un collecteur dégradé l'annonce par `inquisitor_<collecteur>_tool_unavailable{tool=...}` ou par une métrique `*_unavailable` dédiée, sans drapeau d'anomalie.

## Vue d'ensemble

| Collecteur | Tier | Périmètre |
|---|---|---|
| [`kernel`](#kernel) | `fast` | De quoi le noyau est fait en ce moment : modules, taint, sysctl de sécurité, LSM, lockdown, hooks userland |
| [`process`](#process) | `fast` | Exécution suspecte pendant qu'elle tourne encore : binaire supprimé, mémoire anonyme, faux thread noyau, traçage |
| [`network`](#network) | `fast` | Surface joignable de l'hôte et chemin que prennent les paquets pour en sortir |
| [`accounts`](#accounts) | `slow` | Identité : base des comptes, clés SSH, droits sudo, fenêtre d'authentification, sessions ouvertes |
| [`fail2ban`](#fail2ban) | `slow` | Santé de la contre-mesure anti-force-brute : service, serveur, jails, configuration effective, base de bannissements |
| [`logs`](#logs) | `slow` | Intégrité de la machinerie qui enregistre les preuves, jamais les preuves elles-mêmes |
| [`persistence`](#persistence) | `slow` | Tous les endroits depuis lesquels du code peut redémarrer |
| [`fim`](#fim) | `daily` | Empreintes des fichiers de configuration critiques et permissions dangereuses du système de fichiers |
| [`packages`](#packages) | `daily` | Provenance : ce que dpkg sait, ce qu'il ignore, et ce qui est en attente |

---

## kernel

Le collecteur `kernel` surveille de quoi le noyau est fait **en ce moment** : les modules qu'il a chargés, le taint qu'il a accumulé, les sysctl de sécurité qu'il applique, les LSM qu'il fait tourner, et les quelques hooks userland qu'un rootkit doit toucher pour survivre à un redémarrage. L'attaque visée est l'implantation en espace noyau ou à la frontière noyau/userland : un module LKM inséré, une sonde kprobe posée sur un appel système, un programme BPF épinglé, une bibliothèque forcée dans tous les processus par le chargeur dynamique. Tout est lu dans `/proc` et `/sys` : aucun binaire externe, aucun parcours de système de fichiers, aucun hachage de gros fichier, donc le run entier tient largement sous la seconde.

Les sysctl de sécurité listés dans `sysctl_expected` appartiennent à ce collecteur et à lui seul, y compris les `net.*` : le collecteur `network` ne les duplique pas.

### Ce qui est vérifié

- **Inventaire des modules chargés.** Lu : le premier champ de chaque ligne de `/proc/modules`. Anormal : un module présent dans l'hôte mais absent de la baseline (`inquisitor_kernel_modules_unexpected`, anomalie) ; un module de la baseline qui a disparu est compté séparément (`inquisitor_kernel_modules_missing`, sans anomalie). Pourquoi : charger un LKM est la voie la plus directe vers un rootkit noyau, qui peut dès lors mentir à tout ce que lit l'agent. Le total brut reste exposé dans `inquisitor_kernel_modules_loaded`.
- **Chargement de modules encore autorisé.** Lu : `/proc/sys/kernel/modules_disabled`. Exposé tel quel dans `inquisitor_kernel_modules_disabled` ; la valeur 1 signifie qu'aucun module supplémentaire ne peut être chargé. Pourquoi : un hôte qui verrouille le chargement de modules après le boot ferme la porte ci-dessus ; un retour à 0 signifie un redémarrage ou une reconfiguration.
- **Valeur brute du taint.** Lu : `/proc/sys/kernel/tainted`, exposé dans `inquisitor_kernel_taint`. Pourquoi : le noyau y enregistre définitivement tout ce qu'il a accepté d'anormal depuis le boot ; la valeur ne redescend jamais.
- **Décodage des bits de taint.** Chacun des 19 bits documentés est exposé comme `inquisitor_kernel_taint_bit{bit="..."}` avec une valeur de label fermée par construction (`proprietary_module`, `forced_module`, `cpu_out_of_spec`, `forced_rmmod`, `machine_check`, `bad_page`, `user`, `oops`, `acpi_overridden`, `warning`, `staging_driver`, `firmware_workaround`, `out_of_tree_module`, `unsigned_module`, `soft_lockup`, `livepatch`, `auxiliary`, `randstruct`, `test`).
- **Taint dangereux.** Anormal : les bits 1 (`forced_module`), 12 (`out_of_tree_module`) et 13 (`unsigned_module`) décrivent du code que le noyau n'aurait jamais dû accepter ; leur nombre alimente `inquisitor_kernel_taint_dangerous` (anomalie). Pourquoi : c'est la trace que laisse un module non signé ou forcé, c'est-à-dire exactement ce qu'une insertion hostile produit.
- **Sysctl de sécurité.** Lu : pour chaque entrée `clé=valeur` de `sysctl_expected`, le fichier `/proc/sys/<clé avec les points changés en slashs>`. Le binaire `sysctl` n'est jamais invoqué, et une clé qui ne correspond pas à `^[a-z0-9][a-z0-9_.-]*$` ou qui contient `..` est ignorée, ce qui empêche un fichier de configuration hostile de sortir de `/proc/sys`. Anormal : une valeur différente de celle attendue (`inquisitor_kernel_sysctl_unexpected`, anomalie) ; une clé illisible est comptée à part dans `inquisitor_kernel_sysctl_unavailable`. Chaque valeur qui s'analyse comme un entier décimal unique est aussi exposée dans `inquisitor_kernel_sysctl_value{key=...}`. Pourquoi : désactiver `kernel.yama.ptrace_scope` ou activer `net.ipv4.ip_forward` sont des préparatifs classiques d'injection dans un processus ou de rebond réseau.
- **LSM actifs.** Lu : `/sys/kernel/security/lsm`. Chaque module actif donne `inquisitor_kernel_lsm_enabled{lsm=...}`. Anormal : un LSM de `expected_lsm` absent de la liste (`inquisitor_kernel_lsm_missing`, anomalie). Fichier illisible : `inquisitor_kernel_lsm_unavailable` vaut 1 et `lsm_missing` n'est pas émis. Pourquoi : désactiver AppArmor au boot supprime le confinement de tous les services d'un coup.
- **Profils AppArmor.** Lu : `/sys/kernel/security/apparmor/profiles`, seulement si le fichier existe. Exposés : `inquisitor_kernel_apparmor_profiles` (lignes non vides) et `inquisitor_kernel_apparmor_profiles_enforce` (lignes se terminant par `(enforce)`). Illisible : `inquisitor_kernel_apparmor_unavailable`. Pourquoi : basculer un profil d'`enforce` à `complain` lève le confinement sans désactiver le LSM, donc sans changer la métrique précédente.
- **SELinux.** Lu : `/sys/fs/selinux/enforce`, exposé tel quel dans `inquisitor_kernel_selinux_enforce` quand selinuxfs est monté.
- **Mode lockdown.** Lu : `/sys/kernel/security/lockdown`, dont le mode actif est le jeton entre crochets. Exposé : `inquisitor_kernel_lockdown_mode{mode="none|integrity|confidentiality"}`, une série par mode, à 1 pour le mode actif. Illisible ou mode non reconnu : `inquisitor_kernel_lockdown_unavailable`. Pourquoi : le lockdown est ce qui empêche un root d'écrire dans la mémoire du noyau ; `none` signifie que la frontière root/noyau n'existe pas.
- **Préchargement du chargeur dynamique.** Lu : le fichier désigné par `preload_path`, `/etc/ld.so.preload` par défaut, uniquement si le chemin est absolu. Exposés : `inquisitor_kernel_preload_present` (0 quand le fichier n'existe pas) et `inquisitor_kernel_preload_entries` (anomalie), le nombre de lignes non vides. Anormal : toute entrée, sur un hôte sain ce fichier est vide ou absent. Pourquoi : c'est le rootkit userland classique, une bibliothèque injectée dans **chaque** processus, capable de filtrer les appels à `readdir` pour masquer des fichiers et des PID.
- **Objets BPF épinglés.** Lu : parcours en largeur borné de `bpf_pin_dir` (`/sys/fs/bpf`), profondeur maximale 4 et plafond `bpf_max_entries`. Exposés : `inquisitor_kernel_bpf_pinned`, `inquisitor_kernel_bpf_pinned_truncated` quand le plafond est atteint, et la comparaison à la baseline (`inquisitor_kernel_bpf_unexpected`, anomalie ; `inquisitor_kernel_bpf_missing`). Pourquoi : un programme BPF épinglé survit au processus qui l'a chargé et peut lire ou réécrire du trafic et des appels système sans aucun module.
- **Kprobes installées.** Lu : le fichier `kprobes_path` (`/sys/kernel/debug/kprobes/list`), seulement s'il existe ; le troisième champ de chaque ligne est le symbole sondé. Exposés : `inquisitor_kernel_kprobes_active`, la comparaison à la baseline (`inquisitor_kernel_kprobes_unexpected`, anomalie ; `inquisitor_kernel_kprobes_missing`), et `inquisitor_kernel_kprobes_unavailable` quand le fichier existe mais n'est pas lisible. Pourquoi : une kprobe détourne un symbole noyau arbitraire sans charger de module ni tainter le noyau.
- **Identité de boot et uptime.** Lu : `/proc/sys/kernel/random/boot_id`, dont seule l'empreinte SHA-256 est comparée à la baseline (`inquisitor_kernel_boot_id_changed`), et `/proc/uptime` (`inquisitor_kernel_uptime_seconds`). Un redémarrage n'est pas une anomalie en soi, et aucune de ces deux séries ne porte le drapeau : c'est la règle d'alerting qui corrèle un identifiant de boot changé avec un uptime court et avec la fenêtre de changement prévue.

### Options

| Option | Défaut | Effet |
|---|---|---|
| `sysctl_expected` | `kernel.yama.ptrace_scope=1, kernel.kptr_restrict=1, kernel.dmesg_restrict=1, kernel.unprivileged_bpf_disabled=1, kernel.kexec_load_disabled=1, net.ipv4.ip_forward=0, net.ipv4.conf.all.rp_filter=1, net.ipv4.conf.all.accept_redirects=0, net.ipv4.conf.all.send_redirects=0, fs.protected_hardlinks=1, fs.protected_symlinks=1, fs.suid_dumpable=0` | Paires `clé=valeur` séparées par des virgules. Chaque clé est lue dans `/proc/sys` ; un écart alimente `sysctl_unexpected`. |
| `expected_lsm` | `apparmor` | Liste des LSM qui doivent apparaître dans `/sys/kernel/security/lsm`. Un manquant alimente `lsm_missing`. |
| `bpf_pin_dir` | `/sys/fs/bpf` | Point de montage du pseudo-système de fichiers BPF, parcouru en largeur pour compter les objets épinglés. |
| `bpf_max_entries` | `2000` | Plafond strict du nombre de pins comptés, pour qu'un bpffs hostile ou énorme ne transforme jamais ce collecteur en parcours de système de fichiers. |
| `preload_path` | `/etc/ld.so.preload` | Chemin du fichier de préchargement du chargeur dynamique. |
| `kprobes_path` | `/sys/kernel/debug/kprobes/list` | Chemin de la liste des kprobes actives, lisible seulement en root et seulement si debugfs est monté. |

### Faux positifs connus

- **Un hôte qui route ou forwarde légitimement du trafic** fait échouer `net.ipv4.ip_forward=0` à chaque run. Réduisez `sysctl_expected` plutôt que de laisser une anomalie permanente.
- **Un pilote tiers (DKMS, GPU propriétaire, VirtualBox)** positionne `proprietary_module` et souvent `out_of_tree_module` ou `unsigned_module`, donc `taint_dangerous` reste non nul en permanence. Le bit ne redescend jamais : il n'y a pas d'option pour le taire, c'est le seuil de la règle d'alerting qui doit en tenir compte.
- **Une mise à jour du noyau ou le chargement à la demande d'un module** (montage d'un système de fichiers exotique, branchement d'un périphérique) fait apparaître des modules absents de la baseline. Recapturez la baseline après l'opération : `inquisitor baseline --collector kernel`.
- **Un hôte sans AppArmor ni SELinux**, par exemple un conteneur, fait de `lsm_missing` une anomalie permanente : videz `expected_lsm`.
- **Un hôte qui utilise Cilium, systemd-oomd ou tout autre consommateur de BPF** voit ses pins varier au gré des redémarrages de service. `bpf_unexpected` reste alors bruyant tant que la baseline n'est pas recapturée.

---

## process

Le collecteur `process` attrape l'exécution suspecte **pendant qu'elle tourne encore**. Chaque processus de `/proc` est lu une seule fois dans un petit enregistrement (`/proc/PID/status`, plus les liens `exe` et, pour les processus root, `cwd`), puis les enregistrements sont évalués. L'attaque visée est la charge utile en cours : un binaire déposé puis effacé, un ELF exécuté depuis un descripteur mémoire anonyme pour ne jamais toucher le disque, un implant qui se renomme `kworker/0:3` pour se fondre dans `ps`, un débogueur attaché à un démon pour en voler les secrets.

Seuls des compteurs agrégés sortent de ce collecteur : un label par PID ferait exploser la base de séries temporelles à la première fork bomb, donc chaque détail part dans le journal au niveau `warning`, avec le PID, le `comm` et la cible du lien `exe`. Ce collecteur ne tient **aucune baseline** : tout ce qu'il signale est évalué à partir de la configuration.

### Ce qui est vérifié

- **Binaire supprimé du disque.** Lu : le lien `/proc/PID/exe`, que le noyau suffixe par ` (deleted)` quand le fichier a été délié. Anormal : tout processus dans ce cas (`inquisitor_process_exe_deleted`, anomalie). Pourquoi : déposer un binaire, le lancer, puis l'effacer est la routine de base pour qu'une analyse post-mortem du disque ne trouve rien.
- **Exécution depuis la mémoire.** Lu : le même lien, en y cherchant le marqueur `memfd:`. Anormal : tout processus dans ce cas (`inquisitor_process_memfd_exec`, anomalie). Pourquoi : `memfd_create` plus `execveat` permet d'exécuter sans jamais écrire sur le disque. Les deux compteurs sont disjoints par construction : le noyau marque aussi un fichier mémoire comme supprimé, et `exe_deleted` l'exclut explicitement.
- **Binaire dans un répertoire temporaire.** Lu : le chemin de l'exécutable, comparé aux préfixes de `temp_dirs`. Anormal : `inquisitor_process_exe_in_temp{dir=...}` (anomalie), une série par entrée de `temp_dirs`, donc un label borné par la configuration. Pourquoi : `/tmp` et `/dev/shm` sont inscriptibles par tous, c'est là qu'atterrit une charge utile téléchargée. Un chemin d'exécutable qui correspond à l'un des motifs glob de `temp_exec_allowed`, vide par défaut, est compté dans `inquisitor_process_exe_in_temp_allowed{dir=...}` (sans anomalie) au lieu de `exe_in_temp`, et n'est plus journalisé en `warning`. Les deux séries sont émises pour chaque entrée de `temp_dirs`, même à zéro : une exécution exemptée reste donc observable, et une variation anormale de la série tolérée se voit encore par taux de variation, là où une exemption silencieuse serait un angle mort.
- **Binaire hors des préfixes autorisés.** Lu : le même chemin, comparé à `allowed_exe_prefixes`, seulement quand il n'est ni en mémoire ni dans un répertoire temporaire. Anormal : `inquisitor_process_exe_unexpected_path` (anomalie). Pourquoi : un binaire légitime vient de l'arborescence empaquetée ; ailleurs, il n'a été installé par personne.
- **Faux thread noyau.** Lu : le champ `Name` de `/proc/PID/status`, comparé aux préfixes de `kernel_thread_names`, plus le lien `exe` et le `PPid`. Anormal : un processus qui porte un nom de thread noyau tout en ayant un lien `exe` résolvable, ou qui ne descend pas du PID 2 (`inquisitor_process_kernel_thread_impostor`, anomalie). Pourquoi : un vrai thread noyau n'a aucun exécutable à montrer et descend de `kthreadd` ; se nommer `kworker/u8:2` est le camouflage le plus courant dans une sortie de `ps`.
- **Répertoire de travail suspect d'un processus root.** Lu : le lien `/proc/PID/cwd`, résolu uniquement pour les processus d'UID effectif 0 et seulement si `temp_dirs` ou `home_prefixes` est non vide. Anormal : un cwd sous `temp_dirs` ou `home_prefixes` (`inquisitor_process_root_cwd_suspicious`, anomalie). Pourquoi : un shell root dont le répertoire courant est `/tmp` est la signature d'une session interactive d'attaquant, pas d'un démon.
- **Traçage inattendu.** Lu : le champ `TracerPid` de `/proc/PID/status`, puis le `comm` du traceur dans la table déjà construite. Anormal : un traceur dont le `comm` n'est pas dans `ignore_tracers` (`inquisitor_process_traced_processes`, anomalie). Pourquoi : `ptrace` sur un démon permet d'en lire la mémoire, d'y injecter du code et d'en extraire les clés.
- **Élévation de privilège en cours.** Lu : le champ `Uid` de `/proc/PID/status`. Exposé : `inquisitor_process_setuid_escalated`, les processus d'UID effectif 0 dont l'UID réel diffère. Sans drapeau d'anomalie : `sudo` et tout binaire setuid légitime produisent exactement ce motif.
- **Visibilité de l'agent.** Lu : l'échec en `PermissionError` de la lecture du lien `exe`. Exposé : `inquisitor_process_exe_unreadable`, sans anomalie. Pourquoi : c'est un indicateur de capacités insuffisantes de l'agent, pas de compromission ; une valeur élevée signifie que les contrôles sur `exe` ci-dessus ne voient presque rien.
- **Inventaire.** Exposés sans jugement : `inquisitor_process_processes_total`, `inquisitor_process_processes_root`, `inquisitor_process_processes_zombie` (état `Z`) et `inquisitor_process_threads_total` (somme du champ `Threads`).

### Options

| Option | Défaut | Effet |
|---|---|---|
| `temp_dirs` | `/tmp, /dev/shm, /var/tmp` | Répertoires considérés comme temporaires. Utilisés pour `exe_in_temp`, où chaque entrée devient une valeur bornée du label `dir`, et pour le contrôle du répertoire de travail des processus root. |
| `temp_exec_allowed` | vide | Motifs glob désignant des exécutables situés dans un répertoire temporaire qu'un outil connu produit légitimement. Un chemin qui correspond est compté dans `exe_in_temp_allowed` au lieu de `exe_in_temp`. La comparaison est un `fnmatch`, donc `*` traverse aussi les séparateurs de répertoire : `/var/tmp/ansible-tmp-*/*` couvre n'importe quelle profondeur sous le répertoire, pas seulement ses enfants directs. Les motifs sont plus larges qu'ils n'en ont l'air ; gardez-les spécifiques. |
| `allowed_exe_prefixes` | `/usr, /bin, /sbin, /opt, /snap, /srv` | Préfixes sous lesquels un binaire légitime est censé vivre. Tout le reste alimente `exe_unexpected_path`. |
| `home_prefixes` | `/home` | Préfixes des répertoires personnels, suspects comme répertoire de travail d'un processus root. |
| `kernel_thread_names` | `kworker, ksoftirqd, kthreadd, migration, rcu_, kdevtmpfs, kcompactd, khugepaged, kswapd, kauditd, kblockd, irq/` | Préfixes de `comm` utilisés par de vrais threads noyau. |
| `ignore_tracers` | `gdb, strace, ltrace, lldb, perf, systemd-coredump` | Noms de `comm` des débogueurs et superviseurs autorisés à tracer un processus. |

### Faux positifs connus

- **Une application installée hors gestionnaire de paquets** (`/usr/local` mis à part, qui est sous `/usr`, mais typiquement `/data`, `/app`, un venv Python ou un binaire Go déployé à la main) est comptée dans `exe_unexpected_path` à chaque run. Ajoutez son préfixe à `allowed_exe_prefixes`.
- **Une mise à jour de paquet pendant qu'un démon tourne** laisse l'ancien inode délié : le processus apparaît dans `exe_deleted` jusqu'à son redémarrage. C'est le faux positif le plus fréquent de ce collecteur ; aucune option ne le filtre, il se résorbe au redémarrage du service.
- **Un lanceur d'application qui utilise `memfd`** (certains runtimes et empaqueteurs auto-extractibles) alimente `memfd_exec` légitimement. Il n'y a pas d'option d'exclusion : le détail est dans le journal, à corréler avec le nom du processus.
- **Ansible avec un `become` vers un compte non privilégié** alimente `exe_in_temp` en permanence : faute de pouvoir utiliser son `remote_tmp` par défaut (`~/.ansible/tmp`), Ansible repousse sa charge utile de module vers `/var/tmp`, qui fait partie de `temp_dirs`, et les processus qui en découlent exécutent donc bien un binaire depuis un répertoire temporaire. Le premier correctif est côté Ansible : pointez `remote_tmp` vers un chemin hors de `temp_dirs`, le contrôle reste alors intact. En dernier recours seulement, ajoutez le motif correspondant à `temp_exec_allowed`, par exemple `/var/tmp/ansible-tmp-*/*` : un binaire exécuté depuis `/var/tmp/ansible-tmp-<horodatage>-<pid>-<aléa>/AnsiballZ_setup` passe dans `exe_in_temp_allowed`, tandis qu'un binaire exécuté depuis `/var/tmp/.hidden/payload` reste compté dans `exe_in_temp` et continue de lever une anomalie. Le compromis est à énoncer clairement : rétrécir l'outil vaut mieux qu'élargir la détection, parce que chaque motif ajouté ici est aussi un endroit où un attaquant peut choisir d'atterrir.
- **Un administrateur connecté en root et travaillant dans `/home` ou `/tmp`** alimente `root_cwd_suspicious`. Réduisez `temp_dirs` ou `home_prefixes` si cet usage est la norme sur l'hôte.
- **Un agent sans `CAP_SYS_PTRACE`** fait monter `exe_unreadable` au lieu de produire des constats : la règle `InquisitorProcessVisibilityDegraded` existe précisément pour distinguer les deux.

---

## network

Le collecteur `network` surveille la surface joignable de l'hôte et le chemin que prennent les paquets pour en sortir. L'attaque visée est l'exposition : une porte dérobée qui écoute un port, une interface mise en mode promiscuous pour capturer le trafic, un pare-feu vidé, une route par défaut ou une MAC de passerelle détournée pour faire passer le trafic par une machine tierce.

Les tunables noyau (`ip_forward`, `rp_filter`...) appartiennent au collecteur `kernel` et les empreintes de fichiers de configuration à `fim` ; le seul état lu ici qui ne soit ni une socket ni un lien est le ruleset nftables, qui vit dans le noyau et non dans un fichier.

### Ce qui est vérifié

- **Sockets en écoute.** Lu : `ss -H -lntup`, dont le cinquième champ donne l'adresse locale. Quand `ss` n'est pas utilisable, repli sur `/proc/net/tcp`, `/proc/net/tcp6` (état `0A`, soit `TCP_LISTEN`), `/proc/net/udp` et `/proc/net/udp6` (état `07`, une socket datagramme non connectée, faute d'état d'écoute pour UDP). Exposé : `inquisitor_network_listen_sockets{proto="tcp|udp"}`. Pourquoi : c'est l'inventaire de ce à quoi un attaquant peut se connecter.
- **Écoute sur toutes les adresses.** Anormal, sans drapeau : `inquisitor_network_listen_wildcard` compte les endpoints liés à `0.0.0.0`, `::`, `*`, `[::]` ou à une adresse vide. Pourquoi : un service prévu pour `127.0.0.1` et lié à `0.0.0.0` est joignable depuis le réseau.
- **Endpoints inattendus.** Comparé à `allowed_listen_ports` quand l'option est renseignée, à la baseline sinon. L'identité d'un endpoint est `proto/port` : l'adresse n'en fait pas partie. Une entrée autorisée s'écrit `tcp/22` ou, en port nu, `22` pour n'importe quel protocole. Anormal : `inquisitor_network_listen_unexpected` (anomalie) ; les endpoints attendus qui n'écoutent plus vont dans `inquisitor_network_listen_missing`, sans anomalie. Pourquoi : un port qui s'ouvre sans changement de configuration est une porte dérobée ou un service lancé par l'attaquant. Renseigner `allowed_listen_ports` rend ce contrôle utile **sans** capturer de baseline au préalable.
- **Connexions établies.** Lu : `/proc/net/tcp` et `/proc/net/tcp6`, état `01` (`ESTABLISHED`). Exposés : `inquisitor_network_established_total` et `inquisitor_network_established_public`, qui ne compte que les pairs routables hors du site (ni privé, ni loopback, ni link-local, ni multicast, ni réservé). Aucune anomalie : c'est de la matière à corrélation. Pourquoi : un canal de commande sortant vers une adresse publique depuis un hôte qui n'est pas censé en avoir est le signal recherché.
- **Inventaire des interfaces.** Lu : les entrées de `/sys/class/net`. Exposés : `inquisitor_network_interfaces_total` et la comparaison à la baseline (`inquisitor_network_interfaces_unexpected`, anomalie ; `inquisitor_network_interfaces_missing`). Pourquoi : une interface nouvelle est un tunnel (WireGuard, GRE, TUN) monté pour sortir du périmètre.
- **Mode promiscuous.** Lu : `/sys/class/net/<iface>/flags`, bit `IFF_PROMISC` (`0x100`). Anormal : toute interface concernée (`inquisitor_network_promiscuous_interfaces`, anomalie). Pourquoi : c'est ce que pose un sniffer pour capturer le trafic qui ne lui est pas destiné.
- **Forme du ruleset nftables.** Lu : `nft -j list ruleset`. Exposés : `inquisitor_network_firewall_rules`, le nombre d'objets portant une clé `rule`, et `inquisitor_network_firewall_input_policy_accept`, le nombre de chaînes de type `filter` accrochées au hook `input` dont la politique est `accept`. Pourquoi : une politique d'entrée en `accept` rend toute règle de blocage contournable par un port non couvert.
- **Entrées des sets alimentés à l'exécution.** Lu : les objets `set` du même JSON portant `flags dynamic`, `flags timeout` ou une clé `timeout`, dont les `elem` sont comptés. Exposé : `inquisitor_network_firewall_set_elements`, **sans drapeau d'anomalie** — un bannissement, c'est fail2ban qui fait son travail, pas un incident. Pourquoi : la série garde la visibilité sur l'activité de bannissement, par taux de variation plutôt que par présence ; une flambée soudaine comme une chute à zéro parce que le démon a été réduit au silence restent alertables.
- **Changement du ruleset.** Comparé à la baseline : l'empreinte SHA-256 du JSON **normalisé** des objets hors `metainfo`, sérialisé avec les clés triées. Anormal : `inquisitor_network_firewall_ruleset_changed` (anomalie). La normalisation existe pour que l'empreinte réponde à « le filtrage a-t-il changé » et non à « un paquet est-il arrivé » ; sans elle, `firewall_ruleset_changed` restait collé à 1 dès le premier bannissement suivant la capture de la baseline, ce qui équivaut à n'avoir aucun contrôle. Quatre catégories sont neutralisées :
  - `metainfo`, qui porte la version de `nft` : elle change à la mise à jour du paquet sans qu'une seule règle bouge — une alerte qui appartient au collecteur `packages` ;
  - `counter.packets`, `counter.bytes` et `quota.used`, remis à 0 : ils avancent avec le trafic, pas avec la politique ;
  - les `handle` de règles, de tables et de sets, retirés : un `nft -f` réécrit un ruleset identique sous de nouveaux numéros ;
  - les `elem` des sets **runtime** uniquement, c'est-à-dire ceux portant `flags dynamic` ou `flags timeout` : c'est la forme qu'utilisent fail2ban, sshguard et `nft add element`.

  Un set **statique**, typiquement une allowlist d'adresses d'administration, garde ses éléments dans l'empreinte : en retirer une *est* un changement de politique. La structure, elle, reste hachée dans tous les cas, donc une règle ajoutée, une politique basculée ou un set statique nouveau sont toujours détectés.
- **Table ARP.** Lu : `/proc/net/arp`. Exposé sans jugement : `inquisitor_network_arp_entries`.
- **Route par défaut.** Lu : `/proc/net/route`, la ligne dont la destination est `00000000` et dont les flags portent `RTF_GATEWAY` (`0x0002`). Exposés : `inquisitor_network_default_route_present` et, comparé à la baseline sous la forme `interface via passerelle`, `inquisitor_network_default_route_changed` (anomalie). Pourquoi : rediriger la route par défaut fait transiter tout le trafic sortant par une machine choisie par l'attaquant.
- **MAC de la passerelle.** Lu : l'entrée ARP correspondant à l'adresse de la passerelle. Anormal : une MAC différente de celle de la baseline (`inquisitor_network_gateway_mac_changed`, anomalie). Pourquoi : c'est la signature d'une usurpation ARP, où la passerelle légitime est remplacée sans que la route change.

### Options

| Option | Défaut | Effet |
|---|---|---|
| `allowed_listen_ports` | (vide) | Liste des endpoints attendus, en `proto/port` (`tcp/22`) ou en port nu pour n'importe quel protocole. Renseignée, elle prime sur la baseline pour `listen_unexpected` et `listen_missing` ; vide, c'est la baseline capturée qui sert de référence. |
| `command_timeout` | `5` | Secondes accordées à `ss` et à `nft`. Ce collecteur tourne chaque minute avec un budget sous la seconde : il ne doit pas hériter du délai généreux par défaut de `run_command`. |

### Faux positifs connus

- **Un port éphémère en écoute** (un service qui se lie à un port haut variable, certains clients NFS ou RPC) apparaît dans `listen_unexpected` à chaque changement. Listez les ports réellement attendus dans `allowed_listen_ports`, ce qui remplace la comparaison à la baseline par une règle explicite.
- **Une interface de conteneur ou de VM** (`veth*`, `docker0`, `cni*`, `tap*`) apparaît et disparaît au gré des démarrages : `interfaces_unexpected` suit ce mouvement. Il n'y a pas d'option de filtre ; recapturez la baseline une fois l'hôte dans son état de service nominal.
- **Toute modification légitime du pare-feu** met `firewall_ruleset_changed` à 1 jusqu'à la recapture de la baseline. C'est voulu : c'est précisément ce qui empêche qu'un changement hostile redevienne la normale au scrape suivant. En revanche, un bannissement ou un débannissement fail2ban, des compteurs qui avancent, un rechargement qui renumérote les handles et une mise à jour du paquet `nftables` laissent désormais l'empreinte stable, grâce à la normalisation décrite ci-dessus.
- **Un changement de passerelle côté réseau** (bascule VRRP, remplacement d'un routeur) déclenche `gateway_mac_changed` exactement comme une usurpation ARP. La métrique ne sait pas distinguer les deux : c'est la corrélation avec la fenêtre de changement qui tranche.
- **`nft` absent** sur un hôte en iptables historique rend les cinq métriques de pare-feu muettes, avec `inquisitor_network_tool_unavailable{tool="nft"}` à 1. Le collecteur est dégradé, pas l'hôte.

---

## accounts

Le collecteur `accounts` surveille l'identité : la base des comptes, les clés et les règles sudo qui transforment un compte en porte d'entrée, plus une fenêtre glissante des résultats d'authentification SSH. L'attaque visée est la création ou le détournement d'un accès : un second compte d'UID 0, un compte système à qui on rend un shell, une clé publique ajoutée dans un `authorized_keys`, une règle `NOPASSWD` glissée dans `/etc/sudoers.d`, une campagne de force brute sur SSH.

Les bases comptes et groupes sont lues via `getent`, afin que les comptes LDAP et SSSD soient vus aussi, avec une lecture directe de `/etc/passwd` et `/etc/group` en repli. Le hachage de `/etc/sudoers` ou de `/etc/ssh/sshd_config` appartient au collecteur `fim` : ici, seul le contenu interprété est lu.

### Ce qui est vérifié

- **Base des comptes.** Lu : `getent passwd`, ou `/etc/passwd` en repli ; une ligne est retenue si elle a au moins sept champs et un UID et un GID numériques. Exposés : `inquisitor_accounts_total` et `inquisitor_accounts_with_login_shell`, un shell de login étant tout ce qui n'est pas dans la liste fermée `""`, `/bin/false`, `/usr/bin/false`, `/bin/nologin`, `/sbin/nologin`, `/usr/sbin/nologin`, `/usr/bin/nologin`, `/dev/null`.
- **Comptes d'UID 0.** Anormal : tout compte d'UID 0 au-delà de root lui-même (`inquisitor_accounts_uid0_extra`, anomalie) ; le total est dans `inquisitor_accounts_uid0`. Pourquoi : ajouter une seconde ligne d'UID 0 dans `/etc/passwd` est la porte dérobée la moins coûteuse qui soit, et elle est invisible dans une sortie de `id` pour le nom d'origine.
- **UID dupliqués.** Anormal : la différence entre le nombre d'entrées et le nombre d'UID distincts (`inquisitor_accounts_duplicate_uid`, anomalie). Pourquoi : deux noms partageant un UID donnent deux jeux de credentials pour une même identité noyau.
- **Comptes système avec un shell.** Anormal : un compte d'UID inférieur à `system_uid_max`, possédant un shell de login et absent de `allowed_system_shell_accounts` (`inquisitor_accounts_system_accounts_with_shell`, anomalie). Pourquoi : rendre un shell à `www-data` ou à `backup` transforme un compte de service en accès interactif.
- **Dérive de la base des comptes.** Comparé à la baseline, l'identité d'un compte étant `nom:UID:shell`. Anormal : `inquisitor_accounts_unexpected` (anomalie), qui couvre donc aussi bien un compte nouveau qu'un UID ou un shell modifié ; `inquisitor_accounts_missing` compte les disparitions, sans anomalie.
- **État des mots de passe.** Lu : `/etc/shadow`, deuxième champ. Anormal : un champ vide (`inquisitor_accounts_empty_password_accounts`, anomalie) ; les comptes verrouillés, dont le champ commence par `!` ou `*`, sont comptés sans jugement dans `inquisitor_accounts_locked_accounts`. Fichier illisible : `inquisitor_accounts_shadow_unreadable` vaut 1 et aucun des deux compteurs n'est émis. Pourquoi : un mot de passe vide permet une authentification sans aucun secret.
- **Clés SSH autorisées.** Lu : `~/.ssh/authorized_keys` et `~/.ssh/authorized_keys2` de chaque compte surveillé, en ignorant les lignes de commentaire. Seul le blob base64 (le champ commençant par `AAAA`) est haché : la clé elle-même n'atteint jamais une métrique, un label ni le fichier de baseline. Exposés : `inquisitor_accounts_ssh_authorized_keys_total`, la comparaison à la baseline sur des entrées `compte:empreinte` (`inquisitor_accounts_ssh_authorized_keys_unexpected`, anomalie ; `inquisitor_accounts_ssh_authorized_keys_missing`) et, si `per_user_key_counts` est vrai, `inquisitor_accounts_ssh_authorized_keys{user=...}`. Pourquoi : ajouter une clé publique est la persistance SSH la plus discrète, elle ne laisse aucune trace dans la base des comptes.
- **Choix des comptes surveillés.** `watch_users` renseigné, ce sont exactement ces comptes ; vide, c'est root plus tout compte d'UID supérieur ou égal à `system_uid_max` possédant un répertoire personnel déclaré et existant.
- **Règles sudo sans mot de passe.** Lu : chaque fichier de `sudoers_files`, en retenant les lignes non commentées contenant `NOPASSWD` (comparaison insensible à la casse). Exposés : `inquisitor_accounts_sudo_nopasswd_rules` et, par empreinte de l'ensemble trié des règles, `inquisitor_accounts_sudo_nopasswd_rules_changed` (anomalie). Aucun fichier lisible : `inquisitor_accounts_sudoers_unreadable` vaut 1 et la comparaison n'est pas faite. Pourquoi : une ligne `NOPASSWD: ALL` déposée dans `/etc/sudoers.d` donne un root sans secret, et le répertoire est rarement relu.
- **Membres des groupes administratifs.** Lu : `getent group` (ou `/etc/group`), pour les groupes de `sudo_groups` ; le quatrième champ donne les membres, et la base des comptes est consultée en complément pour les comptes dont c'est le **groupe primaire**, qui ne figurent pas dans ce champ. Exposés : `inquisitor_accounts_sudoers_total`, `inquisitor_accounts_sudoers_unexpected` (anomalie) et `inquisitor_accounts_sudoers_missing`.
- **Fenêtre d'authentification SSH.** Lu : `journalctl -u ssh -u sshd --since -<auth_window> --no-pager -o cat`, avec en repli la queue du fichier `auth_log` (2 Mio au plus), filtrée sur l'horodatage syslog, traditionnel (`Dec 22 10:11:12`) ou RFC 3339. Les lignes sont classées par sous-chaînes : `inquisitor_accounts_auth_failures_recent{window}` (`failed password`, `failed publickey`, `authentication failure`), `inquisitor_accounts_auth_accepted_recent{window}` (`accepted password`, `accepted publickey`, `accepted keyboard`) et `inquisitor_accounts_auth_invalid_user_recent{window}` (`invalid user`, `illegal user`). Aucune de ces séries ne porte le drapeau d'anomalie : c'est le seuil de la règle d'alerting qui décide. Pourquoi : une acceptation isolée après une série d'échecs est le signal d'une intrusion réussie.
- **Sessions ouvertes.** Lu : `who`. Exposés : `inquisitor_accounts_sessions_active` et `inquisitor_accounts_sessions_root`, sans anomalie.

### Options

| Option | Défaut | Effet |
|---|---|---|
| `system_uid_max` | `1000` | Premier UID considéré comme un compte humain. En dessous, un compte système n'est pas censé posséder un shell de login. |
| `allowed_system_shell_accounts` | `root, sync` | Comptes système autorisés à posséder un shell de login. |
| `watch_users` | (vide) | Comptes dont les `authorized_keys` sont lues. Vide signifie root plus tout compte d'UID supérieur ou égal à `system_uid_max` possédant un répertoire personnel existant. |
| `per_user_key_counts` | `false` | Expose aussi le compte de clés par compte, en `ssh_authorized_keys{user=...}`. Désactivé par défaut : le label est non borné sur un hôte à nombreux comptes. |
| `sudo_groups` | `sudo, admin` | Groupes dont l'appartenance donne des droits administratifs sur cet hôte. |
| `sudoers_files` | `/etc/sudoers, /etc/sudoers.d/*` | Fichiers analysés à la recherche de règles NOPASSWD. |
| `auth_window` | `1h` | Largeur de la fenêtre d'authentification, passée telle quelle à `journalctl --since` et reprise comme valeur du label `window`. |
| `auth_log` | `/var/log/auth.log` | Fichier lu quand `journalctl` est indisponible. |
| `command_timeout` | `20` | Secondes accordées à chaque commande externe. |

### Faux positifs connus

- **Un hôte exposé sur Internet** voit `auth_failures_recent` et `auth_invalid_user_recent` rester élevés en permanence sous le bruit de fond des scanners. C'est pour cela qu'aucune des trois séries d'authentification ne porte le drapeau d'anomalie : seul un seuil par site a du sens.
- **Changer `auth_window` déplace la valeur du label `window`** et, surtout, change ce que signifie un seuil : 100 échecs en une heure et 100 échecs en un jour ne sont pas le même événement, et rien dans la règle ne dit lequel. Gardez la valeur alignée entre les hôtes d'un même parc.
- **Un déploiement par Ansible, un pipeline CI ou une rotation de clés** fait apparaître des clés dans `ssh_authorized_keys_unexpected`. Recapturez la baseline après l'opération.
- **Un compte système avec un shell par conception** (`sync` est déjà exempté, mais certains paquets en ajoutent) alimente `system_accounts_with_shell` : ajoutez son nom à `allowed_system_shell_accounts`.
- **Les règles `NOPASSWD` livrées par un paquet** (sauvegarde, supervision) comptent dans `sudo_nopasswd_rules` sans être anormales. Seul le *changement* de l'ensemble porte le drapeau d'anomalie, donc la recapture de la baseline suffit à le taire.
- **Un agent sans accès à `/etc/shadow`** met `shadow_unreadable` à 1 : c'est un collecteur dégradé. Les deux compteurs de mots de passe ne sont alors pas émis du tout, et non à zéro.

---

## fail2ban

fail2ban est une contre-mesure, et une contre-mesure qu'on ne surveille pas est une fausse assurance. Ce collecteur ne regarde pas les journaux, il regarde si la défense est encore armée. Deux scénarios sont visés. Le premier est délibéré : un attaquant désactive la jail qui surveille `sshd` avant de lancer sa force brute, et la machine se laisse alors marteler sans jamais bannir personne. Le second est la panne silencieuse classique, bien plus fréquente : le format de log change après une mise à jour, le filtre ne matche plus rien, fail2ban tourne, répond, affiche ses jails — et ne bannit plus personne depuis des mois.

Les échecs d'authentification eux-mêmes appartiennent au collecteur `accounts`, et les empreintes des fichiers de `/etc/fail2ban` à `fim`.

Deux choix de conception gouvernent toute la section :

- **Le label `jail` est autorisé, une adresse bannie ne l'est jamais.** Les noms de jails forment un ensemble fini défini par l'administrateur, et borné en plus par `max_jails` ; une liste d'adresses est non bornée, un seul scanner peut créer des milliers de séries qui ne meurent jamais. Les adresses actuellement bannies ne vont donc que dans le journal, au plus `MAX_LOGGED_ENTRIES` (20) par jail.
- **`fail2ban_expected` vaut `false` par défaut.** La plupart des hôtes ne font pas tourner fail2ban, et un contrôle qui alerte partout par défaut est un contrôle que tout le monde apprend à ignorer. Tant que l'option est fausse, un fail2ban absent ou mort n'est pas une anomalie, seulement un `inquisitor_fail2ban_tool_unavailable`.

### Ce qui est vérifié

- **Service systemd.** Lu : `systemctl is-active fail2ban`. Exposé : `inquisitor_fail2ban_service_active`, 1 quand la sortie est exactement `active`. Quand `fail2ban_expected` est vrai, la jumelle inverse `inquisitor_fail2ban_service_inactive` (anomalie) est émise en plus. Pourquoi : arrêter l'unité est la façon la plus simple de désarmer la défense, et elle ne laisse aucune trace dans la configuration.
- **Serveur joignable.** Lu : `fail2ban-client ping`, qui doit répondre `pong`. Exposé : `inquisitor_fail2ban_server_responsive` et, si `fail2ban_expected` est vrai, `inquisitor_fail2ban_server_unresponsive` (anomalie). Pourquoi cette vérification **en plus** de la précédente : l'unité peut rester `active` pendant que la socket du serveur est bloquée, et un contrôle qui n'interrogerait que systemd déclarerait cet hôte protégé.
- **Présence du client.** Quand `fail2ban-client` n'est pas installé, `inquisitor_fail2ban_tool_unavailable{tool="fail2ban-client"}` vaut 1, tout le reste de la collecte est sauté, et `server_unresponsive` est quand même émise à 1 si `fail2ban_expected` est vrai. Le même mécanisme vaut pour `systemctl`, sous `tool_unavailable{tool="systemctl"}`.
- **Inventaire des jails.** Lu : `fail2ban-client status`, dont l'arbre ASCII est aplati en paires clé/valeur ; la clé `jail list` donne la liste, séparée par des virgules. Exposés : `inquisitor_fail2ban_jails_configured`, puis la comparaison à la baseline (`inquisitor_fail2ban_jails_unexpected`, anomalie ; `inquisitor_fail2ban_jails_missing`). Pourquoi : c'est exactement le premier scénario, une jail retirée avant l'attaque. Quand le client existe mais que `status` est **refusé** — une socket non accessible à l'agent, par exemple — le refus est journalisé en `warning`, aucune des métriques de jails n'est émise, et c'est `inquisitor_fail2ban_query_refused{query="status"}` qui porte le constat (voir ci-dessous).
- **Adresses actuellement bannies par jail.** Lu : la clé `currently banned` du `status <jail>` de chaque jail. Exposé : `inquisitor_fail2ban_jail_banned{jail=...}`, sans anomalie.
- **Bannissements depuis le démarrage du serveur.** Lu : la clé `total banned`. Exposé : `inquisitor_fail2ban_jail_banned_total{jail=...}`, **de type counter**. Pourquoi : c'est un `increase()` sur cette série qui sépare une jail qui attrape encore des tentatives d'une jail devenue sourde tout en restant configurée. Un counter ne peut jamais porter le drapeau d'anomalie, la fonction `counter()` n'ayant pas de paramètre pour cela.
- **Échecs actuellement suivis par jail.** Lu : la clé `currently failed`. Exposé : `inquisitor_fail2ban_jail_failed{jail=...}`, sans anomalie.
- **Échecs matchés depuis le démarrage.** Lu : la clé `total failed`. Exposé : `inquisitor_fail2ban_jail_failed_total{jail=...}`, également un counter. Pourquoi : c'est le détecteur de la panne silencieuse. Un `total failed` figé alors que `inquisitor_accounts_auth_failures_recent` est élevé signifie que le filtre ne reconnaît plus le format du log.
- **Filtre qui ne surveille aucun fichier.** Lu : la clé `file list` du `status <jail>`. Anormal : la clé présente mais vide (`inquisitor_fail2ban_jail_file_list_missing{jail=...}` à 1, anomalie) : le filtre ne lit rien, la jail est décorative. La métrique n'est émise **que** si la sortie porte une clé `File list`, donc pour un backend fichier. Une jail en backend systemd affiche `Journal matches:` à la place et n'émet aucun échantillon, parce qu'affirmer là que la liste de fichiers est vide serait un faux positif permanent.
- **Adresses bannies, au journal seulement.** Lu : la clé `banned ip list`. Aucune métrique : les adresses sont journalisées en `warning`, plafonnées à 20 par jail, pour la raison de cardinalité exposée plus haut.
- **Configuration effective.** Lu : `fail2ban-client -d`, qui rend la configuration que fail2ban a réellement assemblée — toutes les jails, tous les filtres, toutes les actions — donc un changement dans `jail.local`, dans `jail.d/*`, dans une action ou dans une définition de filtre est attrapé **sans que ce collecteur ait à connaître le moindre chemin de fichier**. Anormal : une empreinte différente de celle de la baseline (`inquisitor_fail2ban_config_changed`, anomalie). Contrainte : ce dump contient des secrets potentiels (destinataires et expéditeurs de mail, ligne de commande complète de chaque action), c'est précisément pourquoi **seule son empreinte SHA-256 est conservée** ; le dump lui-même n'est jamais journalisé, jamais mis de côté dans la baseline, jamais exposé en métrique.
- **Requête refusée par un client pourtant installé.** Lu : le code de retour de `fail2ban-client status` et de `fail2ban-client -d`. Anormal : la commande a tourné **et** a été refusée (`inquisitor_fail2ban_query_refused{query="status"|"config"}` à 1, anomalie). Pourquoi : sans cette série, un agent qui n'atteint pas la socket fail2ban serait silencieux au lieu d'être alarmant — les métriques de jails cesseraient simplement d'être émises, ce qui ressemble en tout point, côté Prometheus, à un hôte qui n'a jamais fait tourner fail2ban. Quatre précisions :
  - elle est **toujours émise**, à 0 quand tout va bien, dès lors que `fail2ban-client` est installé. Un refus apparaît donc comme une transition de 0 à 1 et non comme une métrique qui surgit de nulle part : une série qui apparaît est invisible pour une alerte sur seuil tant que personne ne la cherche ;
  - le label `query` prend exactement deux valeurs, `status` pour l'inventaire des jails et `config` pour le hachage de la configuration effective ;
  - elle ne couvre que le cas « la commande a tourné et a été refusée ». Le cas « la commande n'existe pas » reste couvert par `tool_unavailable{tool="fail2ban-client"}`, et dans ce cas `query_refused` n'est pas émise du tout, la collecte s'arrêtant avant ;
  - contrairement à `service_inactive` et `server_unresponsive`, elle **n'est pas conditionnée à `fail2ban_expected`** : ne pas pouvoir interroger un fail2ban installé est un problème de l'agent, pas une question de politique d'hôte. Elle vaut 0 sur tout hôte sain, donc elle ne coûte rien.
- **Base de bannissements.** Lu : un `stat` de `database_path`, jamais une ouverture. Exposés : `inquisitor_fail2ban_database_present` et, quand le fichier existe, `inquisitor_fail2ban_database_age_seconds`, les secondes depuis la dernière écriture. Pourquoi ne jamais l'ouvrir : le schéma sqlite est l'affaire privée de fail2ban et un parser casserait à la prochaine mise à jour ; la présence et l'âge suffisent, puisqu'une base effacée est un historique de bannissements détruit. Aucune des deux séries ne porte le drapeau d'anomalie.

### Options

| Option | Défaut | Effet |
|---|---|---|
| `fail2ban_expected` | `false` | À `true`, un service inactif ou un serveur qui ne répond pas devient une anomalie, via `service_inactive` et `server_unresponsive`. À `false`, ces deux séries ne sont pas émises du tout. |
| `command_timeout` | `20` | Secondes accordées à chaque appel de `fail2ban-client`. Le défaut est de 20 et non de 5 : `-d` rend toutes les définitions de jails, de filtres et d'actions d'un coup, et sur un hôte à nombreuses jails ce dump met plusieurs secondes à se produire. |
| `max_jails` | `32` | Plafond du nombre de jails interrogées individuellement, pour qu'un hôte mal configuré ne transforme pas une collecte en centaines d'invocations de commandes. Au-delà, les jails restantes sont ignorées et le fait est journalisé en `warning`. |
| `database_path` | `/var/lib/fail2ban/fail2ban.sqlite3` | Base de bannissements dont la présence et l'âge sont relevés par `stat`. |

### Faux positifs connus

- **Les deux séries `*_total` repartent de zéro au redémarrage de fail2ban.** Ce sont des counters Prometheus, et `increase()` ou `rate()` gèrent la remise à zéro ; une requête naïve sur la valeur brute, elle, lira une chute. Construisez les règles sur la variation, jamais sur la valeur.
- **`config_changed` se déclenche à chaque ajout de jail par l'administrateur**, ce qui est l'opération la plus banale sur cet hôte. Accepter le changement, c'est recapturer la baseline : `inquisitor baseline --collector fail2ban`.
- **`database_age_seconds` croît sans limite sur un hôte qui ne bannit jamais personne**, ce qui est le cas normal d'un hôte bien filtré en amont. Un seuil absolu sur cette série alerterait donc sur une bonne nouvelle ; elle sert à constater qu'une base autrefois active s'est figée, pas à juger un hôte calme.
- **`jails_missing` n'a pas de drapeau d'anomalie**, le helper partagé `diff_metrics` ne marquant que la direction `unexpected`. Or la disparition d'une jail est exactement le premier scénario visé par ce collecteur. La jail disparue est journalisée en `warning`, mais elle n'apparaît pas dans `inquisitor_collector_anomalies` : il faut une règle d'alerting explicite sur `inquisitor_fail2ban_jails_missing > 0`. C'est la limite la plus importante de cette section.
- **Un hôte sans fail2ban** remonte `tool_unavailable{tool="fail2ban-client"}` à 1 et rien d'autre, ce qui est le comportement voulu. Le revers : tant que `fail2ban_expected` reste à `false`, un fail2ban qui vient de mourir est strictement indiscernable d'un fail2ban jamais installé. Activez l'option sur les hôtes où fail2ban fait réellement partie de la défense.

---

## logs

Le collecteur `logs` surveille la machinerie qui enregistre les preuves, jamais les preuves elles-mêmes. Un hôte dont `auth.log` a rétréci, dont le journal a été vacuumé ou dont auditd a été réduit au silence a perdu sa capacité à témoigner. L'attaque visée est l'effacement de traces : troncature d'un journal pour supprimer les lignes d'une session, `journalctl --vacuum-time` pour tout raccourcir, arrêt de `rsyslog` ou d'auditd avant d'agir, ouverture en écriture d'un fichier de `/var/log` pour pouvoir le réécrire depuis un compte non privilégié.

Le contenu des journaux appartient aux autres collecteurs : les échecs d'authentification à `accounts`, les empreintes de fichiers de configuration à `fim`.

La troncature n'est délibérément **pas** calculée ici. Un collecteur ne garde aucun état entre deux runs — la baseline enregistre ce à quoi ressemblait un hôte de confiance, pas une valeur qui bouge à chaque écriture — donc la taille et l'inode bruts de chaque fichier surveillé sont exposés et c'est la règle d'alerting qui détecte : un delta négatif de `inquisitor_logs_file_size_bytes` à inode constant est une troncature, tandis qu'une remise à zéro accompagnée d'un nouvel inode est une rotation ordinaire. Ce collecteur ne tient **aucune baseline**.

### Ce qui est vérifié

- **Taille et inode des journaux surveillés.** Lu : `lstat` de chaque chemin de `watch_logs`, globs compris. Exposés : `inquisitor_logs_file_size_bytes{file}` et `inquisitor_logs_file_inode{file}`. Anormal : un fichier absent ou illisible (`inquisitor_logs_file_missing`, anomalie). Pourquoi : `wtmp` et `btmp` sont les fichiers de comptabilité de connexion, la première chose qu'un intrus taille.
- **Nombre de fichiers de journal.** Lu : `rglob("*.journal*")` sous `journal_dir`. Exposé : `inquisitor_logs_journal_files`. Cette métrique est produite même quand `journalctl` est absent, puisqu'elle ne fait que compter des fichiers.
- **Espace occupé par le journal.** Lu : `journalctl --disk-usage --no-pager`, dont la taille lisible est analysée. Exposé : `inquisitor_logs_journal_disk_usage_bytes`. Pourquoi : une chute brutale de l'occupation est la trace d'un vacuum.
- **Boots enregistrés et entrée la plus ancienne.** Lu : `journalctl --list-boots --no-pager -o json`, avec repli sur la sortie en texte brut pour les versions de systemd sans l'option. Exposés : `inquisitor_logs_journal_boots` et, en secondes Unix, `inquisitor_logs_journal_oldest_entry_timestamp_seconds` (le plus petit `first_entry`, converti de microsecondes). Pourquoi : si l'entrée la plus ancienne devient soudain récente, le journal a été raccourci.
- **Événements de purge du journal.** Lu : `journalctl --since=-<event_window> --no-pager -o cat`, lignes mises en minuscules, à la recherche des sous-chaînes `journal cleared`, `vacuum` et `rotated`. Exposé : `inquisitor_logs_journal_vacuum_recent{window}`, sans anomalie.
- **Segfaults noyau.** Lu : `journalctl -k --since=-<event_window> --no-pager -o cat`, sous-chaînes `segfault` et `general protection fault`. Exposé : `inquisitor_logs_kernel_segfaults_recent{window}`. Pourquoi : une rafale de segfaults sur un même binaire est la signature d'une tentative d'exploitation en cours.
- **Messages de manque de mémoire.** Même lecture, sous-chaînes `out of memory`, `oom-killer`, `oom_reaper`, `oom killer`. Exposé : `inquisitor_logs_kernel_oom_recent{window}`.
- **Oops, BUG et panics.** Même lecture, sous-chaînes `oops`, `kernel panic`, `bug:`, `call trace`. Anormal : `inquisitor_logs_kernel_oops_recent{window}` (anomalie). Pourquoi : c'est ce que produit un exploit noyau raté. `dmesg` est délibérément évité : `kernel.dmesg_restrict` le masque à un agent non root, là où le journal reste lisible au groupe `adm`.
- **Refus AppArmor et SELinux.** Même lecture, sous-chaînes `apparmor="denied"`, `avc: denied`, `avc:  denied`. Exposé : `inquisitor_logs_kernel_audit_denials_recent{window}`, sans anomalie.
- **État du sous-système d'audit.** Lu : `auditctl -s`, analysé par paires de jetons consécutives pour accepter les deux mises en forme (`clé valeur` et `clé=valeur`) selon les versions d'auditd. Exposés : `inquisitor_logs_audit_enabled` (2 signifie verrouillé), `inquisitor_logs_audit_lost`, `inquisitor_logs_audit_backlog`. Anormal : `enabled` à 0 (`inquisitor_logs_audit_disabled`, anomalie). Pourquoi : désactiver l'audit avant d'agir supprime la trace au niveau appel système.
- **Règles d'audit chargées.** Lu : `auditctl -l`, lignes commençant par `no rules` exclues. Exposé : `inquisitor_logs_audit_rules`. Pourquoi : un auditd actif mais sans aucune règle n'enregistre rien.
- **auditd attendu mais absent.** Quand `audit_expected` est vrai, `inquisitor_logs_audit_missing` (anomalie) vaut 1 si `auditctl` n'est pas installé, 0 sinon. L'option est à `false` par défaut, auquel cas la métrique n'est pas émise du tout.
- **Service auditd.** Lu : `systemctl is-active auditd`. Exposé : `inquisitor_logs_audit_service_active`, sans anomalie.
- **Services de journalisation.** Lu : `systemctl is-active <service>` pour chaque entrée de `logging_services`. Exposés : `inquisitor_logs_logging_service_active{service}`, une série par service configuré, et `inquisitor_logs_logging_services_inactive` (anomalie). Pourquoi : arrêter `rsyslog` ou `systemd-journald` est le moyen le plus simple de ne plus rien laisser derrière soi.
- **Permissions de `/var/log`.** Lu : parcours de `log_dir` borné à `max_scan_entries` fichiers, avec `lstat` sur chaque entrée. Anormal : un fichier non symbolique dont le bit `o+w` est positionné (`inquisitor_logs_world_writable_logs`, anomalie). Pourquoi : un journal inscriptible par tous peut être réécrit depuis n'importe quel compte, sans passer par root.

### Options

| Option | Défaut | Effet |
|---|---|---|
| `watch_logs` | `/var/log/wtmp, /var/log/btmp` | Fichiers de journal dont la taille et l'inode sont suivis. |
| `journal_dir` | `/var/log/journal` | Répertoire contenant les fichiers de journal persistants. |
| `event_window` | `1h` | Fenêtre glissante des gauges `*_recent`, en durée systemd (`1h`, `30m`, `2d`). Une valeur qui n'est pas un `<chiffres><unité>` simple est refusée et remplacée par `1h` : la fenêtre atteint à la fois une ligne de commande et une valeur de label. |
| `logging_services` | `systemd-journald, rsyslog` | Liste finie des services censés être actifs. |
| `audit_expected` | `false` | À `true`, un auditd absent devient une anomalie plutôt qu'un silence. |
| `log_dir` | `/var/log` | Répertoire parcouru à la recherche de fichiers inscriptibles par tous. |
| `max_scan_entries` | `20000` | Plafond du nombre de fichiers visités par ce parcours. |

### Faux positifs connus

- **Un hôte sans `rsyslog`**, donc en journald seul, ferait de `auth.log`, `syslog`, `kern.log` et `daemon.log` des fichiers « manquants » en permanence. C'est pourquoi ils ne sont **pas** dans `watch_logs` par défaut : ce collecteur ne tient aucune baseline, il ne peut donc pas distinguer « n'a jamais existé » de « supprimé ». Ajoutez-les via `watch_logs` sur les hôtes qui font réellement tourner rsyslog, et retirez `rsyslog` de `logging_services` sur ceux qui ne l'ont pas, sinon `logging_services_inactive` reste à 1.
- **Le motif `rotated` de la détection de purge** est cherché dans *toutes* les lignes du journal, pas seulement dans celles de journald : n'importe quel service qui écrit « rotated » dans son propre journal incrémente `journal_vacuum_recent`. La série ne porte pas le drapeau d'anomalie, ce qui limite la portée du bruit.
- **Le motif `oops`** est cherché comme sous-chaîne dans les messages noyau : un message applicatif relayé au noyau et contenant ce mot compte. Là non plus il n'y a pas d'option de filtre ; le détail est dans `journalctl -k`.
- **Une rotation logrotate ordinaire** remet la taille d'un fichier surveillé à zéro. Ce n'est pas un faux positif du collecteur, qui n'expose que des valeurs brutes, mais c'en est un pour une règle qui ne vérifierait pas l'inode en même temps.
- **Un parcours de `/var/log` tronqué** (plafond `max_scan_entries` atteint) rend `world_writable_logs` partiel ; le fait est journalisé en `warning`, mais aucune métrique ne le signale.

---

## persistence

Le collecteur `persistence` inventorie tous les endroits depuis lesquels du code peut redémarrer. Un intrus qui se contente d'éditer un fichier ne laisse aucun processus derrière lui ; un intrus qui veut survivre à un redémarrage doit s'enregistrer quelque part. Ce collecteur énumère ces endroits — unités et timers systemd, unités utilisateur et linger, cron et at, initialisation de shell, hooks udev et du chargeur, images de boot, conteneurs privilégiés — et compare chaque famille à la baseline de confiance.

Les fichiers de configuration ordinaires ne sont pas de son ressort : leurs empreintes appartiennent à `fim`, les comptes et clés SSH à `accounts`. Chaque famille expose un inventaire, plus, une fois la baseline capturée, le nombre d'entrées apparues depuis. Le contenu est suivi par une entrée `chemin:empreinte`, donc éditer un fichier le fait apparaître comme une entrée nouvelle.

### Ce qui est vérifié

- **Unités activées.** Lu : `systemctl list-unit-files --state=enabled --no-legend --no-pager --plain`, premier champ de chaque ligne. Exposés : `inquisitor_persistence_units_enabled`, `inquisitor_persistence_units_unexpected` (anomalie) et `inquisitor_persistence_units_missing`. Pourquoi : un `systemctl enable` est la persistance la plus propre et la plus durable qui soit.
- **Timers chargés.** Lu : `systemctl list-timers --no-legend --no-pager --all`, lignes de récapitulatif (`... listed.`) exclues. Exposé : `inquisitor_persistence_timers_active`, sans anomalie.
- **Contenu des fichiers d'unité.** Lu : tous les fichiers réguliers trouvés récursivement sous chaque répertoire de `unit_dirs`, hachés. Exposés : `inquisitor_persistence_unit_files_total` et `inquisitor_persistence_unit_files_changed` (anomalie). Pourquoi : modifier l'`ExecStart` d'une unité déjà activée ne change ni la liste des unités activées ni le nombre de fichiers.
- **Unités transitoires.** Lu : le nombre de fichiers du répertoire `transient_unit_dir` (`/run/systemd/system`). Exposé : `inquisitor_persistence_units_transient`, marqué anomalie **sauf** si `allow_transient_units` est vrai. Pourquoi : `systemd-run` crée une unité transitoire, ce qui permet d'exécuter du code sous systemd sans écrire dans `/etc`.
- **Unités utilisateur.** Lu : les fichiers réguliers des répertoires de `user_unit_dirs`, hachés. Exposés via la même famille que les marqueurs de linger : `inquisitor_persistence_user_units_total` et `inquisitor_persistence_user_units_unexpected` (anomalie). Pourquoi : une unité utilisateur échappe à l'inventaire système et tourne avec les droits du compte.
- **Utilisateurs autorisés à linger.** Lu : les fichiers de `linger_dir` (`/var/lib/systemd/linger`), ajoutés à la famille précédente sous la forme `linger:<nom>`. Exposé aussi en propre : `inquisitor_persistence_linger_users`, sans anomalie. Pourquoi : le linger est ce qui permet aux unités d'un compte de tourner sans session ouverte, donc de survivre à la déconnexion.
- **Entrées cron.** Lu : les fichiers de `cron_paths`, globs compris, hachés. Exposés : `inquisitor_persistence_cron_jobs_total`, `inquisitor_persistence_cron_unexpected` (anomalie) et `inquisitor_persistence_cron_missing`. Pourquoi : la crontab reste la persistance la plus utilisée, et `/etc/cron.d` est rarement relu.
- **Travaux `at` en attente.** Lu : les fichiers de `at_dir` (`/var/spool/cron/atjobs`). Exposé : `inquisitor_persistence_at_jobs`, sans anomalie. Pourquoi : un travail `at` exécute du code une fois, à une date choisie, sans laisser de ligne dans une crontab.
- **Initialisation de shell.** Lu : les fichiers de `shell_init_paths`, hachés ; la liste par défaut couvre `/etc/profile`, `/etc/profile.d/*`, `/etc/bash.bashrc`, `/etc/zsh/*`, les fichiers de `/root` et ceux de `/home/*`. Exposés : `inquisitor_persistence_shell_init_files` et `inquisitor_persistence_shell_init_changed` (anomalie). Pourquoi : une ligne ajoutée dans un `.bashrc` s'exécute à chaque ouverture de session, y compris celle de l'administrateur qui vient enquêter.
- **Hooks de boot et de périphérique.** Lu : les fichiers de `boot_hook_paths`, hachés ; par défaut `/etc/rc.local`, `/etc/update-motd.d/*`, `/etc/udev/rules.d/*` et `/etc/ld.so.conf.d/*`. Exposés : `inquisitor_persistence_boot_hooks_total` et `inquisitor_persistence_boot_hooks_changed` (anomalie). Pourquoi : une règle udev déclenche du code au branchement d'un périphérique, et un fichier dans `/etc/ld.so.conf.d` ajoute un répertoire de bibliothèques dans lequel il suffit de déposer un `.so` homonyme.
- **Configuration et images de boot.** Lu : `boot_config_paths` (`/etc/default/grub`, `/boot/grub/grub.cfg`) hachés, et `boot_image_paths` (`/boot/vmlinuz-*`, `/boot/initrd.img-*`) suivis par `chemin:taille:mtime`, parce que ces images font des dizaines de mégaoctets et qu'une reconstruction change de toute façon ces deux valeurs. Exposés : `inquisitor_persistence_boot_files_total` et `inquisitor_persistence_boot_image_changed` (anomalie). Pourquoi : un initramfs modifié exécute du code avant même que le système de fichiers racine soit monté, donc avant tout ce que cet agent peut observer.
- **Conteneurs en cours.** Lu : `<container_runtime> ps --format {{.ID}}`. Exposé : `inquisitor_persistence_containers_running`, sans anomalie.
- **Conteneurs privilégiés.** Lu : `<runtime> inspect --format {{.HostConfig.Privileged}} <ids>`, une ligne scalaire par conteneur. Anormal : toute valeur `true` (`inquisitor_persistence_containers_privileged`, anomalie). Pourquoi : un conteneur privilégié n'est pas isolé de l'hôte, c'est un root déguisé.
- **Socket du runtime montée dans un conteneur.** Lu : `<runtime> inspect --format {{range .Mounts}}{{.Source}}:{{.Destination}},{{end}} <ids>`, à la recherche de `podman.sock`, `docker.sock`, `containerd.sock` ou `crio.sock`. Anormal : `inquisitor_persistence_containers_runtime_socket_mounted` (anomalie). Pourquoi : un conteneur qui peut piloter son propre runtime peut en démarrer un autre, privilégié, et sortir de son isolation.

### Options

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

### Faux positifs connus

- **Toute administration ordinaire** — installer un paquet qui active une unité, ajouter une tâche cron, régénérer l'initramfs après une mise à jour du noyau — fait monter les compteurs `*_unexpected` et `*_changed` de la famille concernée. C'est le fonctionnement attendu : accepter le changement, c'est recapturer la baseline (`inquisitor baseline --collector persistence`).
- **Un hôte qui utilise `systemd-run`** ou des unités générées à la volée garde `units_transient` non nul. Mettez `allow_transient_units = true`, ce qui retire le drapeau d'anomalie sans masquer le compteur.
- **Une mise à jour du noyau** change `/boot/vmlinuz-*` et `/boot/initrd.img-*` ainsi que `grub.cfg` : `boot_image_changed` se déclenche à chaque fois.
- **Un hôte sans `podman`** ne produit aucune métrique de conteneur, et aucun `tool_unavailable` non plus : le fait est seulement journalisé en `info`. Mettez `container_runtime` à vide pour expliciter l'intention, ou au nom du runtime réellement installé (`docker`).
- **Le linger sur un hôte multi-utilisateur** est souvent légitime (`loginctl enable-linger` pour un service utilisateur). Il entre alors dans la baseline et n'alimente plus `user_units_unexpected`.

---

## fim

Le collecteur `fim` répond à deux questions une fois par jour : un des fichiers de configuration critiques a-t-il changé depuis que l'hôte a été déclaré de confiance, et le système de fichiers porte-t-il une permission qui ne devrait pas s'y trouver. L'attaque visée est la modification silencieuse : un `/etc/pam.d` affaibli, un `nsswitch.conf` détourné, un `sudoers` élargi, un binaire setuid déposé pour conserver un chemin d'élévation, un exécutable laissé dans `/tmp`, un fichier rendu immuable pour résister à la remédiation.

Les frontières avec les autres collecteurs sont délibérées : les points d'entrée d'exécution (unités systemd, cron, rc.local, udev, grub, profile.d) appartiennent à `persistence`, les comptes et clés SSH à `accounts`, les modules et sysctl à `kernel` : rien de tout cela n'est haché ici.

La cardinalité est bornée par construction. Le seul label par chemin est `path`, et uniquement pour les entrées **littérales** de `watch_paths`, qui est une courte liste configurée ; les globs en sont exclus parce qu'ils sont la seule partie de l'option dont un attaquant contrôle l'expansion. Tout ce qu'observe le parcours du système de fichiers est agrégé en compteurs, les chemins fautifs partant dans le journal, au plus 20 par constat.

### Ce qui est vérifié

- **Empreintes des fichiers surveillés.** Lu : SHA-256 de chaque chemin de `watch_paths`, globs expansés, répertoires ignorés. Un chemin littéral est conservé même absent, pour que sa disparition reste observable. Anormal : une entrée `chemin:empreinte` apparue par rapport à la baseline, donc un contenu modifié (`inquisitor_fim_files_mismatch_total`, anomalie), et une entrée disparue dont le chemin n'est pas déjà compté comme modifié (`inquisitor_fim_files_missing`, anomalie — c'est l'exception à la règle qui veut qu'une disparition ne soit pas une anomalie). Exposés aussi : `inquisitor_fim_files_watched` et, par chemin littéral, `inquisitor_fim_file_mismatch{path=...}` (anomalie).
- **Fichiers illisibles.** Un fichier qui existe mais ne peut pas être haché est enregistré avec le marqueur `unreadable`, ce qui garde l'entrée stable au lieu de faire croire à une disparition, et compté dans `inquisitor_fim_files_unreadable`, sans anomalie.
- **Permissions attendues.** Lu : `lstat` de chaque chemin de `expected_modes`, bits de permission et bits spéciaux (`0o7777`). Anormal : un bit positionné hors du masque attendu (`inquisitor_fim_file_mode_unexpected`, anomalie). La comparaison est unidirectionnelle : des droits plus **étroits** que prévu ne sont pas signalés. Pourquoi : un `/etc/shadow` en `0644` est lisible par tout le monde, et un `/etc/sudoers` trop large est éditable.
- **Inventaire setuid et setgid.** Lu : le parcours unique, sur les fichiers réguliers situés sous un préfixe de `suid_search_paths`, bits `S_ISUID` et `S_ISGID`. Exposés : `inquisitor_fim_suid_total`, `inquisitor_fim_sgid_total`, et la comparaison à la baseline de l'union des deux ensembles (`inquisitor_fim_suid_unexpected`, anomalie ; `inquisitor_fim_suid_missing`). Pourquoi : un `/bin/bash` setuid copié quelque part est une élévation à root permanente et discrète.
- **Entrées inscriptibles par tous.** Lu : le même parcours, sous un préfixe de `world_writable_paths`, bit `o+w`. Le sticky bit (`S_ISVTX`) exclut une entrée, de sorte qu'un répertoire partagé n'est pas signalé. Anormal : `inquisitor_fim_world_writable` (anomalie). Pourquoi : un binaire ou un fichier de configuration système inscriptible par tous donne une élévation à n'importe quel compte.
- **Propriétaires orphelins.** Lu : les UID de `/etc/passwd` et les GID de `/etc/group` (troisième colonne), comparés à l'`st_uid` et à l'`st_gid` de chaque entrée visitée. Anormal : un UID ou un GID absent des deux bases (`inquisitor_fim_orphan_files`, anomalie), plafonné à `max_orphan_files`. Pourquoi : un attaquant qui crée un compte, pose des fichiers puis supprime le compte laisse exactement cette trace. Si une des deux bases est vide ou illisible, le contrôle est désactivé et le fait est journalisé.
- **Exécutables dans les répertoires temporaires.** Lu : le même parcours, sous un préfixe de `temp_dirs`, fichiers réguliers portant un des bits `0o111`. Anormal : `inquisitor_fim_executable_in_tmp` (anomalie). Pourquoi : rien de légitime n'a besoin d'être exécutable dans `/tmp` ou `/dev/shm`.
- **Bornes du parcours.** Le parcours est borné de trois façons : il ne suit jamais un lien symbolique, ne traverse jamais un point de montage (comparaison de `st_dev`) et s'arrête à `max_walk_entries`. Les racines imbriquées sont fusionnées et les liens résolus, de sorte que `/usr` n'est jamais traversé deux fois, même sur un hôte usr-mergé où `/bin` est un lien vers `/usr/bin`. Exposés : `inquisitor_fim_walk_entries` et `inquisitor_fim_walk_truncated`.
- **Attribut immuable.** Lu : `lsattr -d` sur les chemins surveillés existants, par lots de 100 pour rester sous `ARG_MAX`. Anormal : toute apparition **ou** disparition de l'attribut `i` par rapport à la baseline (`inquisitor_fim_immutable_changed`, anomalie, qui somme les deux sens). `lsattr` absent : `inquisitor_fim_lsattr_unavailable` vaut 1 et la comparaison n'est pas faite. Pourquoi : rendre un fichier immuable est une façon de résister à la remédiation ; le lever sur un fichier qui l'était est une façon de préparer sa modification.

### Options

| Option | Défaut | Effet |
|---|---|---|
| `watch_paths` | `/etc/passwd,/etc/group,/etc/shadow,/etc/gshadow,/etc/sudoers,/etc/sudoers.d/*,/etc/ssh/sshd_config,/etc/ssh/sshd_config.d/*,/etc/pam.d/*,/etc/nsswitch.conf,/etc/hosts,/etc/hosts.allow,/etc/hosts.deny,/etc/resolv.conf,/etc/fstab,/etc/login.defs,/etc/ld.so.preload,/etc/ld.so.conf,/etc/securetty,/etc/machine-id` | Chemins littéraux et globs hachés à chaque run. Seules les entrées littérales reçoivent un label `path`. |
| `expected_modes` | `/etc/shadow=0640,/etc/gshadow=0640,/etc/sudoers=0440,/etc/passwd=0644,/etc/group=0644,/etc/ssh/sshd_config=0600,/etc/ld.so.preload=0644` | Entrées `chemin=octal`. Un fichier dont les bits débordent des bits attendus est compté dans `file_mode_unexpected`. |
| `suid_search_paths` | `/usr,/bin,/sbin,/lib,/opt,/srv,/home,/var` | Racines parcourues à la recherche des fichiers setuid et setgid. |
| `world_writable_paths` | `/etc,/usr/bin,/usr/sbin,/usr/local/bin,/usr/local/sbin,/usr/lib,/lib` | Racines parcourues à la recherche des entrées inscriptibles par tous. Le sticky bit exclut une entrée. |
| `temp_dirs` | `/tmp,/dev/shm,/var/tmp` | Répertoires temporaires où tout exécutable est suspect. |
| `exclude_paths` | `/proc,/sys,/dev,/run` | Répertoires dans lesquels le parcours ne descend jamais, comparés comme chemins exacts, de sorte qu'une racine comme `/dev/shm` reste atteignable alors que `/dev` est ignoré. |
| `max_walk_entries` | `400000` | Plafond du nombre d'entrées visitées par le parcours unique. L'atteindre met `walk_truncated` à 1. |
| `max_orphan_files` | `10000` | Plafond du compteur d'orphelins, pour qu'un hôte dont la base utilisateurs est servie ailleurs que par `/etc/passwd` ne produise pas un compte non borné. |
| `check_orphans` | `true` | À `false`, le contrôle des propriétaires est désactivé et le compteur reste à 0. |
| `command_timeout` | `120` | Secondes accordées aux appels optionnels à `lsattr`. |

### Faux positifs connus

- **Baseline capturée en non-root.** Les fichiers illisibles pour un compte ordinaire sont enregistrés avec le marqueur `unreadable`, puis remontent avec une vraie empreinte au premier run privilégié, et apparaissent donc comme modifiés. Capturez la baseline dans les mêmes conditions de privilège que les runs.
- **Hôte LDAP ou SSSD.** La détection d'orphelins ne connaît que `/etc/passwd` et `/etc/group` : chaque fichier appartenant à un compte annuaire paraît orphelin. Mettez `check_orphans = false`, le compteur reste alors à 0 plutôt que de signaler un faux positif permanent.
- **`/etc/resolv.conf`, `/etc/hosts` et `/etc/machine-id`** changent légitimement (DHCP, `systemd-resolved`, clonage d'image). Retirez de `watch_paths` ce qui bouge par conception sur l'hôte, plutôt que de recapturer la baseline chaque semaine.
- **Un paquet qui installe un nouveau binaire setuid** fait monter `suid_unexpected` jusqu'à la recapture de la baseline.
- **`/home` dans `suid_search_paths`** rend le parcours dépendant de la taille des répertoires personnels : sur un serveur de fichiers, `walk_truncated` peut passer à 1, auquel cas la couverture est partielle et les compteurs sont des minorants. Réduisez les racines ou augmentez `max_walk_entries`.

---

## packages

Le collecteur `packages` est le versant provenance de l'agent. Il demande à dpkg si les fichiers qu'il a livrés correspondent toujours à ce qu'il a enregistré, si un binaire posé dans un répertoire du PATH appartient à un paquet quelconque, quels paquets sont installés, à quel point l'hôte est en retard de mises à jour, et si les dépôts auxquels il fait confiance ont changé. L'attaque visée est le remplacement d'un binaire système par une version modifiée, le dépôt d'un outil non empaqueté dans `/usr/bin`, et l'ajout d'un dépôt non signé depuis lequel tout peut ensuite être installé « légitimement ».

Il ne modifie jamais rien : toutes les invocations d'apt sont en mode simulation, donc aucun verrou n'est pris en écriture et aucune base de paquets n'est touchée.

Installer un paquet est un acte d'administration légitime et fréquent, donc `inquisitor_packages_packages_unexpected` et `inquisitor_packages_packages_removed` ne portent **pas** le drapeau d'anomalie : c'est de la dérive d'inventaire, faite pour un tableau de bord et pour la corrélation. Ce qui porte une anomalie ici, c'est l'altération de fichiers livrés par dpkg, un binaire n'appartenant à aucun paquet, et un changement de dépôt.

### Ce qui est vérifié

- **Définitions de dépôts.** Lu : chaque fichier existant de `sources_files`, dont le contenu est haché, puis l'ensemble réduit à une empreinte unique. Anormal : une empreinte différente de celle de la baseline (`inquisitor_packages_sources_changed`, anomalie). Pourquoi : ajouter un dépôt permet d'installer ensuite n'importe quoi par les voies normales.
- **Dépôts sans vérification de signature.** Lu : les mêmes fichiers, dans les deux syntaxes. Format une ligne : une déclaration `deb ` ou `deb-src ` contenant `trusted=yes` ou `allow-insecure=yes`. Format deb822 (`.sources`) : une strophe portant un champ `trusted` ou `allow-insecure` à `yes`, comptée une seule fois même si elle porte les deux. Anormal : `inquisitor_packages_untrusted_repositories` (anomalie). Pourquoi : un dépôt non signé accepte n'importe quel paquet de n'importe quelle origine.
- **Disponibilité de dpkg.** Lu : `dpkg --version`. Quand la commande ne s'exécute pas, `inquisitor_packages_tool_unavailable{tool="dpkg"}` vaut 1 et tous les contrôles de provenance qui suivent sont sautés ; les deux métriques de dépôts ci-dessus, elles, sont émises avant ce test.
- **Fichiers empaquetés modifiés.** Lu : `dpkg -V`, dont chaque ligne porte neuf caractères d'attributs, le type de fichier en colonne 10 et le chemin à partir de la colonne 12. Anormal : `inquisitor_packages_dpkg_modified_files` (anomalie). Commande non exécutée ou expirée : `inquisitor_packages_dpkg_verify_unavailable` vaut 1 et aucun fichier n'a été vérifié. Pourquoi : remplacer `/usr/sbin/sshd` ou `/usr/bin/sudo` par une version modifiée est l'implantation la plus directe, et dpkg est le seul à savoir ce que le fichier aurait dû contenir.
- **Paquets concernés.** Lu : `dpkg -S` sur les chemins modifiés, par lots de `query_batch`, parce qu'une invocation par fichier prendrait des minutes. Exposé : `inquisitor_packages_dpkg_modified_packages`, sans anomalie. Au-delà de 2000 chemins, seuls les 2000 premiers sont résolus et le compte devient un minorant, ce qui est dit dans le journal.
- **Fichiers de configuration modifiés.** Les lignes dont le type est `c` sont comptées à part dans `inquisitor_packages_dpkg_modified_conffiles` et, sauf si `include_conffiles` est vrai, exclues du compteur d'anomalie. Pourquoi : un conffile change légitimement sur chaque hôte, c'est sa raison d'être.
- **Fichiers empaquetés absents.** Les lignes dont les attributs valent `missing` sont comptées dans `inquisitor_packages_dpkg_missing_files`, sans anomalie, et, sauf si `include_missing` est vrai, exclues du compteur d'anomalie.
- **Binaires sans paquet.** Lu : le contenu des répertoires de `path_dirs` (fichiers réguliers et liens symboliques, répertoires ignorés), chaque chemin étant canonisé en résolvant sa partie répertoire — sur un hôte usr-mergé, `/bin` est un lien vers `/usr/bin` et dpkg ne connaît que la forme `/usr`. Les liens créés par `update-alternatives`, dont la cible est sous `/etc/alternatives/`, sont toujours exemptés : dpkg possède la cible, jamais le lien. Anormal : un chemin absent de la sortie de `dpkg -S` et hors de `unpackaged_allowed_prefixes` (`inquisitor_packages_unpackaged_binaries`, anomalie) ; le dénominateur est dans `inquisitor_packages_binaries_scanned`. Pourquoi : un binaire dans `/usr/bin` qui n'appartient à aucun paquet n'a été installé par personne.
- **Inventaire des paquets.** Lu : `dpkg-query -W -f '${Package}\n'`. Exposés : `inquisitor_packages_packages_installed`, `inquisitor_packages_packages_unexpected` et `inquisitor_packages_packages_removed`, aucun avec le drapeau d'anomalie. Les deux derniers ne sont émis que si la liste des paquets installés n'est pas vide.
- **Paquets gelés.** Lu : `apt-mark showhold`. Exposé : `inquisitor_packages_packages_held`, sans anomalie, et seulement si la commande s'exécute. Pourquoi : geler un paquet est une façon de maintenir une version vulnérable en place.
- **Mises à jour en attente.** Lu : `apt-get -s -q upgrade`, en comptant les lignes `Inst ` et, parmi elles, celles contenant `security` ; repli sur `apt list --upgradable`, en comptant les lignes contenant `[upgradable from:`. Exposés : `inquisitor_packages_updates_pending`, `inquisitor_packages_security_updates_pending` et, quand aucun frontal apt n'est utilisable, `inquisitor_packages_updates_unavailable`.
- **Fraîcheur des index apt.** Lu : le mtime de `apt_update_stamp`, avec `apt_lists_dir` en repli. Exposé : `inquisitor_packages_apt_update_age_seconds`. Pourquoi : un hôte dont les index ne sont plus rafraîchis ne verra jamais arriver un correctif de sécurité.
- **Dernière exécution d'unattended-upgrades.** Lu : le mtime le plus récent du répertoire `unattended_upgrades_dir`, seulement s'il existe. Exposé : `inquisitor_packages_unattended_upgrades_age_seconds`. Rien n'est émis quand le répertoire est absent.

### Options

| Option | Défaut | Effet |
|---|---|---|
| `path_dirs` | `/bin,/sbin,/usr/bin,/usr/sbin,/usr/local/bin,/usr/local/sbin` | Répertoires dont les binaires doivent appartenir à un paquet. |
| `unpackaged_allowed_prefixes` | `/usr/local` | Préfixes exemptés de cette règle. `/usr/local` est normalement hors de tout paquet, d'où son exemption par défaut. |
| `include_conffiles` | `false` | À `false`, les fichiers de configuration marqués `c` par dpkg sont exclus de `dpkg_modified_files` et comptés à part. |
| `include_missing` | `false` | À `true`, les fichiers que dpkg signale absents sont comptés dans `dpkg_modified_files`. |
| `sources_files` | `/etc/apt/sources.list,/etc/apt/sources.list.d/*` | Fichiers de définition de dépôts hachés ensemble, format une ligne comme deb822 `.sources`. |
| `apt_update_stamp` | `/var/lib/apt/periodic/update-success-stamp` | Fichier dont le mtime date le dernier rafraîchissement d'index réussi. |
| `apt_lists_dir` | `/var/lib/apt/lists` | Repli pour cette date. |
| `unattended_upgrades_dir` | `/var/log/unattended-upgrades` | Répertoire de logs datant la dernière exécution d'unattended-upgrades. Rien n'est exposé s'il n'existe pas. |
| `verify_timeout` | `600` | Secondes accordées à `dpkg -V`. Le défaut est généreux parce qu'une vérification complète lit tous les fichiers empaquetés. |
| `command_timeout` | `120` | Secondes accordées aux autres commandes. |
| `query_batch` | `200` | Nombre de chemins par invocation de `dpkg -S`. |

### Faux positifs connus

- **Un hôte construit avec des règles `path-exclude`** — ce qui inclut toute image de conteneur et toute installation minbase — manque légitimement des milliers de fichiers de documentation. C'est pourquoi `include_missing` est à `false` : le compte reste visible dans `inquisitor_packages_dpkg_missing_files`, sans drapeau d'anomalie. Alertez dessus directement sur les hôtes où un fichier empaqueté manquant a un sens.
- **Les conffiles modifiés** sont la normale sur tout hôte configuré : ils sont exclus par défaut de `dpkg_modified_files` et comptés dans `dpkg_modified_conffiles`.
- **Un binaire déposé par `pip`, `npm`, `cargo` ou un installateur maison** dans `/usr/bin` ou `/usr/local/bin` compte dans `unpackaged_binaries`. Ajoutez son préfixe à `unpackaged_allowed_prefixes`, ou installez-le hors des répertoires de `path_dirs`.
- **Toute modification légitime de `/etc/apt/sources.list.d`** (ajout d'un miroir, passage à une nouvelle version stable) met `sources_changed` à 1 jusqu'à la recapture de la baseline.
- **Un dépôt local volontairement non signé** alimente `untrusted_repositories` en permanence : il n'y a pas d'option d'exemption, c'est le seuil de la règle d'alerting qui doit l'absorber.
- **`dpkg -V` est long.** Sur un hôte à gros volume de paquets, la commande peut dépasser `verify_timeout` ; `dpkg_verify_unavailable` passe alors à 1 et aucun fichier n'est vérifié du tout, ce qui n'est pas un zéro rassurant mais une absence de contrôle.

---

## Dépendance aux outils externes

Deux collecteurs ne dépendent d'**aucun** binaire externe : `kernel` et `process` ne lisent que `/proc` et `/sys`, et n'exposent donc aucune métrique `tool_unavailable`. Les sept autres appellent des commandes, et le comportement en leur absence n'est pas uniforme : la règle générale est qu'un outil absent produit `inquisitor_<collecteur>_tool_unavailable{tool=...}` à 1 et que le contrôle concerné est **sauté** plutôt que de faire échouer le collecteur, mais il y a trois écarts documentés ci-dessous.

Un détail d'implémentation gouverne tout cela : `run_command` distingue `executed` (le binaire a pu être lancé) de `ok` (il a été lancé *et* a rendu 0). Un binaire absent, un timeout et un refus de privilège ne sont donc pas toujours traités de la même façon.

| Collecteur | Outil | Métrique émise quand il manque | Conséquence |
|---|---|---|---|
| `network` | `ss` | `inquisitor_network_tool_unavailable{tool="ss"}` = 1 | Aucune perte : repli sur `/proc/net/tcp`, `tcp6`, `udp`, `udp6`. La métrique est toujours émise, à 0 ou à 1. |
| `network` | `nft` | `inquisitor_network_tool_unavailable{tool="nft"}` = 1 | Les quatre métriques de pare-feu ne sont pas émises. |
| `accounts` | `getent` | `inquisitor_accounts_tool_unavailable{tool="getent"}` = 1 | Repli sur `/etc/passwd`. La valeur ne vaut 1 que si la liste finale de comptes est **vide**, donc si le repli a lui aussi échoué : la métrique dit « aucune base de comptes lisible », pas « getent manque ». Le repli de `getent group` sur `/etc/group`, lui, n'est signalé par aucune métrique. |
| `accounts` | `journalctl` | `inquisitor_accounts_tool_unavailable{tool="journalctl"}` = 1 | Repli sur la queue de `auth_log`, filtrée par horodatage. Les trois gauges `auth_*_recent` restent émises. |
| `accounts` | `who` | `inquisitor_accounts_tool_unavailable{tool="who"}` = 1 | `sessions_active` et `sessions_root` ne sont pas émises. |
| `fail2ban` | `systemctl` | `inquisitor_fail2ban_tool_unavailable{tool="systemctl"}` = 1 | `service_active` et `service_inactive` ne sont pas émises ; le reste de la collecte continue, puisque le serveur est interrogé par sa propre socket. |
| `fail2ban` | `fail2ban-client` | `inquisitor_fail2ban_tool_unavailable{tool="fail2ban-client"}` = 1 | Jails, configuration et base de bannissements entièrement sautées. `server_unresponsive` est tout de même émise à 1 quand `fail2ban_expected` est vrai : sur un hôte où fail2ban est requis, un client absent *est* un constat. Client installé mais requête **refusée** : c'est `inquisitor_fail2ban_query_refused{query=...}` qui le dit, avec le drapeau d'anomalie et sans dépendre de `fail2ban_expected`. |
| `logs` | `journalctl` | `inquisitor_logs_tool_unavailable{tool="journalctl"}` = 1 | Occupation disque, boots, purge et événements noyau sautés. `journal_files` reste émise, elle ne fait que compter des fichiers. |
| `logs` | `auditctl` | `inquisitor_logs_tool_unavailable{tool="auditctl"}` = 1 | Toutes les métriques d'audit sautées, sauf `audit_missing` quand `audit_expected` est vrai, qui passe alors à 1 avec le drapeau d'anomalie. |
| `logs` | `systemctl` | `inquisitor_logs_tool_unavailable{tool="systemctl"}` = 1 | `audit_service_active`, `logging_service_active` et `logging_services_inactive` ne sont pas émises. |
| `persistence` | `systemctl` | `inquisitor_persistence_tool_unavailable{tool="systemctl"}` = 1 | L'inventaire des unités activées **et** le comptage des timers sont sautés ; les autres familles (cron, shell, hooks, boot, conteneurs) restent évaluées. |
| `persistence` | runtime de conteneurs | **aucune métrique** quand le binaire n'est pas installé | Écart à la règle : l'absence du binaire est seulement journalisée en `info`. `tool_unavailable{tool="podman"}` n'est émise que si le binaire existe et que `ps` **refuse**. |
| `fim` | `lsattr` | `inquisitor_fim_lsattr_unavailable` = 1 | Écart de nommage : ce collecteur n'a pas de métrique `tool_unavailable`. `immutable_changed` n'est pas émise. |
| `packages` | `dpkg` | `inquisitor_packages_tool_unavailable{tool="dpkg"}` = 1 | Tous les contrôles de provenance sautés ; seules `sources_changed` et `untrusted_repositories` restent émises, puisqu'elles ne lisent que des fichiers. |
| `packages` | `dpkg -V` | `inquisitor_packages_dpkg_verify_unavailable` = 1 | Écart de nommage : métrique dédiée plutôt qu'un label `tool`, parce que l'échec est le plus souvent un timeout, pas une absence. |
| `packages` | `apt-get` / `apt` | `inquisitor_packages_updates_unavailable` = 1 | Émise seulement quand les **deux** frontaux échouent. |
| `packages` | `apt-mark` | **aucune métrique** | `packages_held` n'est simplement pas émise. |
| `packages` | `dpkg-query` | **aucune métrique** | `packages_installed` vaut 0 et la comparaison d'inventaire n'est pas faite. |

Aucune de ces métriques ne porte le drapeau d'anomalie. Trois séries *accompagnent* pourtant une indisponibilité avec le drapeau. Deux le font pour la même raison — sur un hôte où l'outil est déclaré requis, son absence est un constat sur l'hôte et non une limite de l'agent : `inquisitor_logs_audit_missing` quand `audit_expected = true`, et `inquisitor_fail2ban_server_unresponsive` quand `fail2ban_expected = true`. La troisième, `inquisitor_fail2ban_query_refused{query=...}`, répond à un autre cas et ne dépend d'aucune option : un outil présent qui **refuse** de répondre n'est ni une absence d'outil, ni un constat sur l'hôte, c'est l'agent qui a perdu sa visibilité — et un contrôle aveugle qui se tait est pire qu'un contrôle absent. La valeur 1 d'une métrique de disponibilité veut dire « je n'ai pas pu regarder », jamais « j'ai trouvé quelque chose » : un zéro sur un collecteur dégradé est une absence de contrôle, pas une absence de problème.
