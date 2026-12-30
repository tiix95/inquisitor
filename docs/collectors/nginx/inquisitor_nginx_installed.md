# inquisitor_nginx_installed

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune directement, mais conditionne `InquisitorNginxServiceInactive` |
| Option | aucune |

## Ce qu'elle mesure

1 quand au moins un fichier de `access_logs`, de `error_logs` ou de `config_files` existe réellement sur le disque. 0 sinon. Le test porte sur des fichiers présents, pas sur des chemins configurés : un chemin littéral absent ne compte pas, et un glob qui ne correspond à rien non plus.

C'est la porte d'entrée du collecteur. À 0, la collecte s'arrête immédiatement après cette métrique : aucune autre série `inquisitor_nginx_*` n'est émise, et le journal du tier `slow` note en `debug` `no nginx log or configuration found, nothing to inspect`. C'est voulu. Sur un parc où nginx ne tourne que sur deux machines, les autres resteraient autrement bloquées sur trois anomalies de posture décrivant une configuration qu'elles n'ont jamais eue.

## Alerte associée

Aucune règle dédiée. La métrique sert de garde dans l'expression de `InquisitorNginxServiceInactive` :

```promql
inquisitor_nginx_service_active == 0
  and on(instance) inquisitor_nginx_installed == 1
```

Un hôte sans nginx n'a donc jamais de service inactif à signaler.

## Trouver la source

```bash
ls -l /var/log/nginx/ /etc/nginx/
inquisitor show --collector nginx
journalctl -u inquisitor@slow.service --since -1h | grep nginx
```

La première commande montre ce que l'agent cherche. `inquisitor show` donne la liste complète des séries produites à l'instant : si `installed` est la seule, l'hôte est vu comme dépourvu de nginx. Le journal confirme l'arrêt précoce.

## Faux positif

Un nginx désinstallé qui laisse derrière lui `/etc/nginx/nginx.conf` ou d'anciens journaux dans `/var/log/nginx` garde cette métrique à 1. Les séries de posture continuent alors de décrire une configuration que plus personne ne sert, et `service_active` reste à 0 : c'est exactement la forme que prend l'alerte `InquisitorNginxServiceInactive` sur un hôte en cours de décommissionnement. Purgez les fichiers résiduels, ou désactivez le collecteur avec `enabled = false` dans la section `[nginx]`.
