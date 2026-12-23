# inquisitor_kernel_apparmor_unavailable

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Vaut 1 quand `/sys/kernel/security/apparmor/profiles` existe mais n'a pas pu être lu. Les deux comptes de profils ne sont alors pas émis : l'agent ne sait rien du confinement en place. Un fichier absent ne produit rien du tout, ni cette série ni les deux autres, parce qu'un hôte sans AppArmor n'a rien à cacher ici. Lire ce fichier demande les privilèges de root.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle, et explique l'absence de `inquisitor_kernel_apparmor_profiles`.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "AppArmor profiles unreadable"
ls -l /sys/kernel/security/apparmor/profiles
```

Le journal confirme que l'agent a bien tenté la lecture et a échoué. La seconde commande montre les droits du fichier : si le fichier est là et que l'agent ne le lit pas, le problème est du côté des capacités accordées à l'unité.

## Faux positif

Aucun faux positif connu.
