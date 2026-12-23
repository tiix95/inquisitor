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

Le lien `/proc/PID/exe` de chaque processus, que le noyau suffixe par ` (deleted)` quand le fichier a été délié du disque. La valeur compte les processus dans ce cas. Toute valeur non nulle est anormale : déposer un binaire, le lancer, puis l'effacer est la routine de base pour qu'une analyse post-mortem du disque ne trouve rien. Les fichiers mémoire anonymes sont exclus de ce compteur et partent dans `inquisitor_process_memfd_exec`.

## Alerte associée

`InquisitorDeletedBinaryRunning`, severity `critical` :

```promql
inquisitor_process_exe_deleted > 0
```

Le `for: 10m` existe parce qu'une mise à jour de paquet laisse brièvement des démons sur un inode délié. Au-delà de dix minutes, c'est un binaire qui s'est effacé lui-même.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "deleted from disk"
ls -l /proc/<pid>/exe
```

Le journal du tier `fast` donne le PID, le `comm` et la cible du lien `exe` de chaque processus compté. La lecture du lien confirme le constat sans faire confiance à l'agent : le ` (deleted)` est visible en fin de cible.

## Faux positif

C'est le faux positif le plus fréquent du collecteur : une mise à jour de paquet pendant qu'un démon tourne laisse l'ancien inode délié. Aucune option ne le filtre. Redémarrez le service concerné, la série redescend.
