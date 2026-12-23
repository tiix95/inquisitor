# inquisitor_packages_untrusted_repositories

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorAnomalyReported` (info) |
| Option | `sources_files` dans `[packages]` |

## Ce qu'elle mesure

Nombre de dépôts qui sautent la vérification de signature, lus dans les fichiers de `sources_files`, dans les deux syntaxes. Format une ligne : une déclaration `deb ` ou `deb-src ` contenant `trusted=yes` ou `allow-insecure=yes`. Format deb822 (`.sources`) : une strophe portant un champ `trusted` ou `allow-insecure` à `yes`, comptée une seule fois même si elle porte les deux. Un dépôt non signé accepte n'importe quel paquet de n'importe quelle origine : il annule la garantie de provenance de tous les autres contrôles.

## Alerte associée

Aucune règle dédiée. La métrique porte le drapeau d'anomalie, donc elle est couverte par le filet `InquisitorAnomalyReported`, sévérité `info`, sur `inquisitor_collector_anomalies > 0` avec `for: 30m`. Ce délai évite de notifier un écart vu une seule fois.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
grep -rn 'trusted\|allow-insecure' /etc/apt/sources.list /etc/apt/sources.list.d/
```

Le journal porte la ligne `packages: N repository/repositories skip signature checking`. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours. Le `grep` nomme les déclarations concernées, dans les deux syntaxes, ce que la métrique n'expose pas.

## Faux positif

Un dépôt local volontairement non signé alimente la métrique en permanence : il n'y a pas d'option d'exemption dans `[packages]`, c'est le seuil de la règle d'alerting qui doit l'absorber.
