# inquisitor_nginx_weak_tls_protocols

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorNginxWeakTlsProtocol` (warning) |
| Option | `weak_tls_protocols`, `config_files` |

## Ce qu'elle mesure

Nombre de noms de protocoles **distincts**, parmi ceux listés dans `weak_tls_protocols`, apparaissant dans une directive `ssl_protocols` des fichiers de `config_files`. Le défaut de l'option est `SSLv2, SSLv3, TLSv1, TLSv1.1`.

Le comptage porte sur l'ensemble des noms trouvés, pas sur le nombre de directives : deux vhosts déclarant tous les deux `TLSv1` donnent 1. La comparaison ignore la casse, et les noms sont dédoublonnés.

`TLSv1` et `TLSv1.1` sont dépréciés depuis 2021 ; `SSLv3` est cassé par POODLE. Accepter l'un d'eux offre à un attaquant la possibilité de faire retomber un client moderne sur un protocole vulnérable.

La valeur est sommée dans `inquisitor_collector_anomalies{collector="nginx"}`. Les noms trouvés ne sont pas mis en label : ils partent au journal du tier `slow`, en `warning`, sous la forme `nginx accepts weak TLS protocols: ...`.

**Les directives `include` ne sont pas suivies** : un `ssl_protocols` dans un fichier hors de `config_files` est invisible. Le réglage par défaut de nginx, si aucune directive n'est trouvée nulle part, n'est pas évalué non plus — cette série ne compte que ce qui est écrit.

## Alerte associée

`InquisitorNginxWeakTlsProtocol`, sévérité `warning`, `for: 1h`.

```promql
inquisitor_nginx_weak_tls_protocols > 0
```

Les noms concernés ne sont pas dans l'alerte : comme le rappelle l'annotation, ils sont dans le journal du tier `slow`.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep 'weak TLS'
grep -rn 'ssl_protocols' /etc/nginx/
nginx -T | grep ssl_protocols
openssl s_client -connect localhost:443 -tls1_1 </dev/null
```

Le journal nomme les protocoles comptés. Le `grep` et `nginx -T` donnent les directives, la seconde faisant foi puisqu'elle suit les `include`. Le `openssl` tranche : une négociation TLS 1.1 qui aboutit prouve l'exposition, un `no protocols available` prouve le contraire.

Pour corriger, mettez `ssl_protocols TLSv1.2 TLSv1.3;` dans le bloc `http` de `/etc/nginx/nginx.conf`, puis `systemctl reload nginx`.

## Faux positif

Une directive dans un bloc `server` qui n'écoute pas en TLS, ou sur une interface interne seulement, compte comme les autres : la métrique lit du texte et ne sait pas quel port est exposé.

Un hôte qui doit servir des clients anciens — terminaux de paiement, équipements industriels — garde volontairement `TLSv1.1`. C'est une décision métier que la métrique ne peut pas connaître. Retirez le nom concerné de `weak_tls_protocols`, en recopiant le reste de la liste puisque l'option remplace le défaut, et documentez la dérogation.

Un fichier illisible retire ses directives de la vue : voir [`inquisitor_nginx_config_unreadable`](inquisitor_nginx_config_unreadable.md).
