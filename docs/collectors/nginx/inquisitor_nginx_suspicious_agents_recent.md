# inquisitor_nginx_suspicious_agents_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | `InquisitorNginxScannerUserAgent` (warning) |
| Option | `suspicious_agents` |

## Ce qu'elle mesure

Nombre de requêtes, sur la fenêtre `event_window`, dont l'en-tête `User-Agent` contient une des sous-chaînes de `suspicious_agents`. Test de sous-chaîne en minuscules des deux côtés.

La liste par défaut ne contient que des outils dont la raison d'être est de trouver une entrée : `sqlmap`, `nikto`, `nmap scripting engine`, `masscan`, `zgrab`, `dirbuster`, `gobuster`, `feroxbuster`, `wpscan`, `hydra`, `havij`, `acunetix`, `nessus`, `openvas`, `netsparker`, `arachni`, `whatweb`, `xsser`, `commix`. Les clients génériques en sont volontairement absents : `curl`, `python-requests` et `go-http-client` sont ce qu'annoncent la supervision et les clients d'API, et les signaler rendrait la série inutilisable.

La gauge porte le total de la fenêtre, recalculé à chaque run depuis la queue du journal : un seuil, pas un `rate()`. Les agents détectés ne sont pas mis en label ; ils partent au journal du tier `slow` en `info`, tronqués à 120 caractères, 20 au plus par run.

Avec le format `combined`, l'agent est lu dans le dernier champ entre guillemets. Avec un `log_format` JSON, dans `http_user_agent` ou `agent`.

## Alerte associée

`InquisitorNginxScannerUserAgent`, sévérité `warning`, `for: 5m`.

```promql
inquisitor_nginx_suspicious_agents_recent > 0
```

Seuil à zéro, contrairement aux autres règles volumétriques du fichier : rien de légitime ne s'annonce comme `sqlmap` ou `nikto`. Ce n'est pas une question de seuil, c'est un nom propre.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep 'suspicious requests'
grep -iE 'sqlmap|nikto|masscan|gobuster|wpscan|nessus|acunetix' /var/log/nginx/access.log | tail -30
fail2ban-client status nginx-botsearch
```

Le journal de l'agent donne l'échantillon d'agents comptés. Le `grep` donne les lignes complètes : adresse source, chemins visités, codes retournés. La troisième commande vérifie si la contre-mesure a déjà banni la source, comme le suggère l'annotation de la règle ; adaptez le nom de la jail à votre configuration.

## Faux positif

Un audit de sécurité commandé par l'organisation elle-même déclenche exactement cette alerte, et c'est le cas le plus fréquent en pratique. Prévenez l'équipe d'astreinte avant un test d'intrusion, ou mettez la règle en silence pour sa durée.

Un attaquant qui change son `User-Agent` — ce que fait tout outil sérieux avec une seule option — passe entièrement sous le radar de cette série. Elle attrape l'opportuniste, pas le professionnel : c'est [`inquisitor_nginx_suspicious_paths_recent`](inquisitor_nginx_suspicious_paths_recent.md) qui voit le second.

Une page de documentation citant un de ces noms d'outils dans un `User-Agent` est impossible ; en revanche un outil de supervision interne nommé d'après l'un d'eux compterait. Retirez l'entrée de `suspicious_agents` en recopiant la liste, l'option remplaçant le défaut.
