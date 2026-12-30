# inquisitor_nginx_tls_errors_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | `InquisitorNginxTlsErrors` (info) |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de lignes du journal d'erreurs, sur la fenêtre `event_window`, signalant un échec de négociation TLS ou un problème de certificat. Les motifs cherchés, en sous-chaîne et sans distinction de casse, sont `ssl_do_handshake() failed`, `ssl handshake`, `no suitable signature algorithm`, `unknown ca`, `certificate verify failed` et `http request sent to https port`.

La gauge porte le total de la fenêtre, recalculé à chaque run depuis la queue du journal : un seuil, pas un `rate()`. Une ligne contenant deux motifs n'est comptée qu'une fois.

Trois situations très différentes atterrissent dans la même série, et c'est le volume qui les distingue. Un filet régulier, ce sont de vieux clients et du HTTP envoyé sur le port 443. Une rafale soudaine, c'est un scanner qui énumère les suites de chiffrement, ou un certificat qui vient d'expirer. Une montée sur `unknown ca` et `certificate verify failed` vise plutôt l'authentification par certificat client, s'il y en a une.

## Alerte associée

`InquisitorNginxTlsErrors`, sévérité `info`, `for: 15m`.

```promql
inquisitor_nginx_tls_errors_recent > 50
```

Cinquante par heure, un seuil calibré pour un serveur exposé à Internet, où le bruit de fond est permanent. Derrière un VPN, divisez-le par dix.

## Trouver la source

```bash
grep -iE 'SSL_do_handshake|SSL handshake|unknown ca|certificate verify failed|sent to HTTPS port' \
    /var/log/nginx/error.log | tail -40
openssl s_client -connect localhost:443 -servername example.org </dev/null 2>/dev/null | openssl x509 -noout -dates
nginx -T | grep -E 'ssl_certificate|ssl_protocols|ssl_verify_client'
```

La première commande montre quelles erreurs dominent et depuis quelles adresses. La seconde donne les dates de validité du certificat réellement servi : à vérifier en premier devant une rafale. La troisième rappelle la configuration TLS effective, à lire avec [`inquisitor_nginx_weak_tls_protocols`](inquisitor_nginx_weak_tls_protocols.md).

## Faux positif

`http request sent to https port` n'est presque jamais une attaque : c'est un client, un script ou un outil de supervision qui vise `http://` sur le port TLS. Sur un hôte public, ces lignes à elles seules peuvent dépasser le seuil.

Un scanner de conformité qui teste les protocoles obsolètes, dont certains outils de l'hébergeur lancés sans prévenir, produit exactement la rafale décrite par l'annotation.

Un client ancien, par exemple un appareil embarqué qui ne connaît que TLS 1.0, échoue à chaque tentative et crée un plancher constant tant qu'il n'est pas remplacé. Ce n'est pas une raison de réactiver le protocole.
