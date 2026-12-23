# inquisitor_kernel_preload_entries

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorLoaderPreloadSet` (critical) |
| Option | `preload_path` |

## Ce qu'elle mesure

Le nombre de bibliothèques forcées dans tous les processus par le chargeur dynamique : les lignes non vides du fichier désigné par `preload_path`, `/etc/ld.so.preload` par défaut. Toute entrée est anormale, sur un hôte sain ce fichier est vide ou absent. C'est le rootkit userland classique : une bibliothèque injectée dans **chaque** processus, capable de filtrer les appels à `readdir` pour masquer des fichiers et des PID, y compris à l'agent lui-même.

## Alerte associée

`InquisitorLoaderPreloadSet`, sévérité `critical`, sans `for` : l'alerte part dès le premier scrape non nul. Aucune installation Debian normale n'écrit dans ce fichier, il n'y a donc rien à attendre.

```promql
inquisitor_kernel_preload_entries > 0
```

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "forces"
cat /etc/ld.so.preload
```

Le journal donne le chemin du fichier, le nombre d'entrées et la liste des bibliothèques en clair. La lecture directe confirme le contenu ; tracez ensuite l'origine de chaque bibliothèque citée avant de vider le fichier.

## Faux positif

Aucun faux positif connu. Certains outils de préchargement légitimes utilisent ce fichier : si c'est le cas ici, l'entrée doit être tracée et assumée, aucune option ne la tait.
