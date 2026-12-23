# inquisitor_kernel_apparmor_profiles

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le nombre de profils AppArmor connus du noyau, compté comme le nombre de lignes non vides de `/sys/kernel/security/apparmor/profiles`. La série n'est émise que si ce fichier existe, donc jamais sur un hôte sans AppArmor. Elle donne le dénominateur de `inquisitor_kernel_apparmor_profiles_enforce` : un profil connu mais non appliqué ne confine rien. Une chute du total signale des profils déchargés.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle.

## Trouver la source

```bash
cat /sys/kernel/security/apparmor/profiles
grep inquisitor_kernel_apparmor /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

La première commande liste les profils, un par ligne, avec leur mode entre parenthèses. La seconde donne les deux comptes du dernier run, à comparer entre eux.

## Faux positif

Aucun faux positif connu : le total varie normalement quand un paquet ajoute ou retire un profil.
