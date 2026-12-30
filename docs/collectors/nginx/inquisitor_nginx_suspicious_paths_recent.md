# inquisitor_nginx_suspicious_paths_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | `InquisitorNginxPathScan` (warning) |
| Option | `suspicious_paths` |

## Ce qu'elle mesure

Nombre de requêtes, sur la fenêtre `event_window`, dont le chemin contient une des sous-chaînes de `suspicious_paths`. La comparaison se fait en minuscules, chemin et motifs, et c'est un simple test de sous-chaîne : ni expression régulière, ni décodage d'URL supplémentaire.

La liste par défaut nomme trois familles : une évasion hors de la racine documentaire (`../`, `..%2f`, `%2e%2e`, `/..;/`), un secret qu'une application a laissé derrière elle (`/.env`, `/.git`, `/.aws`, `/.ssh`, `/.svn`, `/config.json`), un point d'entrée d'administration ou d'exécution connu (`wp-login.php`, `wp-admin`, `xmlrpc.php`, `phpmyadmin`, `/vendor/phpunit`, `/actuator`, `/solr/`, `/cgi-bin/`, `/etc/passwd`, `/shell`, `eval(`, `base64_decode`, `union+select`, `union%20select`). Elle est volontairement courte : chaque entrée est aussi une chaîne qu'un administrateur peut un jour utiliser dans une URL légitime.

La gauge contient le total de la fenêtre, recalculé à chaque run : elle se compare à un seuil, jamais via `rate()`. Les chemins détectés ne deviennent pas des labels — un balayage parcourt des milliers de chemins distincts — mais partent au journal du tier `slow`, en `info`, tronqués à 120 caractères et plafonnés à 20 par run.

## Alerte associée

`InquisitorNginxPathScan`, sévérité `warning`, `for: 10m`.

```promql
inquisitor_nginx_suspicious_paths_recent > 50
```

Le seuil n'est pas à zéro, et c'est délibéré : quelques requêtes par heure sont le bruit de fond d'Internet. Cinquante sur une heure, c'est quelqu'un qui travaille.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep 'suspicious requests'
grep -iE '\.\./|/\.env|/\.git|wp-login|xmlrpc|phpmyadmin|/cgi-bin/' /var/log/nginx/access.log | tail -50
awk '{print $1}' /var/log/nginx/access.log | sort | uniq -c | sort -rn | head
```

Le journal de l'agent donne l'échantillon des chemins qu'il a comptés, sans avoir à deviner le motif. Le `grep` donne les lignes complètes, avec l'adresse source et le code de retour : un 200 sur `/.env` change la nature de l'incident. La dernière commande dit si une seule source est derrière le balayage, pour la passer au pare-feu ou à fail2ban.

## Faux positif

Une application légitime qui sert une URL contenant un de ces motifs fait monter la série en permanence. Les cas réels rencontrés : un site de documentation qui publie une page `/actuator`, un dépôt de fichiers dont les noms contiennent `shell`, une API de recherche dont les paramètres portent `union select`. Retirez le motif concerné de `suspicious_paths` — l'option **remplace** la liste intégrée, elle ne s'y ajoute pas, donc recopiez les entrées à conserver.

Un serveur exposé à Internet n'est jamais à zéro sur cette série. Ne réglez pas d'alerte sur `> 0` : la règle livrée utilise 50 pour cette raison.
