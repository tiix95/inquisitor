# inquisitor_accounts_sudoers_unreadable

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `sudoers_files` dans `[accounts]` |

## Ce qu'elle mesure

Vaut 1 quand aucun des fichiers de `sudoers_files` n'a pu être lu, 0 dès qu'un seul l'a été. À 1, les règles sudo de l'hôte sont inconnues : [`inquisitor_accounts_sudo_nopasswd_rules`](inquisitor_accounts_sudo_nopasswd_rules.md) tombe à zéro faute de matière, et la comparaison à la baseline n'est pas faite du tout, donc [`inquisitor_accounts_sudo_nopasswd_rules_changed`](inquisitor_accounts_sudo_nopasswd_rules_changed.md) n'est pas émise.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. Série contextuelle, à vérifier avant de conclure qu'un hôte n'a aucune règle `NOPASSWD`.

## Trouver la source

```bash
systemctl show inquisitor@slow.service -p CapabilityBoundingSet
ls -l /etc/sudoers /etc/sudoers.d/
```

La première commande montre si l'unité accorde encore `CAP_DAC_READ_SEARCH`, nécessaire pour lire `/etc/sudoers`. La seconde vérifie que les chemins de `sudoers_files` existent bien sur cet hôte.

## Faux positif

Un hôte dont les chemins sudoers diffèrent des défauts rend la série muette sur le mauvais répertoire. Corrigez `sudoers_files` dans la section `[accounts]`, dont le défaut est `/etc/sudoers, /etc/sudoers.d/*`.
