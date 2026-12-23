# inquisitor_kernel_lockdown_unavailable

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Vaut 1 quand `/sys/kernel/security/lockdown` existe mais que son contenu est illisible, ou quand le mode actif n'est pas reconnu parmi `none`, `integrity` et `confidentiality`. Les trois séries `inquisitor_kernel_lockdown_mode` ne sont alors pas émises. Un fichier absent ne produit rien du tout : un noyau compilé sans lockdown n'a pas d'état à rapporter.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle, et explique l'absence de `inquisitor_kernel_lockdown_mode`.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "kernel lockdown state unreadable"
cat /sys/kernel/security/lockdown
```

Le journal confirme la tentative de lecture et son échec. La lecture directe dit s'il s'agit d'un problème de droits ou d'un contenu que l'agent ne sait pas décoder, auquel cas le format attendu est `[none] integrity confidentiality`.

## Faux positif

Aucun faux positif connu.
