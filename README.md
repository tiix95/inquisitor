# Inquisitor

Agent HIDS (détection d'intrusion sur hôte) livré en paquet Debian : il inspecte l'hôte et écrit des métriques Prometheus au format textfile, lues par le collecteur textfile de `node_exporter`.

## Principe

Inquisitor n'ouvre aucun port et ne fait tourner aucun démon réseau. Il est invoqué par des timers systemd, écrit un fichier `.prom` par collecteur dans `/var/lib/prometheus/node-exporter`, puis se termine. C'est `node_exporter` qui expose ces fichiers lors du scrape.

- **9 collecteurs**, chacun avec son propre espace de noms et son propre fichier `.prom`.
- **3 cadences** (`fast`, `slow`, `daily`), une par timer systemd, selon le coût du collecteur.
- **Détection pilotée par baseline** : l'état de confiance de l'hôte est capturé une fois, et tout écart reste visible jusqu'à ce qu'un administrateur l'accepte.
- Toutes les métriques sont préfixées `inquisitor_`. Le préfixe est garanti par construction : un collecteur ne l'écrit jamais lui-même.
- Écriture atomique : chaque `.prom` est écrit dans un fichier temporaire du même répertoire puis renommé, de sorte qu'un scrape concurrent voit l'ancien fichier ou le nouveau, jamais un fichier partiel.

## Les 10 collecteurs

| Collecteur | Tier | Ce qu'il surveille | Métriques (ordre de grandeur) |
|---|---|---|---|
| `accounts` | slow | Base des comptes, clés SSH autorisées, droits sudo, fenêtre d'authentification SSH, sessions ouvertes | ~27 |
| `fail2ban` | slow | État du service et du processus serveur, inventaire des jails, bannissements par jail, base de bannissements lue en lecture seule | ~15 |
| `fim` | daily | Hachage des fichiers de configuration critiques, inventaire setuid/setgid, permissions dangereuses, fichiers orphelins, exécutables dans les répertoires temporaires | ~18 |
| `kernel` | fast | Modules chargés, bits de taint, sysctl de sécurité, LSM, lockdown, `ld.so.preload`, pins BPF, kprobes | ~32 |
| `logs` | slow | Taille et inode des journaux, état de journald, sous-système d'audit, services de journalisation, permissions de `/var/log` | ~23 |
| `network` | fast | Sockets en écoute, connexions établies, interfaces et mode promiscuous, ruleset nftables, route par défaut et MAC de la passerelle | ~22 |
| `nginx` | slow | Journaux d'accès et d'erreur sur une fenêtre glissante : classes de statut, chemins et User-Agent de scan, méthodes interdites, réponses hors gabarit, clients distincts, échecs d'upstream, erreurs TLS, et posture de la configuration (`server_tokens`, `autoindex`, `access_log off`, `ssl_protocols`) | ~30 |
| `packages` | daily | Provenance dpkg, fichiers empaquetés modifiés, binaires sans paquet, inventaire, mises à jour de sécurité en attente, dépôts | ~19 |
| `persistence` | slow | Unités systemd et timers, unités utilisateur et linger, cron et at, init shell, hooks de boot et udev, images de boot, conteneurs privilégiés | ~24 |
| `process` | fast | Binaires supprimés, remplacés par une mise à jour ou exécutés depuis la mémoire, exécution hors des préfixes autorisés, faux threads noyau, cwd suspect d'un processus root, traçage inattendu | ~16 |

Neuf de ces collecteurs sont l'agent lui-même. `nginx` est livré à part, dans le paquet `inquisitor-nginx` : un serveur web n'est pas sur tous les hôtes, et un collecteur qui surveille un service absent n'a rien à faire sur la machine. Le module et son fragment de configuration ne sont installés que là où nginx tourne, et l'agent charge le collecteur quand il le trouve. Voir [Installation](#installation).

La documentation détaillée est organisée comme l'agent : un répertoire par collecteur dans [docs/collectors/](docs/collectors/), et dans chaque répertoire une fiche par métrique, nommée du nom complet de la métrique. Chaque fiche dit ce que la métrique mesure, quelle alerte la couvre, quelles commandes lancer pour trouver la source du constat et quel faux positif régler. Le point d'entrée est [docs/README.md](docs/README.md).

## Les trois cadences

| Tier | Timer systemd | Intervalle |
|---|---|---|
| `fast` | `inquisitor-fast.timer` | 1 minute (`OnUnitActiveSec=1min`, démarrage à `OnBootSec=2min`) |
| `slow` | `inquisitor-slow.timer` | 5 minutes (`OnUnitActiveSec=5min`, démarrage à `OnBootSec=3min`) |
| `daily` | `inquisitor-daily.timer` | quotidien (`OnCalendar=daily`, `Persistent=true`) |

Le découpage suit le coût du collecteur, pas l'importance du signal. `kernel`, `network` et `process` lisent `/proc` et `/sys` ou interrogent le noyau : le run tient sous la seconde, donc il peut tourner chaque minute. `accounts`, `fail2ban`, `logs`, `nginx` et `persistence` lancent des commandes externes (`getent`, `journalctl`, `systemctl`) et lisent quelques centaines de fichiers ou la queue d'un journal : cinq minutes suffisent. `fim` et `packages` parcourent le système de fichiers et lancent `dpkg -V`, ce qui se compte en minutes de lecture disque : une fois par jour.

Les trois tiers partagent la même unité modèle, `inquisitor@.service`, instanciée par le nom du tier (`inquisitor@fast.service`).

## La baseline, le point central

La baseline est ce à quoi l'hôte ressemblait quand il était digne de confiance. Elle est capturée **une seule fois** :

```bash
inquisitor baseline
```

Elle n'est **jamais** rafraîchie par un run de collecte. Si elle l'était, le changement introduit par un attaquant deviendrait la normale au scrape suivant et chaque compteur `*_unexpected` retomberait de lui-même à zéro. Pendant un run de collecte, les collecteurs ne font que *préparer* leurs observations courantes ; seule la sous-commande `baseline` les écrit sur disque.

- Elle vit dans `/var/lib/inquisitor/baseline`, un fichier JSON par collecteur, répertoire `root:root` en `0700`, fichiers en `0600`.
- Tant qu'elle n'existe pas, **toutes** les comparaisons restent muettes : les métriques `*_unexpected` et `*_missing` ne sont pas émises du tout, et `inquisitor_baseline_present` vaut 0. C'est voulu : au premier run, chaque entrée paraîtrait nouvelle, et un agent qui hurle au premier run n'est plus lu au trentième.
- Le paquet ne la capture pas à l'installation. Sur un hôte déjà compromis, une capture automatique enregistrerait l'intrusion comme état normal. Le postinst se contente d'afficher un rappel.
- Accepter un changement légitime, c'est recapturer la baseline : `inquisitor baseline`, éventuellement limité à un collecteur avec `--collector <nom>`.

## Installation

```bash
make deb
dpkg -i dist/inquisitor_<version>_all.deb
```

`make deb` produit deux paquets. `inquisitor` est l'agent, à installer partout. `inquisitor-nginx` ajoute le collecteur `nginx`, à installer sur les seuls hôtes qui servent du HTTP :

```bash
dpkg -i dist/inquisitor-nginx_<version>_all.deb
```

Dépendances déclarées par les paquets :

| Paquet | Niveau | Paquets |
|---|---|---|
| `inquisitor` | `Depends` | `python3` (>= 3.11), `systemd` |
| `inquisitor` | `Recommends` | `prometheus-node-exporter`, `iproute2`, `nftables` |
| `inquisitor` | `Suggests` | `auditd`, `fail2ban` |
| `inquisitor-nginx` | `Depends` | `inquisitor` (= même version) |
| `inquisitor-nginx` | `Recommends` | `nginx` |

`inquisitor-nginx` n'apporte ni unité ni état : il réutilise les timers et la baseline de l'agent. Il pose le module du collecteur, `/etc/inquisitor/conf.d/nginx.conf`, ses règles d'alerting dans `/usr/share/inquisitor-nginx/alerts/` et sa documentation. Pour ne surveiller que nginx sur un hôte, désactivez les autres collecteurs avec `disabled_collectors` dans `[main]`.

Le postinst :

1. crée `/var/lib/inquisitor` en `root:root` `0700` ;
2. appelle `/usr/share/inquisitor/inquisitor-migrate` pour créer et migrer le magasin de baseline ;
3. crée `/var/lib/prometheus/node-exporter`, qui peut ne pas exister si `prometheus-node-exporter` est installé après Inquisitor ;
4. active et démarre les trois timers (`inquisitor-fast.timer`, `inquisitor-slow.timer`, `inquisitor-daily.timer`) ;
5. affiche le rappel de capture de la baseline tant que le répertoire est vide.

## Configuration

Le fichier principal est `/etc/inquisitor/inquisitor.conf`, complété par les fragments `/etc/inquisitor/conf.d/*.conf` lus après lui, dans l'ordre alphabétique, et qui l'emportent. C'est là que vivent les collecteurs livrés séparément : `inquisitor-nginx` pose `/etc/inquisitor/conf.d/nginx.conf`, et le fichier principal ne porte donc aucune section `[nginx]`.

Inquisitor fonctionne sans aucun fichier de configuration : **chaque option a un défaut déclaré dans le code**, à côté du collecteur qui l'utilise (attribut `defaults` de la classe, documenté dans le docstring du module). Le fichier ne sert qu'à surcharger ce qui diffère sur cet hôte. Les listes sont séparées par des virgules ou des retours à la ligne.

```ini
[main]
textfile_dir = /var/lib/prometheus/node-exporter
baseline_dir = /var/lib/inquisitor/baseline
disabled_collectors =

[network]
allowed_listen_ports = tcp/22, tcp/9100

[fim]
check_orphans = false
```

Deux façons de désactiver un collecteur, équivalentes :

- `enabled = false` dans sa propre section (`[packages]`, `[fim]`, ...) ;
- son nom dans `disabled_collectors` de la section `[main]`.

Désactiver un collecteur **supprime son fichier `.prom` au run suivant**. Sans cela, `node_exporter` continuerait de servir ses dernières valeurs comme si elles étaient fraîches, et une métrique périmée est pire qu'une métrique absente. Seuls les fichiers appartenant à un collecteur enregistré sont touchés.

La référence faisant foi pour une option est le docstring en tête de `inquisitor/collectors/<nom>.py`, repris dans le README du collecteur, par exemple [docs/collectors/packages/README.md](docs/collectors/packages/README.md).

## Pourquoi l'agent tourne en root

Lire `/etc/shadow`, le lien `exe` des processus d'autrui et le ruleset nftables est exactement ce qu'un compte non privilégié ne doit pas pouvoir faire. Aucun compte de service n'est créé : il faudrait lui accorder ces mêmes droits, sans le durcissement de l'unit en contrepartie.

La frontière de privilège réelle est le `CapabilityBoundingSet` de `inquisitor@.service`, pas l'uid :

```ini
CapabilityBoundingSet=CAP_DAC_READ_SEARCH CAP_SYS_PTRACE CAP_NET_ADMIN CAP_AUDIT_CONTROL CAP_SYSLOG
AmbientCapabilities=
NoNewPrivileges=yes
```

`CAP_AUDIT_CONTROL` est indispensable au bloc audit du collecteur `logs`. Le noyau garde `AUDIT_GET` (`auditctl -s`) et `AUDIT_LIST_RULES` (`auditctl -l`) derrière cette capacité et n'offre aucune variante en lecture seule ; `CAP_AUDIT_READ` n'ouvre que le flux multicast du journal d'audit, qu'aucun collecteur ne lit. Sans elle, `auditctl` refuse avec `You must be root to run this program.` — un message qui désigne la capacité manquante, pas l'uid — et plus rien n'est lu du sous-système d'audit, à l'exception de `inquisitor_logs_audit_service_active`, qui vient de `systemctl`. `inquisitor_logs_audit_unreadable` passe alors à 1.

C'est aussi la seule capacité du jeu qui permette de **modifier** un état, puisqu'elle charge et vide les règles d'audit : une exception assumée à la règle « un agent qui observe n'écrit pas ». Elle n'élargit pas la frontière pour autant, `CAP_SYS_PTRACE` étant déjà accordée et dominant strictement `CAP_AUDIT_CONTROL` pour un processus d'uid 0.

Le reste de l'unit est serré en conséquence : `ProtectSystem=strict` avec `/var/lib/inquisitor` pour seul chemin inscriptible obligatoire, `RestrictAddressFamilies=AF_UNIX AF_NETLINK` (aucune socket vers un pair ; `AF_NETLINK` sert à `ss` et `nft`, qui parlent au noyau), `IPAddressDeny=any`, `MemoryDenyWriteExecute=yes`, filtre d'appels système, `Nice=10`, `IOSchedulingClass=idle`, `CPUQuota=50%`, `MemoryMax=512M`.

Quatre durcissements sont volontairement **désactivés**, parce qu'ils aveugleraient l'agent :

| Réglage | Valeur | Pourquoi |
|---|---|---|
| `PrivateTmp` | `no` | Avec un `/tmp` privé, l'agent inspecterait son propre répertoire temporaire vide au lieu de celui de l'hôte, alors que l'exécution depuis `/tmp` est précisément un des signaux recherchés. |
| `PrivateDevices` | `no` | Même raison pour `/dev/shm`, qui fait partie des `temp_dirs` surveillés. |
| `ProtectProc` + `ProcSubset` | `default` + `all` | Avec les valeurs durcies, le collecteur `process` ne verrait que ses propres processus. |
| `ProtectHome` | `read-only`, pas `yes` | Le collecteur `accounts` doit lire les `~/.ssh/authorized_keys`, un emplacement de persistance de premier plan. |

`ProtectKernelLogs=no` suit la même logique : le collecteur `logs` compte les messages du noyau via le journal.

Un seul chemin inscriptible s'ajoute à `/var/lib/inquisitor` : `/var/lib/prometheus/node-exporter`, où sont déposés les fichiers `.prom`. Il est déclaré optionnel (`ReadWritePaths=-/var/lib/prometheus/node-exporter`), donc sans effet quand le répertoire n'existe pas. Un répertoire textfile situé ailleurs demande un drop-in portant le chemin correspondant, en plus de l'option `textfile_dir`.

## Utilisation

```bash
inquisitor list                       # les collecteurs, leur tier et leur description
inquisitor show --collector network   # ce qu'un collecteur produit, sans rien écrire
inquisitor run --tier fast            # collecte et écriture des .prom
inquisitor baseline                   # capture l'état de confiance de l'hôte
```

Options communes : `--config PATH` (répétable, remplace les emplacements par défaut), `--verbose` (journalise sur stderr), `--version`.

`run` accepte `--tier fast|slow|daily|all` (défaut `all`), `--collector NAME` (répétable) et `--textfile-dir PATH`. `show` et `baseline` acceptent `--collector NAME`. Le code de retour est 1 si un collecteur a échoué, 2 si un nom de collecteur est inconnu.

Extrait de `inquisitor show --collector network` :

```text
# HELP inquisitor_network_listen_sockets Distinct endpoints in a listening state
# TYPE inquisitor_network_listen_sockets gauge
inquisitor_network_listen_sockets{proto="tcp"} 1
inquisitor_network_listen_sockets{proto="udp"} 0
# HELP inquisitor_network_interfaces_total Network interfaces present on the host
# TYPE inquisitor_network_interfaces_total gauge
inquisitor_network_interfaces_total 2
# HELP inquisitor_collector_success 1 when the collector completed its last run without error
# TYPE inquisitor_collector_success gauge
inquisitor_collector_success{collector="network",tier="fast"} 1
# HELP inquisitor_baseline_present 1 when a baseline has been captured for the collector
# TYPE inquisitor_baseline_present gauge
inquisitor_baseline_present{collector="network",tier="fast"} 0
```

## Alerting

Un jeu de règles Prometheus est livré dans `/usr/share/inquisitor/alerts/inquisitor.rules.yml`, à copier dans `/etc/prometheus/rules/`. Leur exploitation, les seuils, la règle de péremption par tier et les requêtes de tableau de bord sont décrits dans [docs/ALERTING.md](docs/ALERTING.md).

Les règles du collecteur `nginx` sont dans un fichier séparé, `/usr/share/inquisitor-nginx/alerts/inquisitor-nginx.rules.yml`, livré par le paquet `inquisitor-nginx` : un hôte sans ce paquet ne produit jamais ces séries, et charger des règles qui ne peuvent pas se déclencher ne fait qu'allonger la liste.

## Développement

| Cible | Effet |
|---|---|
| `make help` | liste les cibles et affiche la version |
| `make dev` | lance tous les collecteurs localement, métriques dans `build/metrics`, baseline jetable dans `build/baseline` |
| `make run` | affiche toutes les métriques sur stdout sans rien écrire |
| `make check` | enchaîne `make dev` puis valide le format des `.prom` produits |
| `make lint` | `pylint` et `mypy --strict` dans un venv temporaire |
| `make test` | `pytest` dans un venv temporaire |
| `make deb` | construit le paquet Debian dans `dist/` |
| `make push-deb` | reconstruit puis téléverse le `.deb` vers le dépôt de paquets |
| `make install` | installe dans `DESTDIR` (utilisé par `debian/rules`) |
| `make clean` | supprime les artefacts de build et le venv |

### Publication du paquet

`make push-deb` envoie `dist/inquisitor_<version>_all.deb` vers un dépôt compatible Gitea/Forgejo. Les valeurs du dépôt dans le `Makefile` sont des **exemples** (`deb.example.org`) : la cible refuse de s'exécuter tant qu'elles n'ont pas été remplacées, pour ne pas envoyer un paquet à un domaine appartenant à quelqu'un d'autre. Copiez `config.mk.example` en `config.mk` (ignoré par git) et renseignez-y le vrai dépôt, ou passez les variables en ligne de commande :

```bash
make push-deb DEB_REPO=packages.example.net DEB_REPO_USER=moi
```

| Variable | Rôle |
|---|---|
| `DEB_REPO` | hôte du dépôt |
| `DEB_REPO_USER` | utilisateur ou organisation propriétaire du dépôt |
| `DEB_REPO_DIST` | suite visée, `trixie` par défaut |
| `DEB_REPO_COMP` | composant, `main` par défaut |
| `DEB_REPO_CA` | certificat d'une AC privée ; vide, le magasin système est utilisé |
| `DEB_REPO_URL` | URL complète, à surcharger seulement pour un dépôt non compatible Gitea |

**Aucun identifiant ne figure dans le dépôt de code.** `curl` est appelé avec `--netrc` : le login et le jeton restent dans `~/.netrc` en mode 0600, donc jamais dans le `Makefile`, l'historique du shell ni la liste des processus d'une machine de build partagée. La cible reconstruit systématiquement le paquet avant de l'envoyer : publier un `.deb` qui ne correspond plus à l'arbre de travail est la façon la plus simple de laisser un hôte corrigé tourner avec le paquet non corrigé.

Le projet n'a **aucune dépendance hors bibliothèque standard Python**. C'est un choix de surface d'attaque : l'agent tourne en root sur toutes les machines, donc chaque dépendance tierce serait une chaîne d'approvisionnement de plus à qui accorder cette confiance. Les outils de développement (`pylint`, `mypy`, `pytest`) restent dans un venv jamais embarqué dans le paquet.

`make check` fait tourner `scripts/check-prom` sur la sortie : il refuse une série dupliquée, un nom de métrique déclaré avec deux `HELP` différents, un `TYPE` manquant et tout nom sans le préfixe `inquisitor_`. `node_exporter` rejette un scrape entier pour chacun de ces défauts, d'où la validation systématique.

## Limites connues

- **Baseline capturée en non-root.** Elle n'est pas comparable à un run en root : les fichiers illisibles pour un compte ordinaire sont enregistrés avec le marqueur `unreadable`, puis remontent avec un vrai hachage au premier run privilégié, et apparaissent donc comme modifiés. Capturez la baseline dans les mêmes conditions de privilège que les runs.
- **Détection d'orphelins de `fim`.** Elle ne connaît que `/etc/passwd` et `/etc/group`. Sur un hôte LDAP ou SSSD, chaque fichier appartenant à un compte annuaire paraît orphelin : mettez `check_orphans = false` dans la section `[fim]`, le compteur reste alors à 0 plutôt que de signaler un faux positif permanent.
- **`fim` voit les binaires setuid d'un chroot de service comme de nouveaux binaires setuid.** Un chroot tel que `/srv/dnsmasq` embarque ses propres copies de `dbus-daemon-launch-helper`, `ssh-keysign` ou `polkit-agent-helper-1`, et chaque reconstruction de l'image fait monter `inquisitor_fim_suid_unexpected`. Déclarez la racine dans `suid_chroot_paths` (section `[fim]`) : une copie dont l'original existe sur l'hôte avec les mêmes bits spéciaux bascule dans `inquisitor_fim_suid_chroot_exempt`, sans drapeau d'anomalie mais toujours comptée, tandis qu'un binaire setuid qui n'existe nulle part ailleurs reste signalé.
- **`logs` ne garde pas de baseline.** Il expose la taille et l'inode de chaque fichier surveillé ; c'est la règle d'alerting qui détecte la troncature, par un delta négatif de `inquisitor_logs_file_size_bytes` à inode constant. Une rotation ordinaire, elle, remet la taille à zéro *avec* un nouvel inode.
- **`packages` ne compte pas les fichiers `missing` de dpkg par défaut** (`include_missing = false`) : un hôte avec des règles `path-exclude`, ce qui inclut toute image de conteneur et toute installation minbase, en a des milliers de légitimes. Le compte reste visible dans `inquisitor_packages_dpkg_missing_files`, sans marqueur d'anomalie.
- **`fail2ban` est muet par défaut sur un fail2ban mort.** `fail2ban_expected` vaut `false`, parce que la plupart des hôtes ne font pas tourner fail2ban et qu'un contrôle qui alerte partout est un contrôle que tout le monde ignore. Conséquence : tant que l'option n'est pas passée à `true` dans la section `[fail2ban]`, un service arrêté ou un serveur mort ne remonte aucune anomalie et reste indiscernable d'un hôte où fail2ban n'a jamais été installé. Activez-la sur les hôtes où fail2ban fait partie de la défense. Dans le même esprit, `inquisitor_fail2ban_jails_missing` ne porte pas de drapeau d'anomalie : une jail disparue demande une règle d'alerting explicite.
- **`fail2ban` ne détecte pas un serveur vivant qui ne répond plus.** L'état est lu dans la base de bannissements et dans systemd, jamais sur le socket de contrôle : celui-ci tourne en mode 0700 sous un compte dédié depuis fail2ban 1.x, et s'y connecter exigerait d'accorder `CAP_DAC_OVERRIDE` à tout l'agent, c'est-à-dire le droit d'écrire sur n'importe quel fichier de l'hôte, pour un collecteur optionnel. `service_active` et `server_running` attrapent un serveur mort, pas un serveur bloqué, et les compteurs d'échecs par filtre n'ont jamais existé ailleurs que dans la mémoire du serveur.
- **`process` compte l'exécution depuis `/var/tmp` comme une anomalie, Ansible y pousse ses modules.** Quand un `become` vise un compte non privilégié, Ansible n'utilise pas son `remote_tmp` par défaut et dépose sa charge utile sous `/var/tmp`, d'où un `inquisitor_process_exe_in_temp` non nul en permanence. Pointez `remote_tmp` hors des `temp_dirs` ; à défaut seulement, exemptez le motif via `temp_exec_allowed` dans la section `[process]`, qui bascule ces processus dans `inquisitor_process_exe_in_temp_allowed`, sans drapeau d'anomalie mais toujours comptés.
- **`nginx` ne lance jamais `nginx -t`.** L'unité pose `ProtectSystem=strict` et n'accorde pas `CAP_DAC_OVERRIDE` : `/var/log` est en lecture seule pour l'agent, et un test de configuration ouvre en écriture chacun des journaux déclarés. Il échouerait faute de privilège et signalerait une configuration saine comme cassée. La posture est donc lue dans le texte de la configuration, ce qui a une conséquence : les directives `include` ne sont pas suivies. Un hôte qui range ses `server` ailleurs que dans `nginx.conf`, `conf.d/*.conf` et `sites-enabled/*` doit étendre `config_files`, sinon `server_tokens_on` et `autoindex_directives` décrivent une configuration qu'ils n'ont jamais lue.
- **`nginx` ne marque pas les constats volumétriques comme des anomalies.** Un serveur exposé à internet voit du scan en permanence, et verser ce compte dans `inquisitor_collector_anomalies` enterrerait tous les autres constats de l'hôte sous le bruit de fond. Seuls les constats bornés portent le drapeau : journal disparu, version annoncée, listing ouvert, `access_log off`, protocole TLS faible. Le volume reste exposé en gauges, et ce sont les règles d'alerting livrées qui portent les seuils — donc un scan ne déclenche rien tant que ces règles ne sont pas chargées.
- **`nginx` ne comprend que deux formats de journal**, `combined` et un `log_format` JSON. Un format maison fait monter `inquisitor_nginx_parse_failures_recent` au lieu de produire des comptes faux en silence, mais il n'est pas parsé pour autant. De même, un journal plus bavard que `max_read_bytes` sur la fenêtre met `inquisitor_nginx_window_truncated` à 1 : les comptes sont alors un minorant.
- **Changer `auth_window` (`accounts`) ou `event_window` (`logs`, `nginx`) déplace la valeur du label `window`** porté par les métriques `*_recent`. Toute requête ou règle qui filtre sur ce label doit être mise à jour en même temps ; gardez la valeur alignée entre les hôtes d'un même parc. Les seuils des règles `inquisitor-nginx` sont calibrés pour une heure.
