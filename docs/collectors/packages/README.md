# Collecteur `packages`

Ce collecteur est le versant provenance de l'agent : il demande à dpkg si les fichiers livrés correspondent toujours à ce qu'il a enregistré, si les binaires des répertoires du PATH appartiennent à un paquet, quels paquets sont installés, quel retard l'hôte a pris sur les mises à jour, et si les dépôts de confiance ont changé. Ce que dpkg ignore (un binaire posé à la main, un dépôt ajouté hier) est précisément ce qui est remonté. Il ne modifie jamais rien : chaque invocation d'apt se fait en mode simulation, donc aucun verrou en écriture n'est pris.

Installer ou retirer un paquet est un acte d'administration ordinaire, donc l'inventaire ne porte pas de drapeau d'anomalie. Ce qui en porte un, c'est l'altération d'un fichier livré par dpkg, un binaire n'appartenant à aucun paquet, et un changement de dépôt.

Tier : `daily`. Section de configuration : `[packages]`.

## Options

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

## Métriques

| Métrique | Anomalie | Alerte | Ce qu'elle mesure |
|---|---|---|---|
| [`inquisitor_packages_tool_unavailable`](inquisitor_packages_tool_unavailable.md) | non | aucune | 1 quand dpkg est absent : tous les contrôles de provenance sont sautés. |
| [`inquisitor_packages_dpkg_verify_unavailable`](inquisitor_packages_dpkg_verify_unavailable.md) | non | aucune | 1 quand `dpkg -V` n'a pas pu s'exécuter ou a expiré, donc aucun fichier n'a été vérifié. |
| [`inquisitor_packages_dpkg_modified_files`](inquisitor_packages_dpkg_modified_files.md) | **oui** | `InquisitorPackagedFileModified` | Fichiers empaquetés dont le contenu ne correspond plus à dpkg. |
| [`inquisitor_packages_dpkg_modified_packages`](inquisitor_packages_dpkg_modified_packages.md) | non | aucune | Paquets possédant au moins un fichier modifié. |
| [`inquisitor_packages_dpkg_modified_conffiles`](inquisitor_packages_dpkg_modified_conffiles.md) | non | aucune | Fichiers de configuration modifiés, qui changent légitimement. |
| [`inquisitor_packages_dpkg_missing_files`](inquisitor_packages_dpkg_missing_files.md) | non | aucune | Fichiers empaquetés que dpkg signale comme absents. |
| [`inquisitor_packages_binaries_scanned`](inquisitor_packages_binaries_scanned.md) | non | aucune | Binaires dont l'appartenance à un paquet a été vérifiée. |
| [`inquisitor_packages_unpackaged_binaries`](inquisitor_packages_unpackaged_binaries.md) | **oui** | `InquisitorAnomalyReported` | Binaires des répertoires du PATH n'appartenant à aucun paquet. |
| [`inquisitor_packages_packages_installed`](inquisitor_packages_packages_installed.md) | non | aucune | Paquets installés. |
| [`inquisitor_packages_packages_unexpected`](inquisitor_packages_packages_unexpected.md) | non | aucune | Paquets installés absents de la baseline. |
| [`inquisitor_packages_packages_removed`](inquisitor_packages_packages_removed.md) | non | aucune | Paquets de la baseline qui ne sont plus installés. |
| [`inquisitor_packages_packages_held`](inquisitor_packages_packages_held.md) | non | aucune | Paquets bloqués en mise à jour. |
| [`inquisitor_packages_updates_unavailable`](inquisitor_packages_updates_unavailable.md) | non | aucune | 1 quand les mises à jour en attente n'ont pas pu être simulées. |
| [`inquisitor_packages_updates_pending`](inquisitor_packages_updates_pending.md) | non | aucune | Paquets qu'une mise à jour installerait. |
| [`inquisitor_packages_security_updates_pending`](inquisitor_packages_security_updates_pending.md) | non | aucune | Mises à jour en attente provenant d'un dépôt de sécurité. |
| [`inquisitor_packages_sources_changed`](inquisitor_packages_sources_changed.md) | **oui** | `InquisitorAnomalyReported` | 1 quand les définitions de dépôts diffèrent de la baseline. |
| [`inquisitor_packages_untrusted_repositories`](inquisitor_packages_untrusted_repositories.md) | **oui** | `InquisitorAnomalyReported` | Dépôts déclarés `trusted` ou autorisés à être non signés. |
| [`inquisitor_packages_apt_update_age_seconds`](inquisitor_packages_apt_update_age_seconds.md) | non | aucune | Secondes depuis le dernier rafraîchissement des index de paquets. |
| [`inquisitor_packages_unattended_upgrades_age_seconds`](inquisitor_packages_unattended_upgrades_age_seconds.md) | non | aucune | Secondes depuis la dernière exécution d'unattended-upgrades. |

## Faux positifs connus

- **Un hôte construit avec des règles `path-exclude`** — toute image de conteneur, toute installation minbase — manque légitimement des milliers de fichiers de documentation. C'est pourquoi `include_missing` reste à `false` : le compte reste visible dans `inquisitor_packages_dpkg_missing_files`, sans drapeau d'anomalie. Alertez dessus directement sur les hôtes où un fichier empaqueté manquant a un sens.
- **Les conffiles modifiés** sont la normale sur tout hôte configuré : ils sont exclus par défaut de `dpkg_modified_files` et comptés dans `dpkg_modified_conffiles`.
- **Un binaire déposé par `pip`, `npm`, `cargo` ou un installateur maison** dans `/usr/bin` ou `/usr/local/bin` compte dans `unpackaged_binaries`. Ajoutez son préfixe à `unpackaged_allowed_prefixes`, ou installez-le hors des répertoires de `path_dirs`.
- **Toute modification légitime de `/etc/apt/sources.list.d`** (ajout d'un miroir, passage à une nouvelle version stable) met `sources_changed` à 1 jusqu'à la recapture de la baseline.
- **Un dépôt local volontairement non signé** alimente `untrusted_repositories` en permanence : il n'y a pas d'option d'exemption, c'est le seuil de la règle d'alerting qui doit l'absorber.
- **`dpkg -V` est long.** Sur un hôte à gros volume de paquets, la commande peut dépasser `verify_timeout` ; `dpkg_verify_unavailable` passe alors à 1 et aucun fichier n'est vérifié du tout, ce qui n'est pas un zéro rassurant mais une absence de contrôle.

## Voir aussi

- [Le guide d'alerting](../../ALERTING.md), et sa méthode de triage « [Trouver l'origine d'un constat](../../ALERTING.md#trouver-lorigine-dun-constat) ».
- [L'index de la documentation](../../README.md).
