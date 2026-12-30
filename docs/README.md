# Documentation d'Inquisitor

La documentation est organisée comme l'agent : un répertoire par collecteur, et dans chaque répertoire **une fiche par métrique**, nommée du nom complet de la métrique.

## Par où commencer

| Situation | Où aller |
|---|---|
| Une alerte a sonné | La fiche de la métrique citée dans son `expr` : `collectors/<collecteur>/<nom de la métrique>.md` |
| Je veux la méthode de triage, de l'alerte jusqu'au fait brut | [ALERTING.md](ALERTING.md), section « Trouver l'origine d'un constat » |
| Je découvre un collecteur | Le `README.md` de son répertoire |
| J'installe ou je configure l'agent | Le [README du projet](../README.md) |

Le reflexe du quotidien tient en une ligne : copier le nom de la métrique depuis l'alerte, ouvrir le fichier qui porte ce nom.

```bash
ls docs/collectors/*/inquisitor_accounts_uid0_extra.md
```

## Les collecteurs

| Collecteur | Tier | Métriques | Périmètre |
|---|---|---|---|
| [`kernel`](collectors/kernel/README.md) | `fast` | 32 | De quoi le noyau est fait en ce moment : modules, taint, sysctl de sécurité, LSM, lockdown, hooks userland |
| [`process`](collectors/process/README.md) | `fast` | 16 | Exécution suspecte pendant qu'elle tourne encore : binaire supprimé, binaire remplacé sur le disque, mémoire anonyme, faux thread noyau, traçage |
| [`network`](collectors/network/README.md) | `fast` | 22 | Surface joignable de l'hôte et chemin que prennent les paquets pour en sortir |
| [`accounts`](collectors/accounts/README.md) | `slow` | 27 | Identité : base des comptes, clés SSH, droits sudo, fenêtre d'authentification, sessions ouvertes |
| [`fail2ban`](collectors/fail2ban/README.md) | `slow` | 15 | Santé de la contre-mesure anti-force-brute : service, processus serveur, jails, base de bannissements |
| [`logs`](collectors/logs/README.md) | `slow` | 24 | Intégrité de la machinerie qui enregistre les preuves, jamais les preuves elles-mêmes |
| [`nginx`](collectors/nginx/README.md) | `slow` | 30 | Ce que les journaux du serveur web racontent sur une fenêtre glissante, et les directives qui l'affaiblissent. Paquet séparé `inquisitor-nginx` |
| [`persistence`](collectors/persistence/README.md) | `slow` | 24 | Tous les endroits depuis lesquels du code peut redémarrer |
| [`fim`](collectors/fim/README.md) | `daily` | 18 | Empreintes des fichiers de configuration critiques et permissions dangereuses du système de fichiers |
| [`packages`](collectors/packages/README.md) | `daily` | 19 | Provenance : ce que dpkg sait, ce qu'il ignore, et ce qui est en attente |
| [`meta`](collectors/meta/README.md) | — | 11 | Santé de l'agent lui-même, écrite par le runner : si la mesure est perdue, les constats ne veulent rien dire |

### Les trois cadences

| Tier | Intervalle | Unité | Ce que la cadence autorise |
|---|---|---|---|
| `fast` | 1 minute | `inquisitor@fast.service` | Lectures de `/proc` et `/sys`, deux commandes au plus, run sous la seconde |
| `slow` | 5 minutes | `inquisitor@slow.service` | Commandes externes (`getent`, `journalctl`, `systemctl`, `who`) et hachage de quelques centaines de fichiers |
| `daily` | quotidien | `inquisitor@daily.service` | Parcours du système de fichiers et `dpkg -V`, qui se comptent en minutes de lecture disque |

Le découpage suit le coût du collecteur, pas l'importance du signal. Le tier détermine aussi quel journal lire en triage.

## Comment lire une fiche

Toutes les fiches ont la même forme :

- un tableau d'en-tête : collecteur et tier, type, labels, drapeau d'anomalie, alerte associée, option qui la gouverne ;
- **Ce qu'elle mesure** : ce qui est lu sur l'hôte, ce que la valeur compte, à partir de quand c'est anormal ;
- **Alerte associée** : la règle, son expression, sa sévérité et la raison de son délai — ou l'absence de règle dédiée ;
- **Trouver la source** : les commandes à taper, dans l'ordre ;
- **Faux positif** : l'option à régler ou la baseline à recapturer.

## Conventions

Une métrique est nommée `inquisitor_<collecteur>_<métrique>` ; les métriques du runner n'ont pas de segment de collecteur. Toutes sont des gauges, sans exception : un suffixe `_total` désigne un agrégat sur l'instant, jamais un compteur monotone, et se lit donc par sa valeur, pas par un `increase()`.

