# inquisitor_network_listen_dynamic

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `dynamic_listeners` |

## Ce qu'elle mesure

Nombre d'endpoints en écoute exemptés de la comparaison parce que toutes leurs
sockets appartiennent à un compte nommé par `dynamic_listeners`, dans la
section `[network]`. Un endpoint exempté n'alimente pas
[`inquisitor_network_listen_unexpected`](inquisitor_network_listen_unexpected.md)
et n'est pas enregistré dans la baseline : son port ne revient donc pas en
[`inquisitor_network_listen_missing`](inquisitor_network_listen_missing.md) au
redémarrage suivant du service. L'exemption retire une socket de la
comparaison, elle ne supprime rien de l'inventaire :
[`inquisitor_network_listen_sockets`](inquisitor_network_listen_sockets.md) et
[`inquisitor_network_listen_wildcard`](inquisitor_network_listen_wildcard.md)
continuent de compter les sockets exemptées, donc l'exposition totale de l'hôte
reste visible.

Une entrée de l'option nomme un compte, jamais un port. Elle s'écrit
`uid:<numero>` ou `user:<nom>`, chacune précédée facultativement d'un
protocole : `udp/uid:13`, `udp/user:proxy`, `uid:13`, `user:proxy`. Sans
protocole, l'entrée couvre tous les protocoles. Le préfixe `uid:` ou `user:`
est obligatoire, pour qu'une entrée ne puisse jamais se lire comme le
`proto/port` d'`allowed_listen_ports`, où `udp/53` veut dire tout autre chose.
L'uid 0 est refusé : il possède l'essentiel de ce qui écoute sur un hôte, et
c'est aussi l'uid que porte une socket dont le propriétaire n'a pas pu être
lu. Une clé `proto/port` n'est exemptée que si **toutes** les sockets qui la
portent appartiennent à un compte exempté : un port partagé avec un autre
propriétaire reste comparé, `udp/123` tenu à la fois par le compte exempté et
par celui de chrony par exemple. L'option vide, valeur par défaut, laisse la
série à 0.

## Alerte associée

Aucune. La métrique n'a pas de règle dédiée et ne porte pas le drapeau
d'anomalie, donc elle n'alimente pas `InquisitorAnomalyReported` : elle est la
contrepartie de visibilité de l'exemption, à suivre comme un indicateur et non
comme une alerte. Sur un hôte squid correctement configuré avec
`dynamic_listeners = udp/user:proxy`, elle vaut 1 en permanence. Elle sert à
mesurer l'étendue de l'exemption :

```promql
sum without(proto) (inquisitor_network_listen_sockets)
  - inquisitor_network_listen_dynamic
```

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep 'dynamic_listeners'
ss -H -lntupe
id -u proxy
python3 -m json.tool /var/lib/inquisitor/baseline/network.json
```

Le journal nomme les clés retirées en `info` : `listening endpoints exempted by
dynamic_listeners`. Une entrée ni analysable ni résoluble est écartée et nommée
en `warning` : `dynamic_listeners entries ignored, expected [proto/]uid:<number>
or [proto/]user:<name> naming an existing account other than root`. C'est la
ligne à lire en premier quand la série reste à 0 après une modification de
l'option ; `udp/53`, `uid:0`, `user:compte-inexistant`, `13` et `udp/uid:abc`
sont écartés tous les cinq. Les entrées restées valides continuent de
s'appliquer, et aucune entrée exploitable équivaut à l'option vide : rien n'est
exempté.

`ss -H -lntupe` montre les sockets avec leur jeton `uid:`, que le noyau
rapporte, et non le nom de processus que le processus choisit lui-même ; c'est
la commande exacte que le collecteur lance, le `-e` étant ce qui ajoute ce
jeton. Quand `ss` est absent, le repli lit l'uid dans la colonne 8 de
`/proc/net/tcp`, `tcp6`, `udp` et `udp6`, donc l'option fonctionne aussi dans ce
cas. `id -u proxy` donne le numéro à écrire dans une entrée `uid:`. La
clé `listen` de la baseline ne contient aucune clé exemptée, donc la comparer à
la sortie de `ss` montre exactement ce que l'option a retiré.

## Ce qui fait monter la série

L'ouverture d'une socket de plus par un compte exempté. Sur un hôte squid, la
série vaut 1 tant que le résolveur DNS interne tient sa seule socket UDP, et
elle passe à 2 dès que le service en ouvre une deuxième. Une hausse sans
changement de configuration du service est donc à regarder : c'est la seule
trace d'une socket qui ne passera jamais par
`inquisitor_network_listen_unexpected`.

## Faux positif

Aucun faux positif connu : la série ne lève aucune anomalie. Le risque est dans
l'étendue de l'exemption, pas dans la mesure.

Sans préfixe de protocole, une entrée couvre tous les protocoles : `uid:13`
retire aussi les services TCP du compte, donc le port proxy `tcp/3128` de squid
quitte la comparaison. Écrivez toujours le protocole.

Si le service exempté est lui-même compromis, une socket malveillante ouverte
sous son compte est exemptée comme les autres. C'est le prix de l'exemption, et
la raison pour laquelle elle porte sur un compte précis et sur un protocole,
jamais sur une plage de ports. Un pare-feu entrant en refus par défaut couvre
ce risque mieux que l'alerte, puisqu'un port ouvert mais filtré n'est pas
joignable : le collecteur le surveille avec
[`inquisitor_network_firewall_input_policy_accept`](inquisitor_network_firewall_input_policy_accept.md)
et
[`inquisitor_network_firewall_ruleset_changed`](inquisitor_network_firewall_ruleset_changed.md).
