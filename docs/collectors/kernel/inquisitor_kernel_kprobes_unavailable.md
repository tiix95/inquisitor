# inquisitor_kernel_kprobes_unavailable

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `kprobes_path` |

## Ce qu'elle mesure

Vaut 1 quand le fichier `kprobes_path` existe mais n'a pas pu être lu. Aucune autre série kprobes n'est alors émise : l'agent est aveugle sur les sondes noyau, qui sont précisément la technique de détournement qui ne laisse ni module ni taint. Un fichier absent ne produit rien du tout, ni cette série ni les autres. La lecture demande les privilèges de root et un debugfs monté.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle, et explique l'absence de `inquisitor_kernel_kprobes_unexpected`.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "kprobes list unreadable"
ls -l /sys/kernel/debug/kprobes/list
```

Le journal confirme la tentative et donne le chemin réellement utilisé, qui peut différer du défaut si `kprobes_path` a été changé. La seconde commande montre les droits du fichier : debugfs n'est lisible que par root.

## Faux positif

Aucun faux positif connu.