| Forme du nom | Sens |
|---|---|
| `<sujet>_unexpected`, `<sujet>_changed` | Apparu ou modifié depuis la baseline. Marqué anomalie, sauf `inquisitor_packages_packages_unexpected` : installer un paquet est un acte d'administration ordinaire. |
| `<sujet>_missing` | Disparu depuis la baseline. En règle générale pas une anomalie : un retrait est le plus souvent une opération d'administration. Exception, `inquisitor_fim_files_missing`. |
| `<sujet>_total`, `<sujet>_<pluriel>` | Inventaire courant, sans jugement. |
| `<sujet>_unavailable`, `tool_unavailable{tool=...}`, `<sujet>_unreadable` | **Le collecteur est dégradé, pas l'hôte.** La valeur 1 veut dire « je n'ai pas pu regarder », jamais « j'ai trouvé quelque chose ». |

### Le drapeau d'anomalie

La valeur de toutes les métriques marquées anomalie d'un collecteur est sommée dans `inquisitor_collector_anomalies{collector,tier}`. C'est la porte d'entrée de l'alerting de premier niveau : une règle sur cette seule série suffit à ne jamais rester aveugle, les règles dédiées ne faisant qu'affiner la sévérité et le délai. Une anomalie est un constat sur l'hôte, jamais une panne de l'agent.

### Le principe de baseline

La baseline est ce à quoi l'hôte ressemblait quand il était digne de confiance : un fichier JSON par collecteur dans `/var/lib/inquisitor/baseline/`. Un contrôle qui en dépend reste **muet** tant que `inquisitor baseline` n'a pas été exécuté, puisqu'au premier run chaque entrée paraîtrait nouvelle. Une série absente sur un hôte neuf est donc normale, et `inquisitor_baseline_present` vaut alors 0.

Pendant un run de collecte, un collecteur ne fait que *préparer* ses observations ; seule la sous-commande `baseline` les écrit sur disque. Le contenu d'un fichier est suivi par une entrée `chemin:empreinte`, de sorte qu'une modification apparaît comme une entrée nouvelle ; au-delà de `max_hash_bytes` (4 Mio par défaut), l'entrée devient `chemin:taille:mtime`.

Deux collecteurs s'écartent de la règle du silence et publient `0` au lieu de ne rien émettre tant qu'aucune baseline n'existe : `fim` (`files_mismatch_total`, `files_missing`, `suid_unexpected`, `suid_missing`, `immutable_changed`) et `packages` (`packages_unexpected`, `packages_removed`, `sources_changed`).

### Cardinalité

Les labels sont fermés par construction (`tool`, `proto`, `bit`, `mode`, `lsm`, `tier`, `collector`) ou bornés par une option de configuration (`path`, `file`, `dir`, `key`, `service`, `window`, `user`). Aucun détail par PID, par paquet ou par chemin découvert au cours d'un parcours ne devient un label : il part dans le journal, et seul le compteur agrégé est exposé. C'est pourquoi le triage passe toujours par le journal du tier.

## Dépendance aux outils externes

Deux collecteurs ne dépendent d'**aucun** binaire externe : `kernel` et `process` ne lisent que `/proc` et `/sys`, et n'exposent donc aucune métrique `tool_unavailable`. Les huit autres appellent des commandes, et le comportement en leur absence n'est pas uniforme : la règle générale est qu'un outil absent produit `inquisitor_<collecteur>_tool_unavailable{tool=...}` à 1 et que le contrôle concerné est **sauté** plutôt que de faire échouer le collecteur, avec les écarts ci-dessous.

Un détail d'implémentation gouverne tout cela : `run_command` distingue `executed` (le binaire a pu être lancé) de `ok` (il a été lancé *et* a rendu 0). Un binaire absent, un timeout et un refus de privilège ne sont donc pas toujours traités de la même façon.

