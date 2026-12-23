# inquisitor_persistence_units_transient

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui, sauf si `allow_transient_units` est vrai |
| Alerte | `InquisitorAnomalyReported` (info) |
| Option | `transient_unit_dir` et `allow_transient_units` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre de fichiers présents dans le répertoire d'unités transitoires,
`/run/systemd/system` par défaut. La série est émise à chaque run, baseline
ou pas. Elle porte le drapeau d'anomalie tant que `allow_transient_units`
vaut `false`. Pourquoi elle compte : `systemd-run` crée une unité transitoire,
ce qui permet d'exécuter du code sous systemd sans jamais écrire dans `/etc`,
donc sans laisser de trace après un redémarrage.

## Alerte associée

Aucune règle dédiée ne couvre cette série. Quand elle porte le drapeau
d'anomalie, elle est reprise par le filet générique
`InquisitorAnomalyReported`, sévérité `info`, `for: 30m`. Ce délai évite
qu'une unité transitoire de quelques minutes déclenche une alerte.

```promql
inquisitor_collector_anomalies > 0
```

Avec `allow_transient_units = true`, la série n'alimente plus ce compteur et
n'est plus couverte par aucune alerte.

## Trouver la source

```bash
ls -l /run/systemd/system/
journalctl -u inquisitor@slow.service --since -1h | grep 'transient unit files'
systemctl list-units --all 'run-*'
```

Le `ls` donne les fichiers exactement comptés par la métrique. Le journal
donne le compte et le répertoire au moment du run. La dernière commande
rattache une unité transitoire à ce qui l'a créée.

## Faux positif

Un hôte qui utilise `systemd-run` ou des unités générées à la volée garde
cette série non nulle en permanence. Mettez `allow_transient_units = true`
dans `[persistence]` : le drapeau d'anomalie tombe, le compteur reste
visible.
