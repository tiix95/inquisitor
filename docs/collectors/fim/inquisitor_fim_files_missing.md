# inquisitor_fim_files_missing

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorCriticalFileMissing` (warning) |
| Option | `watch_paths` dans `[fim]` |

## Ce qu'elle mesure

La valeur compte les fichiers surveillés enregistrés dans la baseline et dont l'entrée a disparu, sans que leur chemin soit déjà compté comme modifié. Un chemin littéral de `watch_paths` est conservé même absent, pour que sa disparition reste observable. Toute valeur non nulle est anormale : c'est l'exception à la règle qui veut qu'une disparition ne soit pas une anomalie, parce que supprimer `/etc/hosts.deny` ou `/etc/securetty` est une façon de desserrer un contrôle sans modifier un seul octet.

## Alerte associée

`InquisitorCriticalFileMissing`, sévérité `warning`, expression `inquisitor_fim_files_missing > 0`. La règle n'a pas de `for` : le tier `daily` ne produit qu'un point par jour, attendre ne ferait que retarder le constat. La métrique porte aussi le drapeau d'anomalie, donc elle alimente en plus le filet `InquisitorAnomalyReported` (info).

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep 'watched files disappeared'
python3 -m json.tool /var/lib/inquisitor/baseline/fim.json
dpkg -S /etc/securetty
```

La ligne de journal nomme les chemins disparus, au plus 20 par constat. La baseline, clé `watched_files`, dit quels chemins étaient présents à la capture. `dpkg -S` indique si le fichier appartenait à un paquet, donc si une désinstallation l'explique. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours.

## Faux positif

La suppression délibérée d'un fichier surveillé (désinstallation d'un paquet, nettoyage de configuration) se règle en retirant le chemin de `watch_paths`, puis en recapturant avec `inquisitor baseline --collector fim`.
