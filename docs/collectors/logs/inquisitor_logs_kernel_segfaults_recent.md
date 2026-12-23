# inquisitor_logs_kernel_segfaults_recent

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | `window` |
| Anomalie | non |
| Alerte | aucune |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de messages noyau, sur la fenêtre glissante, contenant `segfault` ou `general protection fault`. Le collecteur lit `journalctl -k --since=-<event_window> --no-pager -o cat` et compte les lignes correspondantes.

Un segfault isolé arrive sur tout hôte. Une rafale de segfauts sur un même binaire est la signature d'une tentative d'exploitation en cours : l'attaquant essaie des décalages jusqu'à ce que l'un d'eux passe. La métrique ne donne que le compte ; le nom du binaire est dans `journalctl -k`.

Le label `window` reprend la valeur de `event_window`, `1h` par défaut. Changer cette option change la valeur du label, donc casse toute requête qui filtre dessus.

## Alerte associée

Aucune règle dédiée et aucun drapeau d'anomalie : la métrique est contextuelle. Un seuil utile dépend trop de la charge applicative de l'hôte pour être fixé ici ; surveillez la variation plutôt que la valeur.

## Trouver la source

```bash
journalctl -k --since=-1h --no-pager | grep -iE 'segfault|general protection fault'
journalctl -u inquisitor@slow.service --since -1h
```

La première commande refait la lecture de l'agent et nomme le binaire fautif, son PID et l'adresse en cause : c'est là qu'on voit si c'est toujours le même processus. Le journal du tier `slow` confirme que le collecteur a tourné sur la période. Remplacez `1h` par la valeur de `event_window` si vous l'avez changée.

## Faux positif

Aucun faux positif connu. Une application instable produit des segfauts légitimes : le compte seul ne distingue pas un bug d'une attaque, seul le détail du journal le fait.
