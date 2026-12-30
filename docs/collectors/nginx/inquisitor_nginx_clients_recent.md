# inquisitor_nginx_clients_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | aucune |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre d'adresses clientes **distinctes** vues sur la fenêtre `event_window`, par fichier d'accès. L'adresse est lue dans le premier champ du format `combined`, ou dans `remote_addr` — à défaut `client` — d'un `log_format` JSON. Les lignes sans adresse ne sont pas comptées.

La gauge porte le décompte de la fenêtre, recalculé à chaque run : un seuil, pas un `rate()`.

Les adresses elles-mêmes ne quittent jamais la mémoire du run : aucune n'est mise en label, la cardinalité serait non bornée, et aucune n'est journalisée. Seul leur nombre est exposé.

C'est la série de contexte de [`inquisitor_nginx_top_client_requests_recent`](inquisitor_nginx_top_client_requests_recent.md). Mille requêtes venant de 400 adresses, c'est du trafic ; mille requêtes venant de 2 adresses, c'est une machine. Un effondrement du nombre de clients à trafic constant est aussi le signe d'un reverse proxy mal configuré en amont, qui masque les adresses réelles derrière la sienne.

## Alerte associée

Aucune. Le nombre d'adresses distinctes dépend du public du site, du passage derrière un CDN et de l'heure. Aucun seuil générique n'a de sens.

La série est utile en ratio local, par exemple `requests_recent / clamp_min(clients_recent, 1)` pour obtenir le nombre moyen de requêtes par client, dont une montée brutale indique une automatisation.

## Trouver la source

```bash
awk '{print $1}' /var/log/nginx/access.log | sort -u | wc -l
awk '{print $1}' /var/log/nginx/access.log | sort | uniq -c | sort -rn | head -20
nginx -T | grep -E 'set_real_ip_from|real_ip_header'
```

Les deux premières commandes refont le calcul de l'agent, puis montrent la distribution. La troisième vérifie la cause la plus fréquente d'un décompte figé à 1 : sans `real_ip_header`, toutes les requêtes arrivant par un proxy amont portent l'adresse du proxy.

## Faux positif

Derrière un CDN ou un équilibreur de charge sans `set_real_ip_from`, la série vaut 1 ou 2 en permanence, et [`inquisitor_nginx_top_client_requests_recent`](inquisitor_nginx_top_client_requests_recent.md) représente alors 100 % du trafic. L'alerte `InquisitorNginxSingleClientDominates` se déclenche en continu sur cette seule cause de configuration.

En IPv6, chaque client reçoit couramment plusieurs adresses d'un même préfixe : le décompte distinct surestime le nombre de machines. Le collecteur n'agrège aucun préfixe.
