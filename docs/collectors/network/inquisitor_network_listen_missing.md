# inquisitor_network_listen_missing

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `allowed_listen_ports` dans `[network]` |

## Ce qu'elle mesure

Nombre d'endpoints attendus qui n'écoutent plus. La référence est
`allowed_listen_ports` dès qu'une de ses entrées est exploitable, la baseline
capturée sinon. Une valeur supérieure à 0 signale d'abord un service arrêté ou en échec,
pas une intrusion : c'est le pendant de
[`inquisitor_network_listen_unexpected`](inquisitor_network_listen_unexpected.md),
utile pour voir qu'un démon a été coupé.

Autoriser et attendre ne sont pas la même chose, et c'est la distinction à
retenir pour cette série. Une entrée d'`allowed_listen_ports` qui nomme un port
unique, `tcp/22` ou `22`, est autorisée **et** attendue : elle compte ici tant
que rien n'écoute dessus. Une entrée qui nomme une plage, `tcp/5900-5999`, se
contente d'autoriser. Rien ne dit qu'un hôte doive écouter sur les cent ports
qu'elle couvre, donc une plage ne fait jamais monter cette série, même quand
aucun des ports n'est en écoute. Les deux formes jouent en revanche le même
rôle pour
[`inquisitor_network_listen_unexpected`](inquisitor_network_listen_unexpected.md) :
elles y autorisent exactement ce qu'elles couvrent.

Quand l'option sert de référence, la valeur compte des entrées, pas des
sockets : une entrée à port unique insatisfaite vaut 1, quel que soit le nombre
de protocoles qu'elle couvre. Avec la baseline, ce sont bien des endpoints
`proto/port` qui sont comptés.

Une exemption `dynamic_listeners` n'alimente jamais cette série. Un endpoint
exempté répond quand même à une entrée autorisée, donc un port unique déclaré
dans `allowed_listen_ports` reste satisfait même si la seule socket qui l'occupe
appartient à un compte exempté. Et comme une clé exemptée n'est pas enregistrée
dans la baseline, elle ne peut pas non plus y manquer au run suivant : c'est
précisément ce qui évite qu'un port éphémère revienne ici à chaque redémarrage
du service.

## Alerte associée

Aucune règle dédiée. La métrique ne porte pas le drapeau d'anomalie, le filet
`InquisitorAnomalyReported` ne la couvre donc pas : elle est purement
contextuelle. La disponibilité d'un service se surveille avec les sondes
prévues pour cela, pas avec ce collecteur.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep 'endpoints'
ss -H -lntup
python3 -m json.tool /var/lib/inquisitor/baseline/network.json
```

Le journal nomme les endpoints manquants : `expected endpoints not listening`
avec `allowed_listen_ports`, `baseline endpoints gone` avec la baseline. Avec
l'option, chaque nom est l'entrée telle qu'elle est écrite dans le fichier de
configuration, ce qui permet de la retrouver par simple recherche de texte.
`ss` confirme l'absence. La clé `listen` de la baseline donne la liste de
référence.

## Faux positif

Un endpoint retiré volontairement reste compté tant que la référence n'est pas
à jour : enlevez-le d'`allowed_listen_ports`, ou recapturez la baseline avec
`inquisitor baseline --collector network`.

Un service qui ouvre un port par instance est le cas où la forme de l'entrée
décide du résultat. Sur un hyperviseur, chaque machine virtuelle allumée ouvre
une console VNC sur un port de la plage `5900-5999`, et les ports occupés
changent à chaque démarrage. Déclarés un par un, `tcp/5901`, `tcp/5902`, ces
ports sont attendus et font monter cette série dès qu'une machine est éteinte.
Déclarés en une seule entrée de plage, `tcp/5900-5999`, ils restent autorisés
sans jamais être exigés : la série reste à 0 quel que soit le nombre de
machines allumées. Réservez donc le port unique aux services qui doivent
réellement écouter en permanence, `tcp/22` et `tcp/9100` par exemple.
