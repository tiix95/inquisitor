# inquisitor_kernel_apparmor_profiles_enforce

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le nombre de profils AppArmor réellement appliqués, compté comme les lignes de `/sys/kernel/security/apparmor/profiles` qui se terminent par `(enforce)`. La série n'est émise que si ce fichier existe. Elle compte parce que basculer un profil d'`enforce` à `complain` lève le confinement sans désactiver le LSM : `inquisitor_kernel_lsm_enabled` et `inquisitor_kernel_apparmor_profiles` ne bougent pas, seule cette série baisse. Un écart grandissant avec le total des profils est le signal à surveiller.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle.

## Trouver la source

```bash
grep -c "(enforce)" /sys/kernel/security/apparmor/profiles
cat /sys/kernel/security/apparmor/profiles
```

La première commande refait exactement le comptage de l'agent. La seconde montre quels profils sont passés en `complain`, nom par nom : c'est l'information que la métrique n'a pas.

## Faux positif

Aucun faux positif connu. Un profil volontairement laissé en `complain` pendant une mise au point maintient l'écart tant qu'il n'est pas rebasculé.
