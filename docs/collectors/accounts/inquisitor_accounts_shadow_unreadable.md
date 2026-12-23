# inquisitor_accounts_shadow_unreadable

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Vaut 1 quand `/etc/shadow` n'a pas pu être lu, 0 sinon. À 1, l'état des mots de passe de l'hôte est inconnu : [`inquisitor_accounts_empty_password_accounts`](inquisitor_accounts_empty_password_accounts.md) et [`inquisitor_accounts_locked_accounts`](inquisitor_accounts_locked_accounts.md) ne sont alors pas émises du tout, et non mises à zéro. C'est la série qui empêche de lire une absence d'alerte « mot de passe vide » comme une bonne nouvelle.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. Série contextuelle, à vérifier avant de conclure quoi que ce soit sur les mots de passe de l'hôte.

## Trouver la source

```bash
systemctl show inquisitor@slow.service -p CapabilityBoundingSet
journalctl -u inquisitor@slow.service --since -1h | grep shadow
```

La première commande montre si l'unité accorde encore `CAP_DAC_READ_SEARCH`, la capacité qui permet cette lecture. La seconde confirme le constat côté agent.

## Faux positif

Un agent sans accès à `/etc/shadow` est un collecteur dégradé, pas un faux positif. Rétablissez la capacité `CAP_DAC_READ_SEARCH` sur l'unité du tier `slow`.
