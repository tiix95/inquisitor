# inquisitor_process_memfd_exec

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorMemfdExecution` (critical, sans `for`) |
| Option | aucune |

## Ce qu'elle mesure

Le lien `/proc/PID/exe`, en y cherchant le marqueur `memfd:`. La valeur compte les processus exécutés depuis un descripteur de fichier mémoire anonyme. Toute valeur non nulle est anormale : `memfd_create` suivi d'`execveat` permet d'exécuter un ELF sans jamais rien écrire sur le disque, donc sans laisser de trace à analyser après coup.

## Alerte associée

`InquisitorMemfdExecution`, severity `critical` :

```promql
inquisitor_process_memfd_exec > 0
```

Aucun `for` : le signal est difficile à produire par accident, il part au premier scrape qui le voit.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "anonymous memory file"
ls -l /proc/<pid>/exe
```

Le journal du tier `fast` donne le PID, le `comm` et la cible du lien `exe`. La lecture du lien montre le `memfd:` qui a déclenché l'alerte.

## Faux positif

Certains lanceurs d'application, runtimes et empaqueteurs auto-extractibles utilisent `memfd` légitimement. Aucune option ne les exclut : identifiez le processus dans le journal et corrélez avec son nom.
