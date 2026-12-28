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
| `allowed_listen_ports` | (vide) | Liste des endpoints attendus. Quatre formes : `port`, `proto/port` (`tcp/22`), `low-high` et `proto/low-high` (`tcp/5900-5999`). Sans protocole, l'entrée couvre tous les protocoles ; les bornes vont de 1 à 65535, la basse ne dépassant pas la haute. Un port unique est autorisé et attendu, donc il alimente `listen_missing` tant que rien n'écoute dessus ; une plage se contente d'autoriser et n'alimente jamais `listen_missing`. Une entrée qui n'est ni un port ni une plage est écartée et nommée dans un `warning` du journal. L'option prime sur la baseline pour `listen_unexpected` et `listen_missing` dès qu'une de ses entrées est exploitable ; vide, ou entièrement fautive, c'est la baseline capturée qui sert de référence. |
| `command_timeout` | `5` | Secondes accordées à `ss` et à `nft`. Ce collecteur tourne chaque minute avec un budget sous la seconde : il n'hérite pas du délai généreux par défaut. |
| `dynamic_interfaces` | (vide) | Motifs glob (`fnmatch`) des noms d'interfaces que l'hôte crée et détruit de lui-même : `vnet*` pour les taps libvirt, `vif*` sous Xen, `veth*` pour des conteneurs. Un nom correspondant sort de la comparaison à la baseline, et son mode promiscuous est compté dans `promiscuous_dynamic` au lieu de `promiscuous_interfaces`. Gardez chaque motif aussi étroit que l'hôte le permet : un nom exempté est aussi un nom qu'un attaquant peut choisir. |
| `dynamic_listeners` | (vide) | Comptes dont les sockets en écoute sortent de la comparaison. Deux formes : `uid:<numero>` et `user:<nom>`, chacune précédée facultativement d'un protocole (`udp/uid:13`, `udp/user:proxy`). Le préfixe `uid:` ou `user:` est obligatoire, pour qu'une entrée ne se lise jamais comme le `proto/port` d'`allowed_listen_ports` ; sans protocole, l'entrée couvre tous les protocoles, donc les services TCP du compte quittent aussi la comparaison. L'uid 0 est refusé : il possède l'essentiel de ce qui écoute, et c'est l'uid que porte une socket au propriétaire illisible. Une clé `proto/port` n'est exemptée que si toutes les sockets qui la portent appartiennent à un compte exempté. Une clé exemptée n'alimente ni `listen_unexpected` ni la baseline, elle répond quand même à une entrée d'`allowed_listen_ports` et reste comptée dans `listen_sockets`, `listen_wildcard` et `listen_dynamic`. Une entrée ni analysable ni résoluble est écartée et nommée dans un `warning` du journal. |

## Métriques

| Métrique | Anomalie | Alerte | Ce qu'elle mesure |
|---|---|---|---|
| [`inquisitor_network_tool_unavailable`](inquisitor_network_tool_unavailable.md) | non | aucune | 1 quand `ss` ou `nft` est absent ou a refusé. |
| [`inquisitor_network_listen_sockets`](inquisitor_network_listen_sockets.md) | non | aucune | Endpoints distincts en écoute, par protocole. |
| [`inquisitor_network_listen_wildcard`](inquisitor_network_listen_wildcard.md) | non | aucune | Endpoints liés à toutes les adresses locales. |
| [`inquisitor_network_listen_dynamic`](inquisitor_network_listen_dynamic.md) | non | aucune | Endpoints dont toutes les sockets appartiennent à un compte de `dynamic_listeners`. |
| [`inquisitor_network_listen_unexpected`](inquisitor_network_listen_unexpected.md) | **oui** | `InquisitorUnexpectedListener` | Endpoints en écoute ni autorisés ni dans la baseline. |
| [`inquisitor_network_listen_missing`](inquisitor_network_listen_missing.md) | non | aucune | Endpoints attendus qui n'écoutent plus. |
| [`inquisitor_network_established_total`](inquisitor_network_established_total.md) | non | aucune | Connexions TCP établies. |
| [`inquisitor_network_established_public`](inquisitor_network_established_public.md) | non | aucune | Connexions TCP établies vers un pair public. |
| [`inquisitor_network_interfaces_total`](inquisitor_network_interfaces_total.md) | non | aucune | Interfaces réseau présentes. |
| [`inquisitor_network_interfaces_dynamic`](inquisitor_network_interfaces_dynamic.md) | non | aucune | Interfaces dont le nom correspond à `dynamic_interfaces`. |
| [`inquisitor_network_promiscuous_interfaces`](inquisitor_network_promiscuous_interfaces.md) | **oui** | `InquisitorAnomalyReported` | Interfaces en mode promiscuous. |
| [`inquisitor_network_promiscuous_dynamic`](inquisitor_network_promiscuous_dynamic.md) | non | aucune | Interfaces en mode promiscuous dont le nom correspond à `dynamic_interfaces`. |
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

