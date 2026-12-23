# inquisitor_fim_files_mismatch_total

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorCriticalFileChanged` (warning) |
| Option | `watch_paths` dans `[fim]` |

## Ce qu'elle mesure

Le collecteur calcule le SHA-256 de chaque chemin de `watch_paths`, globs expansés, et compare le résultat à la baseline. La valeur compte les fichiers surveillés dont le contenu a changé. Toute valeur non nulle est anormale : un `/etc/pam.d` affaibli, un `nsswitch.conf` détourné ou un `sudoers` élargi se voient ici. Au-delà de 4 Mio, un fichier est suivi par taille et mtime plutôt que par hachage.

## Alerte associée

`InquisitorCriticalFileChanged`, sévérité `warning`, expression `inquisitor_fim_files_mismatch_total > 0`. La règle n'a pas de `for` : le tier `daily` ne produit qu'un point par jour, attendre ne ferait que retarder le constat. La métrique porte aussi le drapeau d'anomalie, donc elle alimente en plus le filet `InquisitorAnomalyReported` (info).

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep 'watched files changed'
python3 -m json.tool /var/lib/inquisitor/baseline/fim.json
dpkg -S /etc/ssh/sshd_config
```

La ligne de journal donne les chemins, au plus 20 par constat : la métrique ne donne que le compte. La baseline, clé `watched_files`, contient les entrées `chemin:empreinte` considérées comme normales. `dpkg -S` rattache le chemin fautif à un paquet, donc à une mise à jour éventuelle. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours.

## Faux positif

Une administration ordinaire fait changer ces fichiers : accepter le changement, c'est recapturer la baseline avec `inquisitor baseline --collector fim`. Si un chemin bouge par conception (`/etc/resolv.conf`, `/etc/hosts`, `/etc/machine-id`), retirez-le de `watch_paths` plutôt que de recapturer chaque semaine. Une baseline capturée en non-root fait remonter en bloc les fichiers alors illisibles dès le premier run privilégié.
