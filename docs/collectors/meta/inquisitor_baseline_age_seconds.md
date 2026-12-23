# inquisitor_baseline_age_seconds

| | |
|---|---|
| Origine | [runner](README.md) (meta), écrite dans le `.prom` du collecteur |
| Type | gauge |
| Labels | `collector`, `tier` |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le nombre de secondes écoulées depuis la capture de la baseline du collecteur. La valeur est dérivée de la date de modification du fichier JSON de baseline, donc elle est remise à zéro à chaque nouvelle capture. Elle répond à une seule question : à quel état de l'hôte les constats sont-ils comparés ? Une baseline vieille de deux ans décrit une machine qui n'existe plus, et chaque constat qu'elle produit devient du bruit que l'on finit par ignorer. La série n'est émise que lorsqu'une baseline existe réellement.

## Alerte associée

Aucune. Aucune règle livrée ne porte sur l'âge d'une baseline : il n'y a pas d'âge universellement trop vieux. La revue se fait à la main, avec la requête du guide d'alerting :

```promql
max by (instance, collector) (inquisitor_baseline_age_seconds) / 86400
```

## Trouver la source

```bash
ls -l /var/lib/inquisitor/baseline/
python3 -m json.tool /var/lib/inquisitor/baseline/network.json
inquisitor baseline --collector network
```

La date de modification affichée par `ls -l` est la date de capture, c'est-à-dire l'origine exacte de la valeur. Lire le fichier JSON montre ce que l'hôte considère comme normal, et donc ce qui a vieilli. La dernière commande recapture la baseline du collecteur, après avoir vérifié que l'état courant est légitime.

## Faux positif

Aucun faux positif connu. Un âge élevé n'est pas un incident en soi : sur un hôte figé, une baseline ancienne reste exacte. Elle ne devient trompeuse qu'après un changement d'administration assumé qui n'a pas été recapturé.
