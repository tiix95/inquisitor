# inquisitor_accounts_sudoers_unexpected

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorSudoRulesChanged` (warning) |
| Option | `sudo_groups` dans `[accounts]` |

## Ce qu'elle mesure

Nombre de comptes membres d'un groupe administratif et absents de la baseline. Ajouter un compte au groupe `sudo` est la façon la plus propre de se donner les pleins pouvoirs : rien ne change dans `/etc/passwd`, rien ne change dans les règles sudo, et l'opération tient en une commande. Les noms sont journalisés au niveau `warning`.

## Alerte associée

`InquisitorSudoRulesChanged`, sévérité `warning`. La règle couvre aussi [`inquisitor_accounts_sudo_nopasswd_rules_changed`](inquisitor_accounts_sudo_nopasswd_rules_changed.md) :

```promql
inquisitor_accounts_sudo_nopasswd_rules_changed > 0
  or inquisitor_accounts_sudoers_unexpected > 0
```

Aucun `for` : une appartenance de groupe ne fluctue pas d'un run à l'autre, il n'y a rien à amortir.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h \
    | grep 'administrators not in baseline'
getent group sudo admin
```

La première commande nomme les comptes en écart. La seconde montre l'appartenance actuelle aux groupes administratifs par défaut.

## Faux positif

Tout ajout légitime d'administrateur reste compté jusqu'à la recapture de la baseline :

```bash
inquisitor baseline --collector accounts
```