- **Un port haut mais stable** (service lié à un port que sa configuration fixe,
  certains clients NFS ou RPC) apparaît dans `listen_unexpected` tant que la
  référence l'ignore. Listez les ports réellement attendus dans
  `allowed_listen_ports` : la comparaison à la baseline est alors remplacée par
  une règle explicite. Cette liste suppose un numéro de port connu à l'avance.
- **Un port éphémère qu'aucune configuration ne peut fixer** est le cas
  qu'`allowed_listen_ports` ne sait pas couvrir : le port est tiré au hasard
  dans la plage éphémère et change à chaque redémarrage du service, donc aucune
  entrée ne peut le nommer. Le cas type est squid, dont le résolveur DNS interne
  ouvre une socket UDP sur un port comme `udp/42390`. N'autorisez pas la plage
  éphémère entière (`udp/32768-60999`) : une porte dérobée en UDP y passerait
  inaperçue. Exemptez le propriétaire de la socket, que le noyau rapporte, avec
  `dynamic_listeners = udp/user:proxy`. Sur Debian, squid tourne sous le compte
  `proxy`, uid 13. Le décompte reste visible dans `listen_dynamic`.
- **Un port par instance de service** fait monter `listen_unexpected` en
  permanence, puisque les ports occupés changent à chaque démarrage. Les
  consoles VNC d'un hyperviseur en sont le cas type : une machine virtuelle,
  un port de la plage `5900-5999`. Une entrée de plage les couvre toutes,
  `allowed_listen_ports = tcp/22, tcp/5900-5999`, et comme une plage autorise
  sans exiger, elle ne fait pas monter `listen_missing` quand les machines sont
  éteintes.
- **Une interface de conteneur ou de VM** (`veth*`, `docker0`, `cni*`, `tap*`)
  apparaît et disparaît au gré des démarrages, et `interfaces_unexpected` suit
  ce mouvement. Recapturez la baseline une fois l'hôte dans son état de service
  nominal.
- **Un hyperviseur** est le cas que l'inventaire des interfaces ne sait pas
  tenir seul : libvirt crée et détruit des taps `vnet<N>` au nom tiré au
  hasard, et chacune porte le bit `IFF_PROMISC` du fait du pont. Sans option,
  `promiscuous_interfaces` reste non nul en permanence et la baseline compte
  ces noms sans fin dans `interfaces_unexpected` et `interfaces_missing`.
  Posez `dynamic_interfaces = vnet*`, puis recapturez la baseline pour en
  retirer les noms déjà enregistrés. Le décompte reste visible dans
  `interfaces_dynamic` et `promiscuous_dynamic`.
- **Toute modification légitime du pare-feu** met `firewall_ruleset_changed` à
  1 jusqu'à la recapture de la baseline. C'est voulu : un changement hostile ne
  doit pas redevenir la normale au scrape suivant.
- **Un changement de passerelle côté réseau** (bascule VRRP, remplacement d'un
  routeur) déclenche `gateway_mac_changed` exactement comme une usurpation ARP.
  Seule la corrélation avec la fenêtre de changement tranche.
- **Un hôte derrière un lien point à point** (PPP, PPPoE, un tunnel WireGuard
  ou OpenVPN sans passerelle, un lien 4G) a une route par défaut on-link, sans
  aucun next hop. Elle est bien comptée : `default_route_present` vaut 1 et
  `default_route_changed` compare l'interface de sortie, sous la forme
  `ppp0 on-link`. La seule métrique de routage que cet hôte perd est
  `gateway_mac_changed` : sans passerelle, il n'y a pas d'entrée ARP à
  comparer. Rien à configurer, c'est une limite du lien.
- **`nft` absent** sur un hôte en iptables historique rend les cinq métriques
  de pare-feu muettes, avec `inquisitor_network_tool_unavailable{tool="nft"}` à
  1. Le collecteur est dégradé, pas l'hôte.

## Voir aussi

- [Le guide d'alerting](../../ALERTING.md), dont la méthode de triage
  [« Trouver l'origine d'un constat »](../../ALERTING.md#trouver-lorigine-dun-constat).
- [L'index de la documentation](../../README.md).
