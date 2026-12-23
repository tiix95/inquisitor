# Collecteur `network`

Surveille la surface joignable de l'hôte et le chemin que prennent les paquets
pour en sortir : sockets en écoute, inventaire des interfaces, ruleset
nftables, table ARP et route par défaut. L'attaque visée est l'exposition :
une porte dérobée qui écoute un port, une interface mise en mode promiscuous,
un pare-feu vidé, une route ou une MAC de passerelle détournée.

Les paramètres noyau (`ip_forward`, `rp_filter`...) appartiennent au
collecteur `kernel`, les empreintes de fichiers de configuration à `fim`. Le
seul état lu ici qui ne soit ni une socket ni un lien est le ruleset nftables,
qui vit dans le noyau et non dans un fichier.

Tier : `fast`, exécuté chaque minute par `inquisitor-fast.timer`.
Section de configuration : `[network]`.

## Options

| Option | Défaut | Effet |
|---|---|---|
| `allowed_listen_ports` | (vide) | Liste des endpoints attendus, en `proto/port` (`tcp/22`) ou en port nu pour n'importe quel protocole. Renseignée, elle prime sur la baseline pour `listen_unexpected` et `listen_missing` ; vide, c'est la baseline capturée qui sert de référence. |
| `command_timeout` | `5` | Secondes accordées à `ss` et à `nft`. Ce collecteur tourne chaque minute avec un budget sous la seconde : il n'hérite pas du délai généreux par défaut. |

## Métriques

| Métrique | Anomalie | Alerte | Ce qu'elle mesure |
|---|---|---|---|
| [`inquisitor_network_tool_unavailable`](inquisitor_network_tool_unavailable.md) | non | aucune | 1 quand `ss` ou `nft` est absent ou a refusé. |
| [`inquisitor_network_listen_sockets`](inquisitor_network_listen_sockets.md) | non | aucune | Endpoints distincts en écoute, par protocole. |
| [`inquisitor_network_listen_wildcard`](inquisitor_network_listen_wildcard.md) | non | aucune | Endpoints liés à toutes les adresses locales. |
| [`inquisitor_network_listen_unexpected`](inquisitor_network_listen_unexpected.md) | **oui** | `InquisitorUnexpectedListener` | Endpoints en écoute ni autorisés ni dans la baseline. |
| [`inquisitor_network_listen_missing`](inquisitor_network_listen_missing.md) | non | aucune | Endpoints attendus qui n'écoutent plus. |
| [`inquisitor_network_established_total`](inquisitor_network_established_total.md) | non | aucune | Connexions TCP établies. |
| [`inquisitor_network_established_public`](inquisitor_network_established_public.md) | non | aucune | Connexions TCP établies vers un pair public. |
| [`inquisitor_network_interfaces_total`](inquisitor_network_interfaces_total.md) | non | aucune | Interfaces réseau présentes. |
| [`inquisitor_network_promiscuous_interfaces`](inquisitor_network_promiscuous_interfaces.md) | **oui** | `InquisitorAnomalyReported` | Interfaces en mode promiscuous. |
| [`inquisitor_network_interfaces_unexpected`](inquisitor_network_interfaces_unexpected.md) | **oui** | `InquisitorAnomalyReported` | Interfaces absentes de la baseline. |
| [`inquisitor_network_interfaces_missing`](inquisitor_network_interfaces_missing.md) | non | aucune | Interfaces de la baseline qui ont disparu. |
| [`inquisitor_network_firewall_rules`](inquisitor_network_firewall_rules.md) | non | aucune | Règles du ruleset nftables. |
| [`inquisitor_network_firewall_input_policy_accept`](inquisitor_network_firewall_input_policy_accept.md) | non | aucune | Chaînes filter sur le hook input en politique accept. |
| [`inquisitor_network_firewall_set_elements`](inquisitor_network_firewall_set_elements.md) | non | aucune | Entrées des sets nftables alimentés à l'exécution. |
| [`inquisitor_network_firewall_ruleset_changed`](inquisitor_network_firewall_ruleset_changed.md) | **oui** | `InquisitorFirewallRulesetChanged` | 1 quand le ruleset diffère de la baseline. |
| [`inquisitor_network_arp_entries`](inquisitor_network_arp_entries.md) | non | aucune | Entrées de la table ARP du noyau. |
| [`inquisitor_network_default_route_present`](inquisitor_network_default_route_present.md) | non | aucune | 1 quand l'hôte a une route par défaut. |
| [`inquisitor_network_default_route_changed`](inquisitor_network_default_route_changed.md) | **oui** | `InquisitorAnomalyReported` | 1 quand la route par défaut diffère de la baseline. |
| [`inquisitor_network_gateway_mac_changed`](inquisitor_network_gateway_mac_changed.md) | **oui** | `InquisitorAnomalyReported` | 1 quand la MAC de la passerelle diffère de la baseline. |

## Faux positifs connus

- **Un port éphémère en écoute** (service lié à un port haut variable, certains
  clients NFS ou RPC) apparaît dans `listen_unexpected` à chaque changement.
  Listez les ports réellement attendus dans `allowed_listen_ports` : la
  comparaison à la baseline est alors remplacée par une règle explicite.
- **Une interface de conteneur ou de VM** (`veth*`, `docker0`, `cni*`, `tap*`)
  apparaît et disparaît au gré des démarrages, et `interfaces_unexpected` suit
  ce mouvement. Aucune option ne filtre : recapturez la baseline une fois
  l'hôte dans son état de service nominal.
- **Toute modification légitime du pare-feu** met `firewall_ruleset_changed` à
  1 jusqu'à la recapture de la baseline. C'est voulu : un changement hostile ne
  doit pas redevenir la normale au scrape suivant.
- **Un changement de passerelle côté réseau** (bascule VRRP, remplacement d'un
  routeur) déclenche `gateway_mac_changed` exactement comme une usurpation ARP.
  Seule la corrélation avec la fenêtre de changement tranche.
- **`nft` absent** sur un hôte en iptables historique rend les cinq métriques
  de pare-feu muettes, avec `inquisitor_network_tool_unavailable{tool="nft"}` à
  1. Le collecteur est dégradé, pas l'hôte.

## Voir aussi

- [Le guide d'alerting](../../ALERTING.md), dont la méthode de triage
  [« Trouver l'origine d'un constat »](../../ALERTING.md#trouver-lorigine-dun-constat).
- [L'index de la documentation](../../README.md).
