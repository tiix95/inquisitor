# Collecteur `accounts`

Surveille la surface d'identité de l'hôte : la base des comptes, les clés SSH et les règles sudo qui transforment un compte en porte d'entrée, plus une fenêtre glissante des résultats d'authentification SSH. L'attaque visée est la création ou le détournement d'un accès : un second compte d'UID 0, un compte système à qui on rend un shell, une clé publique ajoutée dans un `authorized_keys`, une règle `NOPASSWD` glissée dans `/etc/sudoers.d`, une campagne de force brute sur SSH.

Les bases comptes et groupes sont lues par `getent`, afin de voir aussi les comptes LDAP et SSSD, avec un repli sur `/etc/passwd` et `/etc/group`. Le hachage de `/etc/sudoers` et de `/etc/ssh/sshd_config` appartient au collecteur `fim` : ici, seul le contenu interprété est lu. Aucune clé publique n'atteint jamais une métrique, un label ou la baseline : seul le blob base64 est haché, et c'est l'empreinte qui est comparée.

Tier : `slow`, unité `inquisitor@slow.service`, toutes les 5 minutes. Section de configuration : `[accounts]`.

## Options

| Option | Défaut | Effet |
|---|---|---|
| `system_uid_max` | `1000` | Premier UID considéré comme un compte humain. En dessous, un compte système n'est pas censé posséder un shell de login. |
| `allowed_system_shell_accounts` | `root, sync` | Comptes système autorisés à posséder un shell de login. |
| `watch_users` | (vide) | Comptes dont les `authorized_keys` sont lues. Vide signifie root plus tout compte d'UID supérieur ou égal à `system_uid_max` possédant un répertoire personnel existant. |
| `per_user_key_counts` | `false` | Expose aussi le compte de clés par compte, en `ssh_authorized_keys{user=...}`. Désactivé par défaut : le label est non borné sur un hôte à nombreux comptes. |
| `sudo_groups` | `sudo, admin` | Groupes dont l'appartenance donne des droits administratifs sur cet hôte. Le collecteur `process` lit la même option ici pour exempter les répertoires personnels de ces membres, voir [`inquisitor_process_root_cwd_allowed`](../process/inquisitor_process_root_cwd_allowed.md). |
| `sudoers_files` | `/etc/sudoers, /etc/sudoers.d/*` | Fichiers analysés à la recherche de règles NOPASSWD. |
| `auth_window` | `1h` | Largeur de la fenêtre d'authentification, passée telle quelle à `journalctl --since` et reprise comme valeur du label `window`. |
| `auth_log` | `/var/log/auth.log` | Fichier lu quand `journalctl` est indisponible. |
| `command_timeout` | `20` | Secondes accordées à chaque commande externe. |

## Métriques

