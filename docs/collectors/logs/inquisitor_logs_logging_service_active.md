# inquisitor_logs_logging_service_active

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | `service` |
| Anomalie | non |
| Alerte | aucune |
| Option | `logging_services` |

## Ce qu'elle mesure

Vaut 1 quand `systemctl is-active <service>` répond exactement `active`, 0 sinon. Le collecteur émet une série par entrée de `logging_services`, `systemd-journald` et `rsyslog` par défaut : les valeurs du label `service` sont donc bornées par cette option, pas découvertes sur l'hôte.

C'est la métrique qui nomme le service en panne, là où `inquisitor_logs_logging_services_inactive` n'en donne que le compte. Arrêter `rsyslog` ou `systemd-journald` est le moyen le plus simple de ne plus rien laisser derrière soi : à partir de cet instant, rien de ce qui se passe sur l'hôte n'est écrit nulle part.

## Alerte associée

Aucune règle dédiée et aucun drapeau d'anomalie sur cette série : le constat est porté par son agrégat, [`inquisitor_logs_logging_services_inactive`](inquisitor_logs_logging_services_inactive.md), couvert par `InquisitorLoggingServiceInactive`. Cette série-ci sert à savoir lequel des services est tombé.

## Trouver la source

```bash
grep inquisitor_logs_logging_service_active \
    /var/lib/prometheus/node-exporter/inquisitor_logs.prom
systemctl is-active systemd-journald rsyslog
systemctl status rsyslog
```

Le `.prom` donne l'état par service tel que l'agent l'a mesuré. La deuxième commande refait la lecture pour chaque service configuré. `systemctl status` dit depuis quand et pourquoi le service est tombé, en remplaçant le nom par celui du service concerné.

## Faux positif

Un service listé dans `logging_services` mais absent de l'hôte reste à 0 en permanence. Sur un hôte en journald seul, retirez `rsyslog` de `logging_services`, sinon la série et son agrégat restent définitivement en faute.
