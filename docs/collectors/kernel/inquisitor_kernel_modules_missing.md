# inquisitor_kernel_modules_missing

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le nombre de modules présents dans la baseline qui ne sont plus chargés. L'agent compare les noms lus dans `/proc/modules` à la clé `modules` de la baseline. Un module qui disparaît est moins grave qu'un module qui apparaît, d'où le comptage séparé et sans drapeau d'anomalie. La série reste utile : un module de sécurité ou de pilote retiré par `rmmod` signale une intervention. Elle n'est émise qu'une fois la baseline capturée.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle, à corréler avec `inquisitor_kernel_boot_id_changed` pour distinguer un redémarrage d'un déchargement.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "no longer loaded"
python3 -m json.tool /var/lib/inquisitor/baseline/kernel.json
```

Le journal nomme les modules qui ont disparu. La baseline, sous la clé `modules`, liste l'inventaire de référence et sa date de capture est celle du fichier.

## Faux positif

Une mise à jour du noyau change le jeu de modules disponibles. Recapturez la baseline après l'opération : `inquisitor baseline --collector kernel`.
