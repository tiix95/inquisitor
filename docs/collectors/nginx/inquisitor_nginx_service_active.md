# inquisitor_nginx_service_active

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `unit` |
| Anomalie | non |
| Alerte | `InquisitorNginxServiceInactive` (warning) |
| Option | `service` |

## Ce qu'elle mesure

1 quand `systemctl is-active <service>` répond exactement `active`. Le nom de l'unité interrogée est repris dans le label `unit`, `nginx.service` par défaut. C'est le seul appel de commande externe du collecteur : tout le reste est lu dans des fichiers.

Toute autre réponse donne 0, y compris `inactive`, `failed`, `activating` et l'absence pure et simple de `systemctl`. La métrique ne dit donc pas *pourquoi* le service n'est pas actif, seulement qu'il ne l'est pas.

Elle n'est émise que si [`inquisitor_nginx_installed`](inquisitor_nginx_installed.md) vaut 1.

## Alerte associée

`InquisitorNginxServiceInactive`, sévérité `warning`, `for: 10m` — le temps de laisser passer un `systemctl restart nginx` et un rechargement de certificat.

```promql
inquisitor_nginx_service_active == 0
  and on(instance) inquisitor_nginx_installed == 1
```

La garde sur `installed` évite d'alerter sur un hôte qui n'a jamais eu de nginx. Attention : elle ne protège pas d'une installation résiduelle, voir « Faux positif ».

## Trouver la source

```bash
systemctl is-active nginx.service
systemctl status nginx.service
journalctl -u nginx.service --since -1h --no-pager
```

La première commande est littéralement celle de l'agent. `status` donne le code de sortie et les dernières lignes. Le journal de l'unité dit si le démarrage a échoué sur une configuration invalide ou sur un port déjà pris.

## Faux positif

Un hôte en cours de décommissionnement, dont nginx a été arrêté mais dont `/etc/nginx` et `/var/log/nginx` subsistent, tient l'alerte indéfiniment. C'est le cas documenté dans l'annotation de la règle.

Un `service` mal réglé donne le même résultat : si l'unité locale s'appelle `nginx-custom.service` et que l'option reste au défaut, `systemctl is-active nginx.service` répond `inactive` sur un serveur parfaitement vivant. Le label `unit` de la série montre quel nom a été interrogé.
