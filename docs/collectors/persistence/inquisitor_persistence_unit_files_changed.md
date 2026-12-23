# inquisitor_persistence_unit_files_changed

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorAnomalyReported` (info) |
| Option | `unit_dirs` et `max_hash_bytes` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre d'entrées `chemin:empreinte` de fichiers d'unité système apparues
depuis la capture de la baseline, sous les répertoires de `unit_dirs`. Un
fichier ajouté comme un fichier modifié produisent une entrée nouvelle, donc
les deux sont comptés ici. La série n'est émise qu'une fois la baseline
capturée. Toute valeur supérieure à zéro est anormale : modifier l'`ExecStart`
d'une unité déjà activée ne change ni la liste des unités activées, ni le
nombre de fichiers d'unité, et c'est précisément ce que cette série attrape.

## Alerte associée

Aucune règle dédiée ne couvre cette série. Elle porte le drapeau d'anomalie,
donc elle est reprise par le filet générique `InquisitorAnomalyReported`,
sévérité `info`, `for: 30m`. Ce délai évite qu'un constat passager déclenche
une alerte générique, et laisse les règles dédiées porter la vraie sévérité.

```promql
inquisitor_collector_anomalies > 0
```

Le label `collector` vaut alors `persistence` : interrogez les séries
`*_changed` et `*_unexpected` du collecteur pour savoir laquelle a compté.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep unit_files
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
systemctl cat <unite>
```

Le journal nomme les entrées absentes de la baseline, au plus 20 par run.
La baseline, clé `unit_files`, donne les empreintes de référence.
`systemctl cat` affiche le contenu effectif de l'unité incriminée, drop-ins
compris, pour lire ce qui a changé.

## Faux positif

Une mise à jour de paquet qui réécrit un fichier d'unité fait monter ce
compteur. Une fois le changement jugé légitime, recapturez la baseline :
`inquisitor baseline --collector persistence`.
