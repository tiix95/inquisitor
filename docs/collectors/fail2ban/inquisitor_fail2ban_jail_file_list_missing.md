# inquisitor_fail2ban_jail_file_list_missing

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | `jail` |
| Anomalie | **oui** |
| Alerte | `InquisitorFail2banJailWatchesNothing` (warning) |
| Option | `max_jails` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent lit la clé `file list` du `fail2ban-client status <jail>`. La série
vaut 1 quand cette clé est présente mais vide : le filtre ne lit aucun
fichier, la jail est décorative. Elle est activée, elle apparaît dans
l'inventaire, et elle ne verra jamais une tentative. La cause habituelle est
un `logpath` qui pointe vers un fichier que l'hôte a cessé d'écrire. La série
n'est émise que si la sortie porte une clé `File list`, donc pour une jail en
backend fichier.

## Alerte associée

`InquisitorFail2banJailWatchesNothing`, sévérité `warning`, sans `for`.

```promql
inquisitor_fail2ban_jail_file_list_missing > 0
```

La métrique porte aussi le drapeau d'anomalie, donc le filet
`InquisitorAnomalyReported` (info) la voit ; la règle dédiée ne fait
qu'affiner la sévérité.

## Trouver la source

```bash
fail2ban-client status <jail>
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
```

La première commande montre la ligne `File list` vide de la jail nommée par
le label : comparez le `logpath` attendu au fichier réellement présent. Le
journal du tier `slow` date le constat.

## Faux positif

Une jail en backend systemd affiche `Journal matches:` et n'émet aucun
échantillon : c'est voulu, affirmer là que la liste de fichiers est vide
serait un faux positif permanent.
