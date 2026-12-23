# inquisitor_collector_duration_seconds

| | |
|---|---|
| Origine | [runner](README.md) (meta), écrite dans le `.prom` du collecteur |
| Type | gauge |
| Labels | `collector`, `tier` |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

La durée du dernier run du collecteur, en secondes, arrondie à quatre décimales. Elle sert à repérer un collecteur qui dérive avant qu'il ne dépasse le `TimeoutStartSec=1800` de l'unité : au-delà, systemd tue le run et la collecte se périme sans qu'aucune exception ne soit journalisée. Sur le tier `fast`, une durée qui approche la minute signifie aussi que deux exécutions vont se chevaucher.

## Alerte associée

Aucune règle n'est livrée sur cette série : le seuil utile dépend trop de l'hôte, du nombre de fichiers surveillés et de la vitesse du disque. La requête de surveillance est dans le guide d'alerting :

```promql
max by (instance, collector) (inquisitor_collector_duration_seconds)
```

## Trouver la source

```bash
systemctl show inquisitor@daily.service -p TimeoutStartSec
journalctl -u inquisitor@daily.service --since -1d
inquisitor --verbose show --collector fim
```

La première commande donne la marge réellement accordée par l'unité installée. Le journal du tier montre les durées d'activation successives et dit si systemd a déjà interrompu un run. Rejouer le collecteur à la main, en mode `show`, mesure le coût courant sans écrire de `.prom`.

## Faux positif

Les collecteurs du tier `daily` sont naturellement les plus lents : `fim` hache chaque fichier surveillé et `packages` appelle `dpkg -V`, donc plusieurs dizaines de secondes y sont normales. Une valeur haute isolée après un redémarrage ou pendant une mise à jour de paquets ne dit rien de plus que le cache disque froid.