| Collecteur | Outil | Métrique émise quand il manque | Conséquence |
|---|---|---|---|
| `network` | `ss` | `inquisitor_network_tool_unavailable{tool="ss"}` = 1 | Aucune perte : repli sur `/proc/net/tcp`, `tcp6`, `udp`, `udp6`. La métrique est toujours émise, à 0 ou à 1. |
| `network` | `nft` | `inquisitor_network_tool_unavailable{tool="nft"}` = 1 | Les quatre métriques de pare-feu ne sont pas émises. |
| `accounts` | `getent` | `inquisitor_accounts_tool_unavailable{tool="getent"}` = 1 | Repli sur `/etc/passwd`. La valeur ne vaut 1 que si la liste finale de comptes est **vide**, donc si le repli a lui aussi échoué : la métrique dit « aucune base de comptes lisible », pas « getent manque ». Le repli de `getent group` sur `/etc/group` n'est signalé par aucune métrique. |
| `accounts` | `journalctl` | `inquisitor_accounts_tool_unavailable{tool="journalctl"}` = 1 | Repli sur la queue de `auth_log`, filtrée par horodatage. Les trois gauges `auth_*_recent` restent émises. |
| `accounts` | `who` | `inquisitor_accounts_tool_unavailable{tool="who"}` = 1 | `sessions_active` et `sessions_root` ne sont pas émises. |
| `fail2ban` | `systemctl` | `inquisitor_fail2ban_tool_unavailable{tool="systemctl"}` = 1 | `service_active` et `service_inactive` ne sont pas émises ; le reste de la collecte continue, le processus serveur étant vu par son fichier pid et les jails lues dans la base. |
| `fail2ban` | `/etc/fail2ban` | `inquisitor_fail2ban_tool_unavailable{tool="fail2ban"}` = 1 | Rien d'autre n'est émis, pas même le contrôle de service : un hôte sans fail2ban reste silencieux. `server_dead` est tout de même émise à 1 quand `fail2ban_expected` est vrai. Base présente mais **illisible** : c'est `inquisitor_fail2ban_database_unreadable` qui le dit, avec le drapeau d'anomalie et sans dépendre de `fail2ban_expected`. |
| `logs` | `journalctl` | `inquisitor_logs_tool_unavailable{tool="journalctl"}` = 1 | Occupation disque, boots, purge et événements noyau sautés. `journal_files` reste émise. |
| `logs` | `auditctl` | `inquisitor_logs_tool_unavailable{tool="auditctl"}` = 1 | Toutes les métriques d'audit sautées, sauf `audit_missing` quand `audit_expected` est vrai, qui passe alors à 1 avec le drapeau d'anomalie. Un `auditctl` installé qui **refuse** la lecture d'état, faute de `CAP_AUDIT_CONTROL`, est un cas distinct : `inquisitor_logs_audit_unreadable` passe à 1, et aucune métrique d'audit n'est émise, pas même `audit_missing` à 0. |
| `logs` | `systemctl` | `inquisitor_logs_tool_unavailable{tool="systemctl"}` = 1 | `audit_service_active`, `logging_service_active` et `logging_services_inactive` ne sont pas émises. |
| `nginx` | `systemctl` | **aucune métrique** | Écart à la règle : ce collecteur n'a pas de métrique `tool_unavailable`. `systemctl` est sa seule commande externe, et son absence donne `inquisitor_nginx_service_active` à 0, indiscernable d'un nginx arrêté. Tout le reste est lu dans des fichiers. |
| `persistence` | `systemctl` | `inquisitor_persistence_tool_unavailable{tool="systemctl"}` = 1 | L'inventaire des unités activées **et** le comptage des timers sont sautés ; les autres familles restent évaluées. |
| `persistence` | runtime de conteneurs | **aucune métrique** quand le binaire n'est pas installé | Écart à la règle : l'absence est seulement journalisée en `info`. `tool_unavailable{tool="podman"}` n'est émise que si le binaire existe et que `ps` **refuse**. |
| `fim` | `lsattr` | `inquisitor_fim_lsattr_unavailable` = 1 | Écart de nommage : ce collecteur n'a pas de métrique `tool_unavailable`. `immutable_changed` n'est pas émise. |
| `packages` | `dpkg` | `inquisitor_packages_tool_unavailable{tool="dpkg"}` = 1 | Tous les contrôles de provenance sautés ; seules `sources_changed` et `untrusted_repositories` restent émises. |
| `packages` | `dpkg -V` | `inquisitor_packages_dpkg_verify_unavailable` = 1 | Écart de nommage : métrique dédiée plutôt qu'un label `tool`, l'échec étant le plus souvent un timeout. |
| `packages` | `apt-get` / `apt` | `inquisitor_packages_updates_unavailable` = 1 | Émise seulement quand les **deux** frontaux échouent. |
| `packages` | `apt-mark` | **aucune métrique** | `packages_held` n'est simplement pas émise. |
| `packages` | `dpkg-query` | **aucune métrique** | `packages_installed` vaut 0 et la comparaison d'inventaire n'est pas faite. |

Aucune de ces métriques ne porte le drapeau d'anomalie. Trois séries *accompagnent* pourtant une indisponibilité avec le drapeau. Deux le font pour la même raison — sur un hôte où l'outil est déclaré requis, son absence est un constat sur l'hôte et non une limite de l'agent : `inquisitor_logs_audit_missing` quand `audit_expected = true`, et `inquisitor_fail2ban_server_dead` quand `fail2ban_expected = true`. La troisième, `inquisitor_fail2ban_database_unreadable`, répond à un autre cas et ne dépend d'aucune option : une source présente que l'agent n'arrive pas à lire n'est ni une absence d'outil, ni un constat sur l'hôte, c'est l'agent qui a perdu sa visibilité. La valeur 1 d'une métrique de disponibilité veut dire « je n'ai pas pu regarder », jamais « j'ai trouvé quelque chose » : un zéro sur un collecteur dégradé est une absence de contrôle, pas une absence de problème.
