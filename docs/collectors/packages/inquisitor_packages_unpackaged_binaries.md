# inquisitor_packages_unpackaged_binaries

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorAnomalyReported` (info) |
| Option | `path_dirs` et `unpackaged_allowed_prefixes` dans `[packages]` |

## Ce qu'elle mesure

Nombre de binaires des répertoires du PATH qui n'appartiennent à aucun paquet : un chemin absent de la sortie de `dpkg -S` et hors des préfixes de `unpackaged_allowed_prefixes`. Chaque chemin est canonisé avant la recherche, parce que sur un hôte usr-mergé `/bin` est un lien vers `/usr/bin` et dpkg ne connaît que la forme `/usr`. Les liens posés par `update-alternatives`, dont la cible est sous `/etc/alternatives/`, sont toujours exemptés : dpkg possède la cible, jamais le lien. Un binaire dans `/usr/bin` qui n'appartient à aucun paquet n'a été installé par personne.

## Alerte associée

Aucune règle dédiée. La métrique porte le drapeau d'anomalie, donc elle est couverte par le filet `InquisitorAnomalyReported`, sévérité `info`, sur `inquisitor_collector_anomalies > 0` avec `for: 30m`. Ce délai évite de notifier un écart vu une seule fois ; comme le collecteur est quotidien, l'anomalie reste en fait visible jusqu'au run suivant.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
dpkg -S /usr/bin/un-binaire-remonte
```

Le journal porte la ligne `packages: N unpackaged binary/binaries:` avec jusqu'à 20 chemins nommés : c'est le seul endroit où les noms apparaissent. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours. `dpkg -S` confirme à la main qu'aucun paquet ne revendique le chemin.

## Faux positif

Un binaire déposé par `pip`, `npm`, `cargo` ou un installateur maison compte ici. Ajoutez son préfixe à `unpackaged_allowed_prefixes`, ou installez-le hors des répertoires listés dans `path_dirs`.
