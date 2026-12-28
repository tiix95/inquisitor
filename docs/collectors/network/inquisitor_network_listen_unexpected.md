# inquisitor_network_listen_unexpected

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorUnexpectedListener` (warning, for 5m) |
| Option | `allowed_listen_ports` et `dynamic_listeners` dans `[network]` |

## Ce qu'elle mesure

Nombre d'endpoints en écoute ni autorisés ni présents dans la baseline.
L'identité d'un endpoint est `proto/port`, l'adresse n'en fait pas partie ; la
référence est `allowed_listen_ports` si l'option est renseignée. Au-dessus de
0, un port s'est ouvert sans changement de configuration : porte dérobée.

Une entrée d'`allowed_listen_ports` prend quatre formes : `port`, `proto/port`,
`low-high` et `proto/low-high`. Sans protocole, elle couvre tous les
protocoles. Un endpoint est autorisé dès qu'une entrée le couvre, donc une
plage comme `tcp/5900-5999` suffit à couvrir les cent ports qu'elle décrit.
Les bornes vont de 1 à 65535, la borne basse ne dépassant pas la borne haute.

## Alerte associée

`InquisitorUnexpectedListener`, sévérité `warning`, `for: 5m` :

```promql
inquisitor_network_listen_unexpected > 0
```

Le délai laisse passer un port qui n'apparaît que le temps d'un run.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep 'listening endpoints'
journalctl -u inquisitor@fast.service --since -1h | grep 'allowed_listen_ports'
ss -H -lntup
python3 -m json.tool /var/lib/inquisitor/baseline/network.json
```

Le journal nomme les endpoints : `unexpected listening endpoints` avec
`allowed_listen_ports`, `listening endpoints not in baseline` sinon. `ss`
confirme qu'ils écoutent, la clé `listen` de la baseline donne la référence.

Une entrée qui n'est ni un port ni une plage est écartée, et le journal la
nomme en `warning` : `allowed_listen_ports entries ignored, neither a port nor
a range`. Cette ligne se lit en premier quand la série monte juste après une
modification de l'option. Un nom de service (`tcp/http`), un port hors bornes
(`tcp/70000`) et une plage inversée (`5999-5900`) sont écartés tous les trois.
Une entrée écartée n'autorise plus rien : les endpoints qu'elle devait couvrir
comptent alors ici.

## Faux positif

Un port haut mais stable se liste dans `allowed_listen_ports`. Un service qui
ouvre un port par instance, les consoles VNC d'un hyperviseur en tête, se couvre
d'une seule entrée de plage, `tcp/5900-5999`, au lieu d'une entrée par machine.
Si le nouveau port est légitime et stable, recapturez la référence avec
`inquisitor baseline --collector network`.

Un port éphémère qu'aucune configuration ne peut fixer ne se liste pas : il est
tiré au hasard et change à chaque redémarrage du service, donc aucune entrée ne
peut le nommer et autoriser toute la plage éphémère masquerait une porte dérobée
en UDP. Exemptez le compte propriétaire de la socket avec `dynamic_listeners`,
protocole compris : `dynamic_listeners = udp/user:proxy` pour le résolveur DNS
interne de squid. Cette option ne remplace pas la référence, qui reste
`allowed_listen_ports` ou la baseline : elle retire des endpoints de la
comparaison, et leur décompte se lit dans
[`inquisitor_network_listen_dynamic`](inquisitor_network_listen_dynamic.md).

C'est la comparaison à la baseline qui reprend la main quand aucune entrée
de l'option n'est exploitable : une option entièrement fautive ne fait donc
pas basculer tout ce qui écoute dans cette série, elle laisse seulement son
`warning` dans le journal. Les entrées restées valides, elles, suffisent à
tenir la branche de l'option, et ce qu'une entrée écartée devait couvrir
compte alors ici. Après chaque modification, contrôlez le résultat avec
`inquisitor show --collector network`, qui recompte immédiatement sans écrire
de fichier.
