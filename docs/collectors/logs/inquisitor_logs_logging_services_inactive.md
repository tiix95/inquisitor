# inquisitor_logs_logging_services_inactive

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorLoggingServiceInactive` (warning) |
| Option | `logging_services` |

## Ce qu'elle mesure

Nombre d'entrées de `logging_services` pour lesquelles `systemctl is-active` n'a pas répondu `active`. La liste par défaut est `systemd-journald, rsyslog`, donc la valeur maximale attendue est 2.

Toute valeur non nulle est anormale : un service de journalisation attendu ne tourne plus. C'est la forme la plus directe de l'effacement de traces, parce qu'elle agit en amont, sur ce qui sera écrit, et non sur ce qui l'a déjà été. Le nom du service en faute se lit dans [`inquisitor_logs_logging_service_active`](inquisitor_logs_logging_service_active.md) et dans le journal du tier.

## Alerte associée

`InquisitorLoggingServiceInactive`, sévérité `warning`, `for: 10m`. Le délai absorbe les redémarrages de service légitimes, une mise à jour de paquet par exemple, qui laissent le service inactif pendant moins d'un cycle de collecte.

```promql
inquisitor_logs_logging_services_inactive > 0
```

La métrique porte aussi le drapeau d'anomalie, elle est donc comptée dans `inquisitor_collector_anomalies{collector="logs"}`.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep 'logging service'
systemctl is-active systemd-journald rsyslog
systemctl status systemd-journald
```

Le journal du tier `slow` nomme chaque service inactif en `warning`. La deuxième commande refait la lecture de l'agent pour chaque service configuré. `systemctl status` donne la date et la cause de l'arrêt, en remplaçant le nom par celui du service concerné.

## Faux positif

Sur un hôte en journald seul, `rsyslog` n'est pas installé et la métrique reste à 1 en permanence. Retirez-le de `logging_services` : cette liste décrit ce qui est attendu sur cet hôte, pas ce qui existe en général.
