# inquisitor_packages_dpkg_modified_files

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorPackagedFileModified` (warning) |
| Option | `include_conffiles` et `include_missing` dans `[packages]` |

## Ce qu'elle mesure

Nombre de fichiers livrés par un paquet dont le contenu ne correspond plus à ce que dpkg a enregistré, d'après la sortie de `dpkg -V`. Par défaut, les fichiers de configuration marqués `c` et les fichiers signalés absents sont exclus du compte et suivis à part. Toute valeur supérieure à zéro est anormale : remplacer `/usr/sbin/sshd` ou `/usr/bin/sudo` par une version modifiée est l'implantation la plus directe, et dpkg est le seul à savoir ce que le fichier aurait dû contenir.

## Alerte associée

```yaml
- alert: InquisitorPackagedFileModified
  expr: inquisitor_packages_dpkg_modified_files > 0
  labels:
    severity: warning
```

Sévérité `warning`, sans `for` : le collecteur ne tourne qu'une fois par jour, donc la métrique est déjà le résultat d'une vérification complète et il n'y a aucun transitoire à amortir.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
dpkg -V
dpkg -S /usr/sbin/sshd
```

Le journal porte la ligne `packages: N packaged file(s) modified:` avec jusqu'à 20 chemins nommés : la métrique donne le compte, le journal donne les noms. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours. `dpkg -V` rejoue la vérification à la main. `dpkg -S` sur un chemin remonté identifie le paquet à réinstaller ou à auditer.

## Faux positif

Les conffiles et les fichiers absents sont déjà exclus par défaut ; vérifiez que `include_conffiles` et `include_missing` sont bien à `false` dans `[packages]` si le compte monte sans raison. Voir aussi la limite sur `path-exclude` dans le [README du collecteur](README.md).

Pour un fichier modifié volontairement et destiné à le rester, il n'y a pas d'option d'exemption : déclarez la modification à dpkg avec une diversion, recette et contrepartie dans « [Assumer une modification volontaire](README.md#assumer-une-modification-volontaire-avec-dpkg-divert) ». Un fichier détourné sort du périmètre de `dpkg -V`, donc confiez-le à `watch_paths` du collecteur `fim` pour qu'il reste suivi par empreinte.
