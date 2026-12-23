# inquisitor_kernel_modules_disabled

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

L'état du verrou de chargement de modules, lu tel quel dans `/proc/sys/kernel/modules_disabled`. La valeur 1 signifie qu'aucun module supplémentaire ne peut être chargé, la porte d'entrée des rootkits noyau est donc fermée. Un retour à 0 sur un hôte qui verrouillait signale un redémarrage ou une reconfiguration : dans ce cas, `inquisitor_kernel_modules_unexpected` redevient la série à surveiller.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle.

## Trouver la source

```bash
cat /proc/sys/kernel/modules_disabled
grep inquisitor_kernel_modules_disabled /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

La première commande donne la valeur courante, 0 ou 1. La seconde montre ce que l'agent a écrit au dernier run : une série absente du fichier veut dire que le fichier `/proc` n'était pas lisible.

## Faux positif

Aucun faux positif connu.
