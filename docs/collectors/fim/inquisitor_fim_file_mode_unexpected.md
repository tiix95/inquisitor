# inquisitor_fim_file_mode_unexpected

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | aucune règle dédiée, filet `InquisitorAnomalyReported` (info) |
| Option | `expected_modes` dans `[fim]` |

## Ce qu'elle mesure

Le collecteur fait un `lstat` sur chaque chemin de `expected_modes` et compare les bits de permission et les bits spéciaux (`0o7777`) au mode attendu. La valeur compte les fichiers dont un bit déborde du masque attendu. La comparaison est unidirectionnelle : des droits plus **étroits** que prévu ne sont pas signalés. Toute valeur non nulle est anormale, parce qu'un `/etc/shadow` en `0644` est lisible par tout le monde et qu'un `/etc/sudoers` trop large est éditable.

## Alerte associée

Aucune règle ne cible cette métrique. Elle porte le drapeau d'anomalie, donc elle est couverte par le filet `InquisitorAnomalyReported` (info), expression `inquisitor_collector_anomalies > 0`, `for: 30m`, le délai évitant qu'un run isolé ne déclenche le filet agrégé.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep 'wider than the expected'
ls -l /etc/shadow /etc/sudoers
```

La ligne de journal donne le chemin, le mode trouvé et le mode attendu, tous deux en octal. `ls -l` confirme les droits courants sans faire confiance à l'agent. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours.

## Faux positif

Un hôte dont la politique locale diffère du défaut : corrigez `expected_modes`, en indiquant le mode réellement voulu sous la forme `chemin=octal`. Cette métrique ne se compare pas à la baseline, la recapture n'a donc aucun effet sur elle.