| Métrique | Anomalie | Alerte | Ce qu'elle mesure |
|---|---|---|---|
| [`inquisitor_accounts_tool_unavailable`](inquisitor_accounts_tool_unavailable.md) | non | aucune | 1 quand `getent`, `journalctl` ou `who` est absent ou a refusé. |
| [`inquisitor_accounts_total`](inquisitor_accounts_total.md) | non | aucune | Comptes présents dans la base des comptes. |
| [`inquisitor_accounts_uid0`](inquisitor_accounts_uid0.md) | non | aucune | Comptes dont l'UID vaut 0. |
| [`inquisitor_accounts_uid0_extra`](inquisitor_accounts_uid0_extra.md) | **oui** | `InquisitorRootAccountAdded` (critical) | Comptes d'UID 0 au-delà de root lui-même. |
| [`inquisitor_accounts_with_login_shell`](inquisitor_accounts_with_login_shell.md) | non | aucune | Comptes possédant un shell interactif. |
| [`inquisitor_accounts_duplicate_uid`](inquisitor_accounts_duplicate_uid.md) | **oui** | `InquisitorAnomalyReported` (info) | Entrées de comptes partageant un UID avec une autre entrée. |
| [`inquisitor_accounts_system_accounts_with_shell`](inquisitor_accounts_system_accounts_with_shell.md) | **oui** | `InquisitorAnomalyReported` (info) | Comptes système possédant un shell de login sans y être autorisés. |
| [`inquisitor_accounts_unexpected`](inquisitor_accounts_unexpected.md) | **oui** | `InquisitorAnomalyReported` (info) | Comptes absents de la baseline, ou dont l'UID ou le shell a changé. |
| [`inquisitor_accounts_missing`](inquisitor_accounts_missing.md) | non | aucune | Comptes de la baseline qui ont disparu. |
| [`inquisitor_accounts_shadow_unreadable`](inquisitor_accounts_shadow_unreadable.md) | non | aucune | 1 quand `/etc/shadow` est illisible, donc l'état des mots de passe est inconnu. |
| [`inquisitor_accounts_empty_password_accounts`](inquisitor_accounts_empty_password_accounts.md) | **oui** | `InquisitorEmptyPasswordAccount` (critical) | Comptes dont le champ mot de passe est vide. |
| [`inquisitor_accounts_locked_accounts`](inquisitor_accounts_locked_accounts.md) | non | aucune | Comptes dont le mot de passe est verrouillé. |
| [`inquisitor_accounts_ssh_authorized_keys`](inquisitor_accounts_ssh_authorized_keys.md) | non | aucune | Clés SSH autorisées détenues par le compte, si `per_user_key_counts` est vrai. |
| [`inquisitor_accounts_ssh_authorized_keys_total`](inquisitor_accounts_ssh_authorized_keys_total.md) | non | aucune | Clés SSH autorisées, tous comptes surveillés confondus. |
| [`inquisitor_accounts_ssh_authorized_keys_unexpected`](inquisitor_accounts_ssh_authorized_keys_unexpected.md) | **oui** | `InquisitorSshKeyAdded` (warning) | Clés SSH autorisées absentes de la baseline. |
| [`inquisitor_accounts_ssh_authorized_keys_missing`](inquisitor_accounts_ssh_authorized_keys_missing.md) | non | aucune | Clés SSH autorisées de la baseline qui ont disparu. |
| [`inquisitor_accounts_sudoers_unreadable`](inquisitor_accounts_sudoers_unreadable.md) | non | aucune | 1 quand aucun fichier sudoers n'a pu être lu. |
| [`inquisitor_accounts_sudo_nopasswd_rules`](inquisitor_accounts_sudo_nopasswd_rules.md) | non | aucune | Règles sudo accordant une commande sans mot de passe. |
| [`inquisitor_accounts_sudo_nopasswd_rules_changed`](inquisitor_accounts_sudo_nopasswd_rules_changed.md) | **oui** | `InquisitorSudoRulesChanged` (warning) | 1 quand l'ensemble des règles NOPASSWD diffère de la baseline. |
| [`inquisitor_accounts_sudoers_total`](inquisitor_accounts_sudoers_total.md) | non | aucune | Comptes membres d'un groupe administratif. |
| [`inquisitor_accounts_sudoers_unexpected`](inquisitor_accounts_sudoers_unexpected.md) | **oui** | `InquisitorSudoRulesChanged` (warning) | Membres de groupe administratif absents de la baseline. |
| [`inquisitor_accounts_sudoers_missing`](inquisitor_accounts_sudoers_missing.md) | non | aucune | Membres administratifs de la baseline qui ont disparu. |
| [`inquisitor_accounts_auth_failures_recent`](inquisitor_accounts_auth_failures_recent.md) | non | `InquisitorBruteForce` (info) | Échecs d'authentification SSH observés sur la fenêtre. |
| [`inquisitor_accounts_auth_accepted_recent`](inquisitor_accounts_auth_accepted_recent.md) | non | aucune | Authentifications SSH acceptées sur la fenêtre. |
| [`inquisitor_accounts_auth_invalid_user_recent`](inquisitor_accounts_auth_invalid_user_recent.md) | non | aucune | Tentatives SSH contre un compte inexistant sur la fenêtre. |
| [`inquisitor_accounts_sessions_active`](inquisitor_accounts_sessions_active.md) | non | aucune | Sessions interactives actuellement ouvertes. |
| [`inquisitor_accounts_sessions_root`](inquisitor_accounts_sessions_root.md) | non | aucune | Sessions interactives actuellement ouvertes en root. |

## Faux positifs connus

- **Un hôte exposé sur Internet** voit `auth_failures_recent` et `auth_invalid_user_recent` rester élevés en permanence sous le bruit de fond des scanners. C'est pour cela qu'aucune des trois séries d'authentification ne porte le drapeau d'anomalie : seul un seuil par site a du sens.
- **Changer `auth_window`** déplace la valeur du label `window` et change ce que signifie un seuil : 100 échecs en une heure et 100 échecs en un jour ne sont pas le même événement. Gardez la valeur alignée entre les hôtes d'un même parc.
- **Un déploiement par Ansible, un pipeline CI ou une rotation de clés** fait apparaître des clés dans `ssh_authorized_keys_unexpected`. Recapturez la baseline après l'opération.
- **Un compte système avec un shell par conception** (`sync` est déjà exempté, mais certains paquets en ajoutent) alimente `system_accounts_with_shell` : ajoutez son nom à `allowed_system_shell_accounts`.
- **Les règles `NOPASSWD` livrées par un paquet** (sauvegarde, supervision) comptent dans `sudo_nopasswd_rules` sans être anormales. Seul le changement de l'ensemble porte le drapeau d'anomalie, donc la recapture de la baseline suffit à le taire.
- **Un agent sans accès à `/etc/shadow`** met `shadow_unreadable` à 1 : c'est un collecteur dégradé. Les deux compteurs de mots de passe ne sont alors pas émis du tout, et non à zéro.

Recapture de la baseline de ce collecteur :

```bash
inquisitor baseline --collector accounts
```

## Voir aussi

- [Le guide d'alerting](../../ALERTING.md), et sa méthode de triage pas à pas : [Trouver l'origine d'un constat](../../ALERTING.md#trouver-lorigine-dun-constat).
- [L'index de la documentation](../../README.md).
