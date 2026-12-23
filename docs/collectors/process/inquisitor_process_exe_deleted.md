# inquisitor_process_exe_deleted

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorDeletedBinaryRunning` (critical, for 10m) |
| Option | aucune |

## Ce qu'elle mesure

Le lien `/proc/PID/exe` de chaque processus, que le noyau suffixe par ` (deleted)` quand le fichier a été délié du disque, dans le cas où le chemin pointé n'existe plus du tout. La valeur compte les processus dont l'exécutable ne laisse plus rien derrière lui. Toute valeur non nulle est anormale : déposer un binaire, le lancer, puis l'effacer est la routine de base pour qu'une analyse post-mortem du disque ne trouve rien. Les processus dont le chemin répond encore, parce qu'un nouveau fichier y a été posé, sont comptés dans [`inquisitor_process_exe_replaced`](inquisitor_process_exe_replaced.md). Les fichiers mémoire anonymes sont exclus de ce compteur et partent dans `inquisitor_process_memfd_exec`.

## Alerte associée

`InquisitorDeletedBinaryRunning`, severity `critical` :

```promql
inquisitor_process_exe_deleted > 0
```

Le `for: 10m` couvre la fenêtre courte pendant laquelle dpkg a délié l'ancien fichier sans avoir encore posé le nouveau : un run tombant dans cet intervalle voit un chemin absent et compte le processus ici. Au-delà de dix minutes, le chemin manque toujours, et c'est un binaire qui s'est effacé lui-même.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "deleted from disk"
ls -l /proc/<pid>/exe
```

Le journal du tier `fast` donne le PID, le `comm` et la cible du lien `exe` de chaque processus compté. La lecture du lien confirme le constat sans faire confiance à l'agent : le ` (deleted)` est visible en fin de cible, et le chemin privé de ce suffixe ne répond plus.

## Faux positif

Une valeur non nulle signifie que le chemin de l'exécutable n'existe plus du tout sur le disque. Un démon qui tourne sur l'ancien inode d'un binaire mis à jour ne remplit pas cette condition, puisque dpkg repose un fichier au même chemin : il est compté dans [`inquisitor_process_exe_replaced`](inquisitor_process_exe_replaced.md), sans anomalie ni alerte. Le seul recouvrement reste la poignée de secondes pendant laquelle dpkg a délié l'ancien fichier sans avoir encore posé le nouveau, et le `for: 10m` de la règle l'absorbe. Il n'y a donc pas de faux positif courant à calmer ici, et aucune option ne filtre quoi que ce soit : traitez chaque valeur non nulle persistante comme un constat.
