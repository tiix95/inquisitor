# inquisitor_fim_world_writable

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | aucune règle dédiée, filet `InquisitorAnomalyReported` (info) |
| Option | `world_writable_paths` dans `[fim]` |

## Ce qu'elle mesure

Le parcours unique relève les entrées portant le bit `o+w` sous une racine de `world_writable_paths`. Le sticky bit (`S_ISVTX`) exclut une entrée, de sorte qu'un répertoire partagé n'est pas signalé. La valeur compte ce qui reste. Toute valeur non nulle est anormale : un binaire ou un fichier de configuration système inscriptible par tous donne une élévation à n'importe quel compte de l'hôte.

## Alerte associée

Aucune règle ne cible cette métrique. Elle porte le drapeau d'anomalie, donc elle est couverte par le filet `InquisitorAnomalyReported` (info), expression `inquisitor_collector_anomalies > 0`, `for: 30m`, le délai évitant qu'un run isolé ne déclenche le filet agrégé.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep 'world-writable entry'
dpkg -S /usr/local/bin/deploy
ls -l /usr/local/bin/deploy
```

La ligne de journal nomme les entrées fautives, au plus 20 par constat. `dpkg -S` dit si le chemin appartient à un paquet, donc si les droits viennent d'une installation ou d'un geste manuel. `ls -l` confirme le bit d'écriture et l'absence de sticky bit. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours.

## Faux positif

Un répertoire légitimement partagé sans sticky bit reste compté : posez le sticky bit, ou retirez la racine concernée de `world_writable_paths`. Cette métrique ne se compare pas à la baseline, la recapture n'a donc aucun effet sur elle.
