# inquisitor_kernel_modules_unexpected

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorKernelModuleUnexpected` (critical) |
| Option | aucune |

## Ce qu'elle mesure

Le nombre de modules chargés qui sont absents de la baseline. L'agent compare les noms lus dans `/proc/modules` à la clé `modules` de la baseline du collecteur. Toute valeur supérieure à zéro est anormale : charger un LKM est la voie la plus directe vers un rootkit noyau, qui peut dès lors mentir à tout ce que lit l'agent. La série n'est émise qu'une fois la baseline capturée.

## Alerte associée

`InquisitorKernelModuleUnexpected`, sévérité `critical`, sans `for` : l'alerte part dès le premier scrape non nul, parce qu'un module inattendu est difficile à produire par accident.

```promql
inquisitor_kernel_modules_unexpected > 0
```

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "absent from the baseline"
python3 -m json.tool /var/lib/inquisitor/baseline/kernel.json
cat /proc/modules
```

Le journal nomme les modules concernés : la métrique ne donne que le compte. La baseline montre, sous la clé `modules`, ce que l'hôte considère comme normal. La lecture de `/proc/modules` confirme le constat sans faire confiance à l'agent.

## Faux positif

Une mise à jour du noyau ou le chargement à la demande d'un module (système de fichiers exotique monté, périphérique branché) fait apparaître des modules absents de la baseline. Recapturez après l'opération : `inquisitor baseline --collector kernel`.
